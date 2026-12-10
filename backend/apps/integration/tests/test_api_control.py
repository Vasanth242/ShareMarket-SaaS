"""Phase 14E API tests: RBAC, ownership, validation and safe responses."""
from __future__ import annotations

import json
import uuid
from datetime import timedelta

from django.utils import timezone
from rest_framework.test import APIClient

from apps.integration.models import (
    ExternalService,
    IntegrationEndpoint,
    LiveAuthorization,
    ServiceCommand,
)
from apps.integration.services import ingest_snapshot
from apps.integration.tests.test_control_plane import ControlPlaneBase

BASE = "/api/v1/integration"


def snapshot_payload(sequence=1, protection="UNPROTECTED"):
    return {
        "schema_version": "1.0",
        "snapshot_id": str(uuid.uuid4()),
        "sequence": sequence,
        "captured_at_utc": timezone.now().isoformat(),
        "trading_date": "2026-12-09",
        "positions": [
            {
                "symbol": "NSE:XYZ",
                "side": "LONG",
                "original_qty": "100",
                "filled_entry_qty": "100",
                "remaining_qty": "50",
                "avg_entry_price": "101.25",
                "strategy_sl": "99.10",
                "broker_verified_sl": None,
                "protection_state": protection,
                "position_status": "OPEN",
            }
        ],
    }


class ApiBase(ControlPlaneBase):
    def api(self, user=None) -> APIClient:
        client = APIClient()
        if user is not None:
            client.force_authenticate(user=user)
        return client

    def assert_safe(self, payload) -> None:
        encoded = json.dumps(payload, default=str).lower()
        for fragment in ("password", "secret", "access_token", "api_key"):
            self.assertNotIn(fragment, encoded)


class ServiceApiTests(ApiBase):
    def test_requires_authentication(self):
        response = self.api().get(f"{BASE}/services/")
        self.assertIn(response.status_code, (401, 403))

    def test_owner_sees_only_own_services(self):
        lifecycle_service = ExternalService.objects.create(
            owner=self.outsider,
            strategy=self.index_strategy,
            name="Outsider service",
            execution_mode="PAPER",
        )
        response = self.api(self.owner).get(f"{BASE}/services/")
        self.assertEqual(response.status_code, 200)
        ids = {row["id"] for row in response.data}
        self.assertIn(str(self.service.pk), ids)
        self.assertNotIn(str(lifecycle_service.pk), ids)

    def test_manager_sees_all_services(self):
        ExternalService.objects.create(
            owner=self.outsider,
            strategy=self.index_strategy,
            name="Outsider service",
            execution_mode="PAPER",
        )
        response = self.api(self.manager).get(f"{BASE}/services/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 2)

    def test_cross_user_detail_is_404(self):
        response = self.api(self.outsider).get(f"{BASE}/services/{self.service.pk}/")
        self.assertEqual(response.status_code, 404)

    def test_health_without_heartbeat_is_honest(self):
        response = self.api(self.owner).get(
            f"{BASE}/services/{self.service.pk}/health/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["derived_status"], "UNKNOWN")
        self.assertIn("NO_HEARTBEAT", response.data["warnings"])
        self.assertIn("NO_SNAPSHOT", response.data["warnings"])
        self.assertFalse(response.data["command_dispatch_enabled"])

    def test_snapshot_unavailable_is_explicit(self):
        response = self.api(self.owner).get(
            f"{BASE}/services/{self.service.pk}/latest-snapshot/"
        )
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["available"])
        self.assertIn("reason", response.data)

    def test_snapshot_and_health_reflect_ingested_data(self):
        endpoint = IntegrationEndpoint.objects.create(name="st-api")
        self.service.endpoint = endpoint
        self.service.save(update_fields=["endpoint"])
        ingest_snapshot(endpoint, snapshot_payload())

        snapshot = self.api(self.owner).get(
            f"{BASE}/services/{self.service.pk}/latest-snapshot/"
        )
        self.assertTrue(snapshot.data["available"])
        self.assertEqual(snapshot.data["positions"], 1)
        self.assertNotIn("raw_payload", snapshot.data)

        health = self.api(self.owner).get(
            f"{BASE}/services/{self.service.pk}/health/"
        )
        self.assertIn("UNPROTECTED_POSITIONS", health.data["warnings"])
        self.assertEqual(health.data["snapshot"]["freshness"], "LIVE")

    def test_health_is_scoped_to_the_service_endpoint(self):
        own_endpoint = IntegrationEndpoint.objects.create(name="own-endpoint")
        other_endpoint = IntegrationEndpoint.objects.create(name="other-endpoint")
        self.service.endpoint = own_endpoint
        self.service.save(update_fields=["endpoint"])
        ingest_snapshot(other_endpoint, snapshot_payload())

        health = self.api(self.owner).get(
            f"{BASE}/services/{self.service.pk}/health/"
        )
        self.assertFalse(health.data["snapshot"]["available"])
        self.assertIn("NO_SNAPSHOT", health.data["warnings"])

    def test_events_are_paginated(self):
        from apps.integration.lifecycle import record_lifecycle_event
        from apps.integration.models import ServiceLifecycleEvent

        for _ in range(3):
            record_lifecycle_event(
                service=self.service,
                event_type=ServiceLifecycleEvent.EventType.HEALTH_CHECK,
            )
        first = self.api(self.owner).get(
            f"{BASE}/services/{self.service.pk}/events/?limit=2&offset=0"
        )
        self.assertEqual(first.data["count"], 4)  # registration + 3
        self.assertEqual(len(first.data["results"]), 2)
        second = self.api(self.owner).get(
            f"{BASE}/services/{self.service.pk}/events/?limit=2&offset=2"
        )
        self.assertEqual(len(second.data["results"]), 2)

    def test_owner_cannot_register_service(self):
        response = self.api(self.owner).post(
            f"{BASE}/services/",
            {"name": "new", "strategy": "st-daily-touch"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_manager_registers_service_with_policy_mode(self):
        response = self.api(self.manager).post(
            f"{BASE}/services/",
            {"name": "ST ops", "strategy": "st-daily-touch"},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["execution_mode"], "LIVE")
        self.assert_safe(response.data)

        paper = self.api(self.manager).post(
            f"{BASE}/services/",
            {"name": "Index ops", "strategy": "index-avg"},
            format="json",
        )
        self.assertEqual(paper.status_code, 201)
        self.assertEqual(paper.data["execution_mode"], "PAPER")


class CommandApiTests(ApiBase):
    def _create(self, client, **extra):
        payload = {
            "service": str(self.service.pk),
            "action": "HEALTH_CHECK",
        }
        payload.update(extra)
        return client.post(f"{BASE}/commands/", payload, format="json")

    def test_owner_cannot_request_command(self):
        response = self._create(self.api(self.owner))
        self.assertEqual(response.status_code, 403)

    def test_manager_can_request_command(self):
        response = self._create(self.api(self.manager))
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["state"], "PENDING")
        self.assert_safe(response.data)

    def test_idempotent_request_returns_existing(self):
        first = self._create(self.api(self.manager), idempotency_key="same")
        second = self._create(self.api(self.manager), idempotency_key="same")
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 200)
        self.assertEqual(first.data["id"], second.data["id"])
        self.assertEqual(ServiceCommand.objects.count(), 1)

    def test_invalid_action_rejected(self):
        response = self._create(self.api(self.manager), action="SHELL")
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.data)

    def test_invalid_ttl_rejected(self):
        response = self._create(self.api(self.manager), ttl_seconds=1)
        self.assertEqual(response.status_code, 400)

    def test_unknown_service_is_404(self):
        response = self._create(self.api(self.manager), service=str(uuid.uuid4()))
        self.assertEqual(response.status_code, 404)

    def test_live_start_without_authorization_rejected(self):
        response = self._create(self.api(self.manager), action="START")
        self.assertEqual(response.status_code, 400)

    def test_live_start_with_authorization_allowed(self):
        self._authorize()
        response = self._create(self.api(self.manager), action="START")
        self.assertEqual(response.status_code, 201)

    def test_requester_cannot_approve_own_command(self):
        created = self._create(self.api(self.manager))
        response = self.api(self.manager).post(
            f"{BASE}/commands/{created.data['id']}/approve/", {}, format="json"
        )
        self.assertEqual(response.status_code, 403)

    def test_other_manager_can_approve(self):
        created = self._create(self.api(self.manager))
        response = self.api(self.approver).post(
            f"{BASE}/commands/{created.data['id']}/approve/", {}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["state"], "APPROVED")

    def test_expired_command_approval_returns_400(self):
        created = self._create(self.api(self.manager))
        ServiceCommand.objects.filter(pk=created.data["id"]).update(
            expires_at=timezone.now() - timedelta(seconds=1)
        )
        response = self.api(self.approver).post(
            f"{BASE}/commands/{created.data['id']}/approve/", {}, format="json"
        )
        self.assertEqual(response.status_code, 400)
        self.assertEqual(
            ServiceCommand.objects.get(pk=created.data["id"]).state, "EXPIRED"
        )

    def test_reject_requires_reason(self):
        created = self._create(self.api(self.manager))
        response = self.api(self.approver).post(
            f"{BASE}/commands/{created.data['id']}/reject/", {}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_cross_user_cannot_cancel(self):
        created = self._create(self.api(self.manager))
        response = self.api(self.outsider).post(
            f"{BASE}/commands/{created.data['id']}/cancel/", {}, format="json"
        )
        self.assertEqual(response.status_code, 404)

    def test_command_list_scoped_by_requester(self):
        self._create(self.api(self.manager))
        owner_view = self.api(self.owner).get(f"{BASE}/commands/")
        manager_view = self.api(self.manager).get(f"{BASE}/commands/")
        self.assertEqual(owner_view.data["count"], 0)
        self.assertEqual(manager_view.data["count"], 1)


class LiveAuthorizationApiTests(ApiBase):
    def _request(self, client, strategy="st-daily-touch", account=None):
        account = account or self.live_account
        return client.post(
            f"{BASE}/live-authorizations/",
            {
                "strategy": strategy,
                "trading_account": str(account.pk),
                "reason": "integration review",
            },
            format="json",
        )

    def test_request_creates_pending(self):
        response = self._request(self.api(self.owner))
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "PENDING")

    def test_index_authorization_rejected(self):
        index_account = self.owner.trading_accounts.create(
            name="Index live",
            external_ref="ZR-INDEX-API",
            environment="LIVE",
        )
        index_account.strategies.add(self.index_strategy)
        response = self._request(self.api(self.owner), strategy="index-avg", account=index_account)
        self.assertEqual(response.status_code, 400)

    def test_manager_without_live_permission_cannot_grant(self):
        created = self._request(self.api(self.owner))
        response = self.api(self.manager).post(
            f"{BASE}/live-authorizations/{created.data['id']}/grant/", {}, format="json"
        )
        self.assertEqual(response.status_code, 403)

    def test_approver_can_grant_and_revoke(self):
        created = self._request(self.api(self.owner))
        granted = self.api(self.approver).post(
            f"{BASE}/live-authorizations/{created.data['id']}/grant/", {}, format="json"
        )
        self.assertEqual(granted.status_code, 200)
        self.assertEqual(granted.data["status"], "ACTIVE")

        revoked = self.api(self.approver).post(
            f"{BASE}/live-authorizations/{created.data['id']}/revoke/",
            {"reason": "review"},
            format="json",
        )
        self.assertEqual(revoked.status_code, 200)
        self.assertEqual(revoked.data["status"], "REVOKED")

    def test_list_scoped_to_user(self):
        self._request(self.api(self.owner))
        self.assertEqual(
            self.api(self.owner).get(f"{BASE}/live-authorizations/").data.__len__(), 1
        )
        self.assertEqual(
            self.api(self.outsider).get(f"{BASE}/live-authorizations/").data.__len__(), 0
        )


class ExecutionModeApiTests(ApiBase):
    def test_list_modes(self):
        response = self.api(self.owner).get(f"{BASE}/execution-modes/")
        self.assertEqual(response.status_code, 200)
        by_strategy = {row["strategy"]: row for row in response.data}
        self.assertEqual(by_strategy["st-daily-touch"]["mode"], "LIVE")
        self.assertEqual(by_strategy["index-avg"]["mode"], "PAPER")

    def test_index_cannot_change_to_live(self):
        response = self.api(self.approver).post(
            f"{BASE}/execution-modes/index-avg/change/",
            {"mode": "LIVE"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_unauthorized_user_cannot_change_mode(self):
        response = self.api(self.owner).post(
            f"{BASE}/execution-modes/st-daily-touch/change/",
            {"mode": "PAPER"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)


class TradingAccountApiTests(ApiBase):
    def test_owner_cannot_create_account(self):
        response = self.api(self.owner).post(
            f"{BASE}/trading-accounts/",
            {"name": "x", "external_ref": "X1"},
            format="json",
        )
        self.assertEqual(response.status_code, 403)

    def test_manager_creates_account_without_secrets(self):
        response = self.api(self.manager).post(
            f"{BASE}/trading-accounts/",
            {
                "name": "Ops account",
                "external_ref": "ZR-OPS",
                "environment": "LIVE",
                "password": "should-be-ignored",
                "api_secret": "should-be-ignored",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assert_safe(response.data)

    def test_duplicate_reference_rejected(self):
        payload = {"name": "dup", "external_ref": "ZR-DUP"}
        first = self.api(self.manager).post(
            f"{BASE}/trading-accounts/", payload, format="json"
        )
        second = self.api(self.manager).post(
            f"{BASE}/trading-accounts/", payload, format="json"
        )
        self.assertEqual(first.status_code, 201)
        self.assertEqual(second.status_code, 400)

    def test_lists_only_own_accounts(self):
        response = self.api(self.owner).get(f"{BASE}/trading-accounts/")
        self.assertEqual(response.status_code, 200)
        refs = {row["external_ref"] for row in response.data}
        self.assertEqual(refs, {"ZR-OWNER", "PAPER-OWNER"})
