"""Phase 14E control-plane tests: policy, authorization, lifecycle, commands."""
from __future__ import annotations

import uuid
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.utils import timezone

from apps.accounts.tests.base import seed_rbac
from apps.audit.models import AuditRecord
from apps.catalog.models import Strategy
from apps.integration import commands as command_services
from apps.integration import lifecycle
from apps.integration.authorization import (
    AuthorizationDenied,
    AuthorizationError,
    execution_mode_for,
    grant_live_authorization,
    has_usable_live_authorization,
    request_live_authorization,
    revoke_live_authorization,
    set_strategy_mode,
    usable_authorization,
)
from apps.integration.models import (
    ExternalService,
    LiveAuthorization,
    ServiceCommand,
    ServiceHeartbeat,
    ServiceLifecycleEvent,
    StrategyExecutionMode,
    TradingAccount,
)
from apps.notifications.models import NotificationDelivery, NotificationEvent
from apps.notifications.services import notify_once
from apps.permissions.services import assign_role

User = get_user_model()
PASSWORD = "StrongPassw0rd!123"


class ControlPlaneBase(TestCase):
    def setUp(self):
        cache.clear()
        seed_rbac()
        self.owner = self._user("owner@example.com", "user")
        self.manager = self._user("manager@example.com", "platform_admin")
        self.approver = User.objects.create_superuser(
            username="approver@example.com",
            email="approver@example.com",
            password=PASSWORD,
        )
        self.outsider = self._user("outsider@example.com", "user")

        self.st_strategy, _ = Strategy.objects.get_or_create(
            slug="st-daily-touch", defaults={"name": "ST Daily Touch"}
        )
        self.index_strategy, _ = Strategy.objects.get_or_create(
            slug="index-avg", defaults={"name": "Index Average"}
        )

        self.live_account = TradingAccount.objects.create(
            user=self.owner,
            name="Owner live account",
            external_ref="ZR-OWNER",
            environment=TradingAccount.Environment.LIVE,
        )
        self.live_account.strategies.add(self.st_strategy)

        self.paper_account = TradingAccount.objects.create(
            user=self.owner,
            name="Owner paper account",
            external_ref="PAPER-OWNER",
            environment=TradingAccount.Environment.PAPER,
        )
        self.paper_account.strategies.add(self.st_strategy)

        self.service = lifecycle.register_service(
            owner=self.owner,
            strategy=self.st_strategy,
            name="ST Primary",
            trading_account=self.live_account,
            execution_mode="LIVE",
            heartbeat_interval_seconds=30,
        )

    def _user(self, email: str, role: str):
        user = User.objects.create_user(username=email, email=email, password=PASSWORD)
        assign_role(user, role)
        return user

    def _authorize(self, user=None, account=None):
        user = user or self.owner
        account = account or self.live_account
        auth, _ = request_live_authorization(
            user=user, strategy=self.st_strategy, trading_account=account
        )
        return grant_live_authorization(authorization=auth, approver=self.approver)


class ExecutionModeTests(ControlPlaneBase):
    def test_st_is_declared_external_live(self):
        policy = execution_mode_for(self.st_strategy)
        self.assertEqual(policy.mode, StrategyExecutionMode.Mode.LIVE)
        self.assertTrue(policy.supports_live)
        self.assertEqual(policy.execution_location, StrategyExecutionMode.Location.EXTERNAL)

    def test_index_is_paper_only(self):
        policy = execution_mode_for(self.index_strategy)
        self.assertEqual(policy.mode, StrategyExecutionMode.Mode.PAPER)
        self.assertFalse(policy.supports_live)

    def test_index_cannot_be_switched_to_live(self):
        with self.assertRaises(AuthorizationError):
            set_strategy_mode(
                strategy=self.index_strategy,
                mode=StrategyExecutionMode.Mode.LIVE,
                actor=self.approver,
            )

    def test_unknown_mode_rejected(self):
        with self.assertRaises(AuthorizationError):
            set_strategy_mode(strategy=self.st_strategy, mode="SOMETIMES", actor=self.approver)

    def test_mode_change_is_audited(self):
        set_strategy_mode(
            strategy=self.st_strategy,
            mode=StrategyExecutionMode.Mode.PAPER,
            actor=self.approver,
            reason="maintenance",
        )
        self.assertTrue(
            AuditRecord.objects.filter(
                event="integration.execution_mode.changed"
            ).exists()
        )
        policy = execution_mode_for(self.st_strategy)
        self.assertEqual(policy.mode, StrategyExecutionMode.Mode.PAPER)


class LiveAuthorizationTests(ControlPlaneBase):
    def test_default_request_is_pending_and_not_usable(self):
        auth, created = request_live_authorization(
            user=self.owner, strategy=self.st_strategy, trading_account=self.live_account
        )
        self.assertTrue(created)
        self.assertEqual(auth.status, LiveAuthorization.Status.PENDING)
        self.assertFalse(has_usable_live_authorization(self.owner, self.st_strategy))

    def test_index_authorization_rejected(self):
        index_account = TradingAccount.objects.create(
            user=self.owner,
            name="Index live",
            external_ref="ZR-INDEX",
            environment=TradingAccount.Environment.LIVE,
        )
        index_account.strategies.add(self.index_strategy)
        with self.assertRaises(AuthorizationError):
            request_live_authorization(
                user=self.owner,
                strategy=self.index_strategy,
                trading_account=index_account,
            )

    def test_paper_account_cannot_be_authorized(self):
        with self.assertRaises(AuthorizationError):
            request_live_authorization(
                user=self.owner,
                strategy=self.st_strategy,
                trading_account=self.paper_account,
            )

    def test_unlinked_strategy_rejected(self):
        account = TradingAccount.objects.create(
            user=self.owner,
            name="Other",
            external_ref="ZR-OTHER",
            environment=TradingAccount.Environment.LIVE,
        )
        with self.assertRaises(AuthorizationError):
            request_live_authorization(
                user=self.owner, strategy=self.st_strategy, trading_account=account
            )

    def test_cross_owner_account_rejected(self):
        auth = LiveAuthorization(
            user=self.outsider,
            strategy=self.st_strategy,
            trading_account=self.live_account,
        )
        with self.assertRaises(AuthorizationError):
            request_live_authorization(
                user=self.outsider,
                strategy=self.st_strategy,
                trading_account=self.live_account,
            )

    def test_manager_without_live_permission_cannot_grant(self):
        auth, _ = request_live_authorization(
            user=self.owner, strategy=self.st_strategy, trading_account=self.live_account
        )
        with self.assertRaises(AuthorizationDenied):
            grant_live_authorization(authorization=auth, approver=self.manager)

    def test_grant_makes_authorization_usable(self):
        auth = self._authorize()
        self.assertEqual(auth.status, LiveAuthorization.Status.ACTIVE)
        self.assertEqual(auth.granted_by, self.approver)
        self.assertTrue(has_usable_live_authorization(self.owner, self.st_strategy))

    def test_expired_authorization_is_not_usable(self):
        future = timezone.now() + timedelta(hours=1)
        auth, _ = request_live_authorization(
            user=self.owner, strategy=self.st_strategy, trading_account=self.live_account
        )
        grant_live_authorization(
            authorization=auth, approver=self.approver, expires_at=future
        )
        self.assertTrue(has_usable_live_authorization(self.owner, self.st_strategy))
        after = future + timedelta(seconds=1)
        self.assertFalse(
            has_usable_live_authorization(self.owner, self.st_strategy, at=after)
        )
        self.assertEqual(auth.effective_status(at=after), LiveAuthorization.Status.EXPIRED)

    def test_grant_rejects_past_expiry(self):
        auth, _ = request_live_authorization(
            user=self.owner, strategy=self.st_strategy, trading_account=self.live_account
        )
        with self.assertRaises(AuthorizationError):
            grant_live_authorization(
                authorization=auth,
                approver=self.approver,
                expires_at=timezone.now() - timedelta(minutes=1),
            )

    def test_revoked_cannot_be_reused(self):
        auth = self._authorize()
        revoke_live_authorization(
            authorization=auth, revoker=self.approver, reason="risk review"
        )
        self.assertFalse(has_usable_live_authorization(self.owner, self.st_strategy))
        with self.assertRaises(AuthorizationError):
            grant_live_authorization(authorization=auth, approver=self.approver)

    def test_self_approval_blocked_for_non_superuser(self):
        user = self._user("self@example.com", "super_admin")
        account = TradingAccount.objects.create(
            user=user,
            name="Self live",
            external_ref="ZR-SELF",
            environment=TradingAccount.Environment.LIVE,
        )
        account.strategies.add(self.st_strategy)
        auth, _ = request_live_authorization(
            user=user, strategy=self.st_strategy, trading_account=account
        )
        with self.assertRaises(AuthorizationDenied):
            grant_live_authorization(authorization=auth, approver=user)

    def test_request_returns_existing_active_authorization(self):
        first = self._authorize()
        second, created = request_live_authorization(
            user=self.owner, strategy=self.st_strategy, trading_account=self.live_account
        )
        self.assertFalse(created)
        self.assertEqual(second.pk, first.pk)

    def test_grant_is_audited_and_notified_once(self):
        self._authorize()
        self.assertTrue(
            AuditRecord.objects.filter(
                event="integration.live_authorization.granted"
            ).exists()
        )
        self.assertEqual(
            NotificationEvent.objects.filter(
                event_type="integration.live_authorization.granted"
            ).count(),
            1,
        )


class HeartbeatAndStatusTests(ControlPlaneBase):
    def test_missing_heartbeat_is_unknown_not_stopped(self):
        state = lifecycle.service_status(self.service)
        self.assertEqual(state["status"], lifecycle.ServiceStatus.UNKNOWN)
        self.assertIn("No heartbeat", state["reason"])

    def test_fresh_heartbeat_is_running(self):
        lifecycle.record_heartbeat(service=self.service, sequence=1)
        state = lifecycle.service_status(self.service)
        self.assertEqual(state["status"], lifecycle.ServiceStatus.RUNNING)

    def test_duplicate_heartbeat_is_idempotent(self):
        _, created = lifecycle.record_heartbeat(service=self.service, sequence=1)
        again, created_again = lifecycle.record_heartbeat(
            service=self.service, sequence=1
        )
        self.assertTrue(created)
        self.assertFalse(created_again)
        self.assertEqual(ServiceHeartbeat.objects.count(), 1)

    def test_stale_and_disconnected_thresholds(self):
        now = timezone.now()
        lifecycle.record_heartbeat(
            service=self.service, sequence=1, captured_at=now
        )
        stale = lifecycle.service_status(self.service, now=now + timedelta(seconds=50))
        self.assertEqual(stale["status"], lifecycle.ServiceStatus.STALE)
        disconnected = lifecycle.service_status(
            self.service, now=now + timedelta(seconds=120)
        )
        self.assertEqual(disconnected["status"], lifecycle.ServiceStatus.DISCONNECTED)

    def test_stopped_heartbeat_reports_stopped(self):
        lifecycle.record_heartbeat(
            service=self.service,
            sequence=1,
            health=ServiceHeartbeat.Health.STOPPED,
        )
        self.assertEqual(
            lifecycle.service_status(self.service)["status"],
            lifecycle.ServiceStatus.STOPPED,
        )

    def test_disabled_service_reports_disabled(self):
        self.service.is_enabled = False
        self.service.save(update_fields=["is_enabled"])
        self.assertEqual(
            lifecycle.service_status(self.service)["status"],
            lifecycle.ServiceStatus.DISABLED,
        )

    def test_invalid_heartbeat_rejected(self):
        with self.assertRaises(lifecycle.LifecycleError):
            lifecycle.record_heartbeat(service=self.service, sequence=-1)
        with self.assertRaises(lifecycle.LifecycleError):
            lifecycle.record_heartbeat(
                service=self.service, sequence=1, health="BROKEN"
            )

    def test_sync_records_disconnection_once_and_recovers(self):
        now = timezone.now()
        lifecycle.record_heartbeat(
            service=self.service, sequence=1, captured_at=now - timedelta(seconds=200)
        )
        first = lifecycle.sync_service_state(self.service, now=now)
        second = lifecycle.sync_service_state(self.service, now=now)
        self.assertEqual(first["status"], lifecycle.ServiceStatus.DISCONNECTED)
        self.assertEqual(second["status"], lifecycle.ServiceStatus.DISCONNECTED)
        self.assertEqual(
            ServiceLifecycleEvent.objects.filter(
                event_type=ServiceLifecycleEvent.EventType.DISCONNECTED
            ).count(),
            1,
        )
        self.assertEqual(
            NotificationEvent.objects.filter(
                event_type="integration.service.disconnected"
            ).count(),
            1,
        )

        lifecycle.record_heartbeat(
            service=self.service, sequence=2, captured_at=now
        )
        recovered = lifecycle.sync_service_state(self.service, now=now + timedelta(seconds=1))
        self.assertEqual(recovered["status"], lifecycle.ServiceStatus.RUNNING)
        self.assertTrue(
            ServiceLifecycleEvent.objects.filter(
                event_type=ServiceLifecycleEvent.EventType.RECOVERED
            ).exists()
        )


class CommandLifecycleTests(ControlPlaneBase):
    def test_requires_manage_permission(self):
        with self.assertRaises(command_services.CommandForbidden):
            command_services.create_command(
                service=self.service,
                action=ServiceCommand.Action.HEALTH_CHECK,
                user=self.owner,
            )

    def test_rejects_non_allowlisted_action(self):
        with self.assertRaises(command_services.CommandError):
            command_services.create_command(
                service=self.service, action="SHELL", user=self.manager
            )

    def test_rejects_out_of_range_ttl(self):
        with self.assertRaises(command_services.CommandError):
            command_services.create_command(
                service=self.service,
                action=ServiceCommand.Action.HEALTH_CHECK,
                user=self.manager,
                ttl_seconds=5,
            )

    def test_health_check_command_is_pending_and_not_executed(self):
        command, created = command_services.create_command(
            service=self.service,
            action=ServiceCommand.Action.HEALTH_CHECK,
            user=self.manager,
        )
        self.assertTrue(created)
        self.assertEqual(command.state, ServiceCommand.State.PENDING)
        with self.assertRaises(command_services.CommandExecutionDisabled):
            command_services.dispatch_command(command=command)

    def test_live_start_requires_authorization(self):
        with self.assertRaises(command_services.CommandError):
            command_services.create_command(
                service=self.service,
                action=ServiceCommand.Action.START,
                user=self.manager,
            )

    def test_live_start_allowed_with_authorization_for_requester(self):
        self._authorize(user=self.owner)
        command, _ = command_services.create_command(
            service=self.service,
            action=ServiceCommand.Action.START,
            user=self.manager,
            idempotency_key="start-1",
        )
        self.assertIsNotNone(command.live_authorization_id)
        # Authorization belongs to the owner, not the manager: guard must use the
        # service account owner, so a manager cannot borrow someone else's LIVE auth.
        self.assertEqual(command.live_authorization.user_id, self.owner.pk)

    def test_live_service_without_account_rejects_live_action(self):
        service = lifecycle.register_service(
            owner=self.owner,
            strategy=self.st_strategy,
            name="ST unlinked",
            execution_mode="LIVE",
        )
        with self.assertRaises(command_services.CommandError):
            command_services.create_command(
                service=service,
                action=ServiceCommand.Action.START,
                user=self.manager,
            )

    def test_idempotent_creation(self):
        first, created = command_services.create_command(
            service=self.service,
            action=ServiceCommand.Action.HEALTH_CHECK,
            user=self.manager,
            idempotency_key="abc",
        )
        second, created_again = command_services.create_command(
            service=self.service,
            action=ServiceCommand.Action.HEALTH_CHECK,
            user=self.manager,
            idempotency_key="abc",
        )
        self.assertTrue(created)
        self.assertFalse(created_again)
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(ServiceCommand.objects.count(), 1)

    def test_requester_cannot_approve_own_command_unless_superuser(self):
        command, _ = command_services.create_command(
            service=self.service,
            action=ServiceCommand.Action.HEALTH_CHECK,
            user=self.manager,
        )
        with self.assertRaises(command_services.CommandForbidden):
            command_services.approve_command(command=command, approver=self.manager)

    def test_approval_by_another_user_succeeds(self):
        command, _ = command_services.create_command(
            service=self.service,
            action=ServiceCommand.Action.HEALTH_CHECK,
            user=self.manager,
        )
        approved = command_services.approve_command(
            command=command, approver=self.approver
        )
        self.assertEqual(approved.state, ServiceCommand.State.APPROVED)
        self.assertEqual(approved.approved_by, self.approver)

    def test_expired_command_cannot_be_approved(self):
        command, _ = command_services.create_command(
            service=self.service,
            action=ServiceCommand.Action.HEALTH_CHECK,
            user=self.manager,
        )
        ServiceCommand.objects.filter(pk=command.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        command.refresh_from_db()
        with self.assertRaises(command_services.CommandError):
            command_services.approve_command(command=command, approver=self.approver)
        command.refresh_from_db()
        self.assertEqual(command.state, ServiceCommand.State.EXPIRED)

    def test_reject_requires_reason(self):
        command, _ = command_services.create_command(
            service=self.service,
            action=ServiceCommand.Action.HEALTH_CHECK,
            user=self.manager,
        )
        with self.assertRaises(command_services.CommandError):
            command_services.reject_command(
                command=command, actor=self.approver, reason="  "
            )
        rejected = command_services.reject_command(
            command=command, actor=self.approver, reason="not now"
        )
        self.assertEqual(rejected.state, ServiceCommand.State.REJECTED)

    def test_requester_can_cancel_own_command(self):
        command, _ = command_services.create_command(
            service=self.service,
            action=ServiceCommand.Action.HEALTH_CHECK,
            user=self.manager,
        )
        cancelled = command_services.cancel_command(command=command, actor=self.manager)
        self.assertEqual(cancelled.state, ServiceCommand.State.CANCELLED)

    def test_outsider_cannot_cancel(self):
        command, _ = command_services.create_command(
            service=self.service,
            action=ServiceCommand.Action.HEALTH_CHECK,
            user=self.manager,
        )
        with self.assertRaises(command_services.CommandForbidden):
            command_services.cancel_command(command=command, actor=self.outsider)

    def test_expire_overdue_commands(self):
        command, _ = command_services.create_command(
            service=self.service,
            action=ServiceCommand.Action.HEALTH_CHECK,
            user=self.manager,
        )
        count = command_services.expire_overdue_commands(
            now=timezone.now() + timedelta(seconds=command_services.MAX_TTL_SECONDS)
        )
        self.assertEqual(count, 1)
        command.refresh_from_db()
        self.assertEqual(command.state, ServiceCommand.State.EXPIRED)

    def test_command_transitions_are_audited(self):
        command, _ = command_services.create_command(
            service=self.service,
            action=ServiceCommand.Action.HEALTH_CHECK,
            user=self.manager,
        )
        command_services.approve_command(command=command, approver=self.approver)
        self.assertTrue(
            AuditRecord.objects.filter(event="integration.command.requested").exists()
        )
        self.assertTrue(
            AuditRecord.objects.filter(event="integration.command.approved").exists()
        )

    def test_commands_never_store_arbitrary_arguments(self):
        command, _ = command_services.create_command(
            service=self.service,
            action=ServiceCommand.Action.HEALTH_CHECK,
            user=self.manager,
        )
        self.assertFalse(hasattr(command, "arguments"))
        self.assertFalse(hasattr(command, "payload"))


    def test_sync_records_heartbeat_stale(self):
        now = timezone.now()
        lifecycle.record_heartbeat(service=self.service, sequence=1, captured_at=now)
        state = lifecycle.sync_service_state(self.service, now=now + timedelta(seconds=50))
        self.assertEqual(state["status"], lifecycle.ServiceStatus.STALE)
        self.assertTrue(
            ServiceLifecycleEvent.objects.filter(
                event_type=ServiceLifecycleEvent.EventType.HEARTBEAT_STALE
            ).exists()
        )
        self.assertEqual(
            NotificationEvent.objects.filter(
                event_type="integration.service.heartbeat_stale"
            ).count(),
            1,
        )

    def test_ingest_failure_notifies_once_per_distinct_error(self):
        from apps.integration.alerts import notify_ingest_failure
        from apps.integration.models import IntegrationEndpoint

        endpoint = IntegrationEndpoint.objects.create(name="alerts-endpoint")
        self.service.endpoint = endpoint
        self.service.save(update_fields=["endpoint"])

        notify_ingest_failure(endpoint, "schema mismatch")
        notify_ingest_failure(endpoint, "schema mismatch")
        self.assertEqual(
            NotificationEvent.objects.filter(
                event_type="integration.snapshot.ingest_failed"
            ).count(),
            1,
        )
        notify_ingest_failure(endpoint, "sequence out of order")
        self.assertEqual(
            NotificationEvent.objects.filter(
                event_type="integration.snapshot.ingest_failed"
            ).count(),
            2,
        )


class NotificationDedupTests(ControlPlaneBase):
    def test_notify_once_deduplicates(self):
        first = notify_once(
            event_type="integration.test.event",
            dedupe_key="k1",
            title="One",
            user=self.owner,
        )
        second = notify_once(
            event_type="integration.test.event",
            dedupe_key="k1",
            title="One again",
            user=self.owner,
        )
        self.assertIsNotNone(first)
        self.assertIsNone(second)
        self.assertEqual(
            NotificationEvent.objects.filter(event_type="integration.test.event").count(), 1
        )
        self.assertEqual(
            NotificationDelivery.objects.filter(status="SENT").count(), 1
        )

    def test_different_keys_create_separate_events(self):
        notify_once(
            event_type="integration.test.event", dedupe_key="a", title="A", user=self.owner
        )
        notify_once(
            event_type="integration.test.event", dedupe_key="b", title="B", user=self.owner
        )
        self.assertEqual(
            NotificationEvent.objects.filter(event_type="integration.test.event").count(), 2
        )
