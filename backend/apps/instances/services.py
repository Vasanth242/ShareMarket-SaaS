"""Strategy instance lifecycle and instance-scoped state services."""
from __future__ import annotations

from django.db import transaction

from apps.audit.services import record as audit_record
from apps.notifications.services import notify
from apps.plugins.registry import get_registry
from apps.subscriptions import entitlements

from .models import StrategyInstance, StrategyInstanceState


class InstanceError(ValueError):
    pass


class StateConflictError(InstanceError):
    pass


_ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    StrategyInstance.Status.CREATED: {
        StrategyInstance.Status.CONFIGURED,
        StrategyInstance.Status.DISABLED,
    },
    StrategyInstance.Status.CONFIGURED: {
        StrategyInstance.Status.READY,
        StrategyInstance.Status.RUNNING,
        StrategyInstance.Status.DISABLED,
    },
    StrategyInstance.Status.READY: {
        StrategyInstance.Status.RUNNING,
        StrategyInstance.Status.CONFIGURED,
        StrategyInstance.Status.DISABLED,
    },
    StrategyInstance.Status.RUNNING: {
        StrategyInstance.Status.STOPPING,
        StrategyInstance.Status.STOPPED,
        StrategyInstance.Status.ERROR,
        StrategyInstance.Status.DISABLED,
    },
    StrategyInstance.Status.STOPPING: {
        StrategyInstance.Status.STOPPED,
        StrategyInstance.Status.ERROR,
    },
    StrategyInstance.Status.STOPPED: {
        StrategyInstance.Status.READY,
        StrategyInstance.Status.CONFIGURED,
        StrategyInstance.Status.RUNNING,
        StrategyInstance.Status.DISABLED,
    },
    StrategyInstance.Status.ERROR: {
        StrategyInstance.Status.CONFIGURED,
        StrategyInstance.Status.STOPPED,
        StrategyInstance.Status.DISABLED,
    },
    StrategyInstance.Status.DISABLED: {StrategyInstance.Status.CONFIGURED},
}


def _transition(instance: StrategyInstance, target: str) -> None:
    if instance.status == target:
        return
    if target not in _ALLOWED_TRANSITIONS.get(instance.status, set()):
        raise InstanceError(
            f"Cannot move instance from {instance.status} to {target}."
        )


def _registered_plugin(strategy_slug: str):
    record = get_registry().find_by_strategy_slug(strategy_slug)
    if record is None:
        raise InstanceError(
            f"No registered plugin is available for strategy '{strategy_slug}'."
        )
    return record


def _ensure_entitled(user, strategy_slug: str) -> None:
    if not entitlements.is_entitled(user, strategy_slug):
        raise InstanceError(
            f"User is not entitled to strategy '{strategy_slug}'."
        )


def _validate_config(plugin, config: dict) -> None:
    errors = plugin.validate_config(config)
    if errors:
        raise InstanceError("Invalid configuration: " + "; ".join(errors))


@transaction.atomic
def create_instance(
    *,
    user,
    strategy,
    name: str,
    config: dict | None = None,
    execution_mode: str = StrategyInstance.ExecutionMode.PAPER,
) -> StrategyInstance:
    if execution_mode == StrategyInstance.ExecutionMode.LIVE:
        raise InstanceError("Live execution is not available.")
    record = _registered_plugin(strategy.slug)
    _ensure_entitled(user, strategy.slug)

    effective_config = dict(config) if config is not None else dict(
        record.metadata.default_config
    )
    _validate_config(record.plugin, effective_config)

    instance = StrategyInstance.objects.create(
        user=user,
        strategy=strategy,
        plugin_id=record.metadata.plugin_id,
        plugin_version=record.metadata.plugin_version,
        name=name[:150],
        config=effective_config,
        execution_mode=StrategyInstance.ExecutionMode.PAPER,
        status=StrategyInstance.Status.CONFIGURED,
        health=StrategyInstance.Health.UNKNOWN,
    )
    audit_record(
        event="instance.created",
        actor=user,
        user=user,
        resource_type="StrategyInstance",
        resource_id=str(instance.pk),
        metadata={"plugin_id": instance.plugin_id},
    )
    notify(
        event_type="instance.created",
        title=f"Strategy instance created: {instance.name}",
        severity="INFO",
        user=user,
        metadata={"instance_id": str(instance.pk)},
    )
    return instance


@transaction.atomic
def configure_instance(instance: StrategyInstance, config: dict) -> StrategyInstance:
    record = _registered_plugin(instance.strategy.slug)
    _validate_config(record.plugin, config)
    if instance.status == StrategyInstance.Status.RUNNING:
        raise InstanceError("Stop the instance before changing configuration.")
    instance.config = dict(config)
    if instance.status in (StrategyInstance.Status.DISABLED, StrategyInstance.Status.ERROR):
        instance.status = StrategyInstance.Status.CONFIGURED
    elif instance.status == StrategyInstance.Status.CREATED:
        instance.status = StrategyInstance.Status.CONFIGURED
    instance.save()
    audit_record(
        event="instance.configured",
        actor=instance.user,
        user=instance.user,
        resource_type="StrategyInstance",
        resource_id=str(instance.pk),
    )
    return instance


@transaction.atomic
def start_instance(instance: StrategyInstance) -> StrategyInstance:
    _ensure_entitled(instance.user, instance.strategy.slug)
    _transition(instance, StrategyInstance.Status.RUNNING)
    instance.status = StrategyInstance.Status.RUNNING
    instance.health = StrategyInstance.Health.OK
    instance.health_message = "Running (paper foundation; no live execution)"
    instance.save()
    audit_record(
        event="instance.started",
        actor=instance.user,
        user=instance.user,
        resource_type="StrategyInstance",
        resource_id=str(instance.pk),
    )
    notify(
        event_type="instance.started",
        title=f"Strategy instance started: {instance.name}",
        severity="SUCCESS",
        user=instance.user,
        metadata={"instance_id": str(instance.pk)},
    )
    return instance


@transaction.atomic
def stop_instance(instance: StrategyInstance) -> StrategyInstance:
    _transition(instance, StrategyInstance.Status.STOPPED)
    instance.status = StrategyInstance.Status.STOPPED
    instance.health = StrategyInstance.Health.UNKNOWN
    instance.health_message = ""
    instance.save()
    audit_record(
        event="instance.stopped",
        actor=instance.user,
        user=instance.user,
        resource_type="StrategyInstance",
        resource_id=str(instance.pk),
    )
    notify(
        event_type="instance.stopped",
        title=f"Strategy instance stopped: {instance.name}",
        severity="INFO",
        user=instance.user,
        metadata={"instance_id": str(instance.pk)},
    )
    return instance


@transaction.atomic
def disable_instance(instance: StrategyInstance) -> StrategyInstance:
    _transition(instance, StrategyInstance.Status.DISABLED)
    instance.status = StrategyInstance.Status.DISABLED
    instance.save()
    audit_record(
        event="instance.disabled",
        actor=instance.user,
        user=instance.user,
        resource_type="StrategyInstance",
        resource_id=str(instance.pk),
    )
    return instance


@transaction.atomic
def enable_instance(instance: StrategyInstance) -> StrategyInstance:
    _transition(instance, StrategyInstance.Status.CONFIGURED)
    instance.status = StrategyInstance.Status.CONFIGURED
    instance.save()
    return instance


@transaction.atomic
def set_health(instance: StrategyInstance, health: str, message: str = "") -> StrategyInstance:
    instance.health = health
    instance.health_message = message[:255]
    instance.save(update_fields=["health", "health_message", "updated_at"])
    return instance


# --- Instance-scoped persistent state ---------------------------------------
def get_state(instance: StrategyInstance, namespace: str, key: str):
    return StrategyInstanceState.objects.filter(
        instance=instance, namespace=namespace, key=key
    ).first()


def list_state(instance: StrategyInstance, namespace: str | None = None):
    qs = StrategyInstanceState.objects.filter(instance=instance)
    if namespace:
        qs = qs.filter(namespace=namespace)
    return qs


@transaction.atomic
def set_state(
    instance: StrategyInstance,
    namespace: str,
    key: str,
    value,
    expected_version: int | None = None,
) -> StrategyInstanceState:
    if not namespace or not key:
        raise InstanceError("namespace and key are required.")
    entry = (
        StrategyInstanceState.objects.select_for_update()
        .filter(instance=instance, namespace=namespace, key=key)
        .first()
    )
    if entry is None:
        if expected_version not in (None, 0):
            raise StateConflictError("State does not exist at the expected version.")
        return StrategyInstanceState.objects.create(
            instance=instance, namespace=namespace, key=key, value=value, version=1
        )
    if expected_version is not None and entry.version != expected_version:
        raise StateConflictError(
            f"State version conflict: expected {expected_version}, found {entry.version}."
        )
    entry.value = value
    entry.version = entry.version + 1
    entry.save(update_fields=["value", "version", "updated_at"])
    return entry
