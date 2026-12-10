"""External-service lifecycle: heartbeat recording and evidence-based status.

A missing heartbeat is never reported as STOPPED. Status is derived from the most
recent heartbeat, the configured interval and the service's last reported state.
"""
from __future__ import annotations

from datetime import timedelta

from django.utils import timezone

from apps.audit.services import record as audit_record
from apps.notifications.services import notify_once

from .models import ExternalService, ServiceHeartbeat, ServiceLifecycleEvent


class LifecycleError(ValueError):
    pass


class ServiceStatus:
    REGISTERED = "REGISTERED"
    DISABLED = "DISABLED"
    RUNNING = "RUNNING"
    STOPPED = "STOPPED"
    DEGRADED = "DEGRADED"
    STALE = "STALE"
    DISCONNECTED = "DISCONNECTED"
    UNKNOWN = "UNKNOWN"


_STALE_FACTOR = 1.5
_DISCONNECTED_FACTOR = 3.0


def service_status(service: ExternalService, now=None) -> dict:
    now = now or timezone.now()
    last = service.heartbeats.order_by("-sequence").first()
    interval = max(5, int(service.heartbeat_interval_seconds or 30))
    base = {
        "registered": True,
        "enabled": service.is_enabled,
        "expected_heartbeat_seconds": interval,
        "last_heartbeat_at": last.captured_at.isoformat() if last else None,
        "heartbeat_sequence": last.sequence if last else None,
        "heartbeat_age_seconds": None,
        "adapter_version": (
            (last.adapter_version if last is not None else service.adapter_version)
            or service.adapter_version
            or None
        ),
        "reported_state": service.reported_state,
    }

    if not service.is_enabled:
        return {
            **base,
            "status": ServiceStatus.DISABLED,
            "reason": "Service is disabled in ShareMarket.",
        }

    if last is None:
        return {
            **base,
            "status": ServiceStatus.UNKNOWN,
            "reason": "No heartbeat has been received; the service state is unknown.",
        }

    age = max(0.0, (now - last.captured_at).total_seconds())
    base["heartbeat_age_seconds"] = int(age)

    if age > interval * _DISCONNECTED_FACTOR:
        return {
            **base,
            "status": ServiceStatus.DISCONNECTED,
            "reason": f"No heartbeat for {int(age)}s (interval {interval}s).",
        }
    if age > interval * _STALE_FACTOR:
        return {
            **base,
            "status": ServiceStatus.STALE,
            "reason": f"Heartbeat delayed: {int(age)}s old.",
        }
    if last.health == ServiceHeartbeat.Health.DEGRADED or (
        service.reported_state == ExternalService.ReportedState.DEGRADED
    ):
        return {
            **base,
            "status": ServiceStatus.DEGRADED,
            "reason": "The service reported a degraded state.",
        }
    if last.health == ServiceHeartbeat.Health.STOPPED or (
        service.reported_state == ExternalService.ReportedState.STOPPED
    ):
        return {
            **base,
            "status": ServiceStatus.STOPPED,
            "reason": "The service reported that it is stopped.",
        }
    if last.health == ServiceHeartbeat.Health.OK:
        return {
            **base,
            "status": ServiceStatus.RUNNING,
            "reason": "Heartbeat is recent and healthy.",
        }
    return {
        **base,
        "status": ServiceStatus.UNKNOWN,
        "reason": "Heartbeat health is unknown.",
    }


def record_heartbeat(
    *,
    service: ExternalService,
    sequence: int,
    captured_at=None,
    health: str = ServiceHeartbeat.Health.OK,
    adapter_version: str = "",
    diagnostics: dict | None = None,
) -> tuple[ServiceHeartbeat, bool]:
    if not isinstance(sequence, int) or sequence < 0:
        raise LifecycleError("sequence must be a non-negative integer.")
    if health not in ServiceHeartbeat.Health.values:
        raise LifecycleError("Unknown heartbeat health value.")
    captured_at = captured_at or timezone.now()
    if captured_at > timezone.now() + timedelta(minutes=5):
        raise LifecycleError("captured_at is implausibly in the future.")

    heartbeat, created = ServiceHeartbeat.objects.get_or_create(
        service=service,
        sequence=sequence,
        defaults={
            "captured_at": captured_at,
            "health": health,
            "adapter_version": (adapter_version or "")[:32],
            "diagnostics": diagnostics or {},
        },
    )
    if not created:
        return heartbeat, False

    updates = []
    if adapter_version and service.adapter_version != adapter_version[:32]:
        service.adapter_version = adapter_version[:32]
        updates.append("adapter_version")
    if health == ServiceHeartbeat.Health.STOPPED:
        service.reported_state = ExternalService.ReportedState.STOPPED
        updates.append("reported_state")
    elif health == ServiceHeartbeat.Health.DEGRADED:
        service.reported_state = ExternalService.ReportedState.DEGRADED
        updates.append("reported_state")
    elif health == ServiceHeartbeat.Health.OK and service.reported_state in (
        ExternalService.ReportedState.DISCONNECTED,
        ExternalService.ReportedState.UNKNOWN,
    ):
        service.reported_state = ExternalService.ReportedState.RUNNING
        updates.append("reported_state")
    if updates:
        service.save(update_fields=[*updates, "updated_at"])
    return heartbeat, True


_EVENT_RESULT = {
    ServiceLifecycleEvent.EventType.REGISTERED: ServiceLifecycleEvent.Result.SUCCESS,
    ServiceLifecycleEvent.EventType.STARTED: ServiceLifecycleEvent.Result.SUCCESS,
    ServiceLifecycleEvent.EventType.STOPPED: ServiceLifecycleEvent.Result.INFO,
    ServiceLifecycleEvent.EventType.DEGRADED: ServiceLifecycleEvent.Result.FAILED,
    ServiceLifecycleEvent.EventType.DISCONNECTED: ServiceLifecycleEvent.Result.FAILED,
    ServiceLifecycleEvent.EventType.HEARTBEAT_STALE: ServiceLifecycleEvent.Result.FAILED,
    ServiceLifecycleEvent.EventType.RECOVERED: ServiceLifecycleEvent.Result.SUCCESS,
    ServiceLifecycleEvent.EventType.HEALTH_CHECK: ServiceLifecycleEvent.Result.INFO,
}

_NOTIFY = {
    ServiceLifecycleEvent.EventType.STARTED: ("SUCCESS", "External service started"),
    ServiceLifecycleEvent.EventType.STOPPED: ("INFO", "External service stopped"),
    ServiceLifecycleEvent.EventType.DEGRADED: ("WARN", "External service degraded"),
    ServiceLifecycleEvent.EventType.DISCONNECTED: ("ERROR", "External service disconnected"),
    ServiceLifecycleEvent.EventType.HEARTBEAT_STALE: ("WARN", "External service heartbeat stale"),
    ServiceLifecycleEvent.EventType.RECOVERED: ("SUCCESS", "External service recovered"),
}


def record_lifecycle_event(
    *,
    service: ExternalService,
    event_type: str,
    actor=None,
    result: str | None = None,
    correlation_id: str = "",
    error_summary: str = "",
    metadata: dict | None = None,
    occurred_at=None,
) -> ServiceLifecycleEvent:
    if event_type not in ServiceLifecycleEvent.EventType.values:
        raise LifecycleError("Unknown lifecycle event type.")
    event = ServiceLifecycleEvent.objects.create(
        service=service,
        event_type=event_type,
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        occurred_at=occurred_at or timezone.now(),
        result=result or _EVENT_RESULT.get(event_type, ServiceLifecycleEvent.Result.INFO),
        correlation_id=str(correlation_id or "")[:64],
        error_summary=(error_summary or "")[:255],
        metadata=metadata or {},
    )

    state_map = {
        ServiceLifecycleEvent.EventType.STARTED: ExternalService.ReportedState.RUNNING,
        ServiceLifecycleEvent.EventType.STOPPED: ExternalService.ReportedState.STOPPED,
        ServiceLifecycleEvent.EventType.DEGRADED: ExternalService.ReportedState.DEGRADED,
        ServiceLifecycleEvent.EventType.DISCONNECTED: ExternalService.ReportedState.DISCONNECTED,
        ServiceLifecycleEvent.EventType.RECOVERED: ExternalService.ReportedState.RUNNING,
    }
    new_state = state_map.get(event_type)
    if new_state and service.reported_state != new_state:
        service.reported_state = new_state
        service.save(update_fields=["reported_state", "updated_at"])

    notify = _NOTIFY.get(event_type)
    if notify:
        severity, title = notify
        notify_once(
            event_type=f"integration.service.{event_type.lower()}",
            dedupe_key=str(event.pk),
            title=f"{title}: {service.name}",
            body=error_summary,
            severity=severity,
            user=service.owner,
            metadata={"service_id": str(service.pk), "event": event_type},
        )
    return event


def sync_service_state(service: ExternalService, now=None) -> dict:
    """Record transition events (and notifications) when derived state changes.

    Idempotent: repeated calls with an unchanged state do not create new events.
    Intended for a scheduled health-check command, not for GET handlers.
    """
    status = service_status(service, now=now)
    state = status["status"]
    target = {
        ServiceStatus.DEGRADED: ServiceLifecycleEvent.EventType.DEGRADED,
        ServiceStatus.STALE: ServiceLifecycleEvent.EventType.HEARTBEAT_STALE,
        ServiceStatus.DISCONNECTED: ServiceLifecycleEvent.EventType.DISCONNECTED,
    }.get(state)

    last = service.lifecycle_events.order_by("-occurred_at").first()
    if target is not None:
        if last is None or last.event_type != target:
            record_lifecycle_event(
                service=service,
                event_type=target,
                result=ServiceLifecycleEvent.Result.FAILED,
                error_summary=status["reason"],
                metadata={"derived_status": state},
            )
    elif state == ServiceStatus.RUNNING and last is not None and last.event_type in (
        ServiceLifecycleEvent.EventType.DISCONNECTED,
        ServiceLifecycleEvent.EventType.HEARTBEAT_STALE,
        ServiceLifecycleEvent.EventType.DEGRADED,
        ServiceLifecycleEvent.EventType.STOPPED,
    ):
        record_lifecycle_event(
            service=service,
            event_type=ServiceLifecycleEvent.EventType.RECOVERED,
            result=ServiceLifecycleEvent.Result.SUCCESS,
            metadata={"derived_status": state},
        )
    return status


def register_service(*, owner, strategy, name: str, **fields) -> ExternalService:
    service = ExternalService.objects.create(
        owner=owner, strategy=strategy, name=name, **fields
    )
    record_lifecycle_event(
        service=service,
        event_type=ServiceLifecycleEvent.EventType.REGISTERED,
        actor=owner,
        metadata={"strategy": strategy.slug},
    )
    audit_record(
        event="integration.service.registered",
        actor=owner,
        user=owner,
        resource_type="ExternalService",
        resource_id=str(service.pk),
        metadata={"strategy": strategy.slug, "name": service.name},
    )
    return service
