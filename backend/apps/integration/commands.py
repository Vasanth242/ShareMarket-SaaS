"""Allowlisted external-service command lifecycle.

Creating or approving a command never performs the operation. Dispatch is
intentionally disabled in this phase: there is no shell, no HTTP control endpoint
and no broker interaction. Approval only records intent.
"""
from __future__ import annotations

import uuid
from datetime import timedelta

from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.audit.services import record as audit_record
from apps.notifications.services import notify_once
from apps.permissions.services import user_has_permission

from .authorization import usable_authorization
from .lifecycle import record_lifecycle_event
from .models import ExternalService, ServiceCommand, ServiceLifecycleEvent

DEFAULT_TTL_SECONDS = 600
MAX_TTL_SECONDS = 3600
MIN_TTL_SECONDS = 60

ALLOWED_ACTIONS = frozenset(ServiceCommand.Action.values)
LIVE_REQUIRED_ACTIONS = frozenset(
    {ServiceCommand.Action.START, ServiceCommand.Action.RESTART}
)

# Only these transitions are ever permitted. DISPATCHED and beyond exist for a
# future, separately approved execution transport.
ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    ServiceCommand.State.PENDING: {
        ServiceCommand.State.APPROVED,
        ServiceCommand.State.REJECTED,
        ServiceCommand.State.CANCELLED,
        ServiceCommand.State.EXPIRED,
    },
    ServiceCommand.State.APPROVED: {
        ServiceCommand.State.DISPATCHED,
        ServiceCommand.State.CANCELLED,
        ServiceCommand.State.EXPIRED,
    },
    ServiceCommand.State.DISPATCHED: {
        ServiceCommand.State.ACKNOWLEDGED,
        ServiceCommand.State.FAILED,
        ServiceCommand.State.EXPIRED,
    },
    ServiceCommand.State.ACKNOWLEDGED: {
        ServiceCommand.State.RUNNING,
        ServiceCommand.State.FAILED,
    },
    ServiceCommand.State.RUNNING: {
        ServiceCommand.State.SUCCEEDED,
        ServiceCommand.State.FAILED,
    },
}

TERMINAL_STATES = frozenset(
    {
        ServiceCommand.State.REJECTED,
        ServiceCommand.State.SUCCEEDED,
        ServiceCommand.State.FAILED,
        ServiceCommand.State.EXPIRED,
        ServiceCommand.State.CANCELLED,
    }
)


class CommandError(ValueError):
    """Invalid command request or transition (HTTP 400)."""


class CommandForbidden(PermissionError):
    """Caller is not permitted to perform this operation (HTTP 403)."""


class CommandExecutionDisabled(RuntimeError):
    """Dispatch is disabled by policy in Phase 14E."""


def _require_manager(actor) -> None:
    if not user_has_permission(actor, "integration.manage"):
        raise CommandForbidden("Missing permission: integration.manage.")


def _assert_transition(command: ServiceCommand, target: str) -> None:
    if target not in ALLOWED_TRANSITIONS.get(command.state, set()):
        raise CommandError(f"Cannot move command from {command.state} to {target}.")


def _live_guard(service: ExternalService, action: str):
    """Return the service owner's authorization that permits a LIVE action.

    Authorization belongs to the trading identity (the service owner), not to the
    operator requesting the command.
    """
    if service.execution_mode != "LIVE" or action not in LIVE_REQUIRED_ACTIONS:
        return None
    if service.trading_account_id is None:
        raise CommandError(
            "Service has no linked trading account; LIVE commands cannot be authorized."
        )
    authorization = usable_authorization(
        service.owner, service.strategy, service.trading_account
    )
    if authorization is None:
        raise CommandError(
            "No usable LIVE authorization exists for this service and account."
        )
    return authorization


@transaction.atomic
def create_command(
    *,
    service: ExternalService,
    action: str,
    user,
    idempotency_key: str = "",
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
    reason: str = "",
) -> tuple[ServiceCommand, bool]:
    _require_manager(user)

    if not service.is_enabled:
        raise CommandError("Service is disabled; commands cannot be requested.")
    if action not in ALLOWED_ACTIONS:
        raise CommandError("Action is not allowlisted.")
    if not isinstance(ttl_seconds, int) or not (
        MIN_TTL_SECONDS <= ttl_seconds <= MAX_TTL_SECONDS
    ):
        raise CommandError(
            f"ttl_seconds must be between {MIN_TTL_SECONDS} and {MAX_TTL_SECONDS}."
        )

    key = (idempotency_key or "").strip()[:64]
    if key:
        existing = ServiceCommand.objects.filter(
            service=service, action=action, idempotency_key=key
        ).first()
        if existing is not None:
            return existing, False

    authorization = _live_guard(service, action)
    now = timezone.now()
    try:
        command = ServiceCommand.objects.create(
            service=service,
            action=action,
            requested_by=user,
            expires_at=now + timedelta(seconds=ttl_seconds),
            state=ServiceCommand.State.PENDING,
            reason=(reason or "")[:255],
            correlation_id=uuid.uuid4().hex,
            idempotency_key=key,
            live_authorization=authorization,
        )
    except IntegrityError as exc:  # pragma: no cover - constraint race
        raise CommandError("Duplicate command request.") from exc

    record_lifecycle_event(
        service=service,
        event_type=ServiceLifecycleEvent.EventType.COMMAND_REQUESTED,
        actor=user,
        correlation_id=command.correlation_id,
        metadata={"command_id": str(command.pk), "action": action},
    )
    audit_record(
        event="integration.command.requested",
        actor=user,
        user=user,
        resource_type="ServiceCommand",
        resource_id=str(command.pk),
        correlation_id=command.correlation_id,
        metadata={
            "service_id": str(service.pk),
            "action": action,
            "expires_at": command.expires_at.isoformat(),
        },
    )
    notify_once(
        event_type="integration.command.requested",
        dedupe_key=str(command.pk),
        title=f"Command requested: {action} {service.name}",
        severity="INFO",
        user=service.owner,
        metadata={"command_id": str(command.pk), "action": action},
    )
    return command, True


def approve_command(
    *, command: ServiceCommand, approver, reason: str = ""
) -> ServiceCommand:
    _require_manager(approver)
    if command.state != ServiceCommand.State.PENDING:
        raise CommandError(f"Cannot approve a command in state {command.state}.")
    if command.is_expired():
        # Persist the expiry before raising: the caller's exception must not roll
        # back the state change.
        _mark_expired(command)
        raise CommandError("Command has expired and cannot be approved.")
    if (
        getattr(approver, "pk", None) == command.requested_by_id
        and not getattr(approver, "is_superuser", False)
    ):
        raise CommandForbidden("The requesting user cannot approve their own command.")

    authorization = _live_guard(command.service, command.action)

    with transaction.atomic():
        locked = ServiceCommand.objects.select_for_update().get(pk=command.pk)
        if locked.state != ServiceCommand.State.PENDING:
            raise CommandError(f"Cannot approve a command in state {locked.state}.")
        if locked.is_expired():
            raise CommandError("Command has expired and cannot be approved.")

        if authorization is not None:
            locked.live_authorization = authorization
        _assert_transition(locked, ServiceCommand.State.APPROVED)
        locked.state = ServiceCommand.State.APPROVED
        locked.approved_by = approver
        locked.approved_at = timezone.now()
        if reason:
            locked.reason = reason[:255]
        locked.save(
            update_fields=[
                "state",
                "approved_by",
                "approved_at",
                "reason",
                "live_authorization",
                "updated_at",
            ]
        )
        record_lifecycle_event(
            service=locked.service,
            event_type=ServiceLifecycleEvent.EventType.COMMAND_APPROVED,
            actor=approver,
            correlation_id=locked.correlation_id,
            metadata={"command_id": str(locked.pk), "action": locked.action},
        )
        audit_record(
            event="integration.command.approved",
            actor=approver,
            user=locked.requested_by,
            resource_type="ServiceCommand",
            resource_id=str(locked.pk),
            correlation_id=locked.correlation_id,
            metadata={"action": locked.action, "service_id": str(locked.service_id)},
        )
        notify_once(
            event_type="integration.command.approved",
            dedupe_key=str(locked.pk),
            title=f"Command approved: {locked.action} {locked.service.name}",
            severity="INFO",
            user=locked.requested_by,
            metadata={"command_id": str(locked.pk)},
        )
    return locked


@transaction.atomic
def reject_command(
    *, command: ServiceCommand, actor, reason: str
) -> ServiceCommand:
    _require_manager(actor)
    if command.state != ServiceCommand.State.PENDING:
        raise CommandError(f"Cannot reject a command in state {command.state}.")
    if not reason or not reason.strip():
        raise CommandError("A rejection reason is required.")

    _assert_transition(command, ServiceCommand.State.REJECTED)
    command.state = ServiceCommand.State.REJECTED
    command.rejected_reason = reason[:255]
    command.completed_at = timezone.now()
    command.save(
        update_fields=["state", "rejected_reason", "completed_at", "updated_at"]
    )
    record_lifecycle_event(
        service=command.service,
        event_type=ServiceLifecycleEvent.EventType.COMMAND_REJECTED,
        actor=actor,
        result=ServiceLifecycleEvent.Result.INFO,
        correlation_id=command.correlation_id,
        error_summary=reason[:255],
        metadata={"command_id": str(command.pk)},
    )
    audit_record(
        event="integration.command.rejected",
        actor=actor,
        user=command.requested_by,
        resource_type="ServiceCommand",
        resource_id=str(command.pk),
        outcome="FAILED",
        reason=reason[:255],
        correlation_id=command.correlation_id,
    )
    notify_once(
        event_type="integration.command.rejected",
        dedupe_key=str(command.pk),
        title=f"Command rejected: {command.action} {command.service.name}",
        body=reason[:255],
        severity="WARN",
        user=command.requested_by,
        metadata={"command_id": str(command.pk)},
    )
    return command


@transaction.atomic
def cancel_command(*, command: ServiceCommand, actor) -> ServiceCommand:
    is_requester = getattr(actor, "pk", None) == command.requested_by_id
    if not is_requester:
        _require_manager(actor)
    if command.state not in (
        ServiceCommand.State.PENDING,
        ServiceCommand.State.APPROVED,
    ):
        raise CommandError(f"Cannot cancel a command in state {command.state}.")

    _assert_transition(command, ServiceCommand.State.CANCELLED)
    command.state = ServiceCommand.State.CANCELLED
    command.completed_at = timezone.now()
    command.save(update_fields=["state", "completed_at", "updated_at"])
    record_lifecycle_event(
        service=command.service,
        event_type=ServiceLifecycleEvent.EventType.COMMAND_CANCELLED,
        actor=actor,
        correlation_id=command.correlation_id,
        metadata={"command_id": str(command.pk)},
    )
    audit_record(
        event="integration.command.cancelled",
        actor=actor,
        user=command.requested_by,
        resource_type="ServiceCommand",
        resource_id=str(command.pk),
        correlation_id=command.correlation_id,
    )
    notify_once(
        event_type="integration.command.cancelled",
        dedupe_key=str(command.pk),
        title=f"Command cancelled: {command.action} {command.service.name}",
        severity="INFO",
        user=command.requested_by,
        metadata={"command_id": str(command.pk)},
    )
    return command


def _mark_expired(command: ServiceCommand) -> None:
    command.state = ServiceCommand.State.EXPIRED
    command.completed_at = timezone.now()
    command.error_summary = "Command expired before dispatch."
    command.save(
        update_fields=["state", "completed_at", "error_summary", "updated_at"]
    )
    record_lifecycle_event(
        service=command.service,
        event_type=ServiceLifecycleEvent.EventType.COMMAND_FAILED,
        result=ServiceLifecycleEvent.Result.FAILED,
        correlation_id=command.correlation_id,
        error_summary="Command expired before dispatch.",
        metadata={"command_id": str(command.pk)},
    )
    notify_once(
        event_type="integration.command.failed",
        dedupe_key=str(command.pk),
        title=f"Command failed: {command.action} {command.service.name}",
        body="Command expired before dispatch.",
        severity="ERROR",
        user=command.requested_by,
        metadata={"command_id": str(command.pk)},
    )


@transaction.atomic
def expire_overdue_commands(*, now=None) -> int:
    now = now or timezone.now()
    overdue = ServiceCommand.objects.filter(
        state__in=[ServiceCommand.State.PENDING, ServiceCommand.State.APPROVED],
        expires_at__lte=now,
    )
    count = 0
    for command in overdue:
        _mark_expired(command)
        count += 1
    return count


def dispatch_command(*, command: ServiceCommand) -> None:
    """Deliberately disabled. A future transport requires separate approval."""
    raise CommandExecutionDisabled(
        "Command execution is not enabled. No production operation was performed."
    )
