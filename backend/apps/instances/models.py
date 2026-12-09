"""Strategy instance + instance-scoped state models."""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models

from apps.catalog.models import Strategy


class StrategyInstance(models.Model):
    class Status(models.TextChoices):
        CREATED = "CREATED", "Created"
        CONFIGURED = "CONFIGURED", "Configured"
        READY = "READY", "Ready"
        RUNNING = "RUNNING", "Running"
        STOPPING = "STOPPING", "Stopping"
        STOPPED = "STOPPED", "Stopped"
        ERROR = "ERROR", "Error"
        DISABLED = "DISABLED", "Disabled"

    class ExecutionMode(models.TextChoices):
        PAPER = "PAPER", "Paper"
        LIVE = "LIVE", "Live (unavailable)"

    class Health(models.TextChoices):
        UNKNOWN = "UNKNOWN", "Unknown"
        OK = "OK", "OK"
        DEGRADED = "DEGRADED", "Degraded"
        FAIL = "FAIL", "Fail"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="strategy_instances",
    )
    strategy = models.ForeignKey(
        Strategy, on_delete=models.PROTECT, related_name="instances"
    )
    plugin_id = models.CharField(max_length=100)
    plugin_version = models.CharField(max_length=32, blank=True, default="")
    name = models.CharField(max_length=150)
    config = models.JSONField(default=dict, blank=True)
    execution_mode = models.CharField(
        max_length=10,
        choices=ExecutionMode.choices,
        default=ExecutionMode.PAPER,
    )
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.CREATED
    )
    health = models.CharField(
        max_length=16, choices=Health.choices, default=Health.UNKNOWN
    )
    health_message = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "status"])]

    def __str__(self) -> str:  # pragma: no cover
        return f"Instance<{self.user_id}:{self.strategy_id}:{self.status}>"


class StrategyInstanceState(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    instance = models.ForeignKey(
        StrategyInstance, on_delete=models.CASCADE, related_name="state_entries"
    )
    namespace = models.CharField(max_length=64)
    key = models.CharField(max_length=128)
    value = models.JSONField(default=dict)
    version = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["namespace", "key"]
        constraints = [
            models.UniqueConstraint(
                fields=["instance", "namespace", "key"],
                name="uniq_instance_state_namespace_key",
            )
        ]
        indexes = [models.Index(fields=["instance", "namespace"])]

    def __str__(self) -> str:  # pragma: no cover
        return f"State<{self.instance_id}:{self.namespace}:{self.key}>"
