"""Read-only integration models for an externally executed strategy (ST live).

ShareMarket observes an external trading process; it never executes for it. Live
records are kept separate from paper records (`mode`), broker-confirmed values are
kept separate from strategy-reported values, and uncertain quantities stay NULL
rather than being replaced by a requested quantity.
"""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models


class IntegrationEndpoint(models.Model):
    """A registered external state publisher (read-only adapter)."""

    class Kind(models.TextChoices):
        SNAPSHOT_PULL = "snapshot_pull", "Snapshot pull"
        SNAPSHOT_PUSH = "snapshot_push", "Snapshot push"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=100, unique=True)
    kind = models.CharField(
        max_length=20, choices=Kind.choices, default=Kind.SNAPSHOT_PULL
    )
    schema_version = models.CharField(max_length=16, default="1.0")
    is_enabled = models.BooleanField(default=True)
    last_seen_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:  # pragma: no cover
        return f"IntegrationEndpoint<{self.name}>"


class IntegrationHeartbeat(models.Model):
    class Health(models.TextChoices):
        OK = "OK", "OK"
        DELAYED = "DELAYED", "Delayed"
        STALE = "STALE", "Stale"
        DOWN = "DOWN", "Down"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    endpoint = models.ForeignKey(
        IntegrationEndpoint, on_delete=models.CASCADE, related_name="heartbeats"
    )
    sequence = models.BigIntegerField()
    captured_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)
    age_ms = models.BigIntegerField(null=True, blank=True)
    health = models.CharField(max_length=10, choices=Health.choices, default=Health.OK)
    payload_sha256 = models.CharField(max_length=64, blank=True, default="")

    class Meta:
        ordering = ["-sequence"]
        constraints = [
            models.UniqueConstraint(
                fields=["endpoint", "sequence"], name="uniq_endpoint_heartbeat_sequence"
            )
        ]
        indexes = [models.Index(fields=["endpoint", "-captured_at"])]

    def __str__(self) -> str:  # pragma: no cover
        return f"Heartbeat<{self.endpoint_id}:{self.sequence}>"


class IntegrationSnapshot(models.Model):
    """Immutable accepted/rejected snapshot; history is never rewritten."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    endpoint = models.ForeignKey(
        IntegrationEndpoint, on_delete=models.CASCADE, related_name="snapshots"
    )
    snapshot_id = models.UUIDField()
    sequence = models.BigIntegerField()
    schema_version = models.CharField(max_length=16, default="1.0")
    captured_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)
    trading_date = models.DateField(null=True, blank=True)
    payload_sha256 = models.CharField(max_length=64)
    raw_payload = models.JSONField(default=dict)
    accepted = models.BooleanField(default=True)
    rejection_reason = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["-sequence"]
        constraints = [
            models.UniqueConstraint(
                fields=["endpoint", "snapshot_id"], name="uniq_endpoint_snapshot_id"
            ),
            models.UniqueConstraint(
                fields=["endpoint", "sequence"], name="uniq_endpoint_snapshot_sequence"
            ),
        ]
        indexes = [
            models.Index(fields=["endpoint", "-captured_at"]),
            models.Index(fields=["accepted", "-received_at"]),
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"Snapshot<{self.endpoint_id}:{self.sequence}>"


class ExternalPosition(models.Model):
    """Strategy-owned (or unknown-ownership) position reported by the external app."""

    class PositionStatus(models.TextChoices):
        OPEN = "OPEN", "Open"
        PENDING = "PENDING", "Pending"
        CLOSED = "CLOSED", "Closed"
        UNKNOWN = "UNKNOWN", "Unknown"

    class ProtectionState(models.TextChoices):
        PROTECTED = "PROTECTED", "Protected"
        UNPROTECTED = "UNPROTECTED", "Unprotected"
        UNKNOWN = "UNKNOWN", "Unknown"
        CANCEL_UNCERTAIN = "CANCEL_UNCERTAIN", "Cancel uncertain"

    class Ownership(models.TextChoices):
        STRATEGY = "STRATEGY", "Strategy owned"
        UNKNOWN = "UNKNOWN", "Unknown ownership"
        MANUAL = "MANUAL", "Manual"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    endpoint = models.ForeignKey(
        IntegrationEndpoint, on_delete=models.CASCADE, related_name="positions"
    )
    instance = models.ForeignKey(
        "instances.StrategyInstance",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="external_positions",
    )
    mode = models.CharField(max_length=10, default="LIVE")
    symbol = models.CharField(max_length=100)
    side = models.CharField(max_length=8, default="LONG")
    original_qty = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    filled_entry_qty = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    remaining_qty = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    avg_entry_price = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    strategy_sl = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    broker_verified_sl = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    target1 = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    target2 = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    t1_status = models.CharField(max_length=16, blank=True, default="")
    t2_status = models.CharField(max_length=16, blank=True, default="")
    protection_state = models.CharField(
        max_length=20, choices=ProtectionState.choices, default=ProtectionState.UNKNOWN
    )
    position_status = models.CharField(
        max_length=10, choices=PositionStatus.choices, default=PositionStatus.UNKNOWN
    )
    ownership = models.CharField(
        max_length=10, choices=Ownership.choices, default=Ownership.UNKNOWN
    )
    trading_date = models.DateField(null=True, blank=True)
    last_snapshot = models.ForeignKey(
        IntegrationSnapshot,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="positions",
    )
    strategy_reported_at = models.DateTimeField(null=True, blank=True)
    broker_verified_at = models.DateTimeField(null=True, blank=True)
    opened_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["symbol"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(remaining_qty__gte=0) | models.Q(remaining_qty__isnull=True),
                name="extpos_remaining_qty_non_negative",
            )
        ]
        indexes = [
            models.Index(fields=["endpoint", "symbol"]),
            models.Index(fields=["instance", "position_status"]),
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"ExternalPosition<{self.symbol}:{self.position_status}>"


class ExternalOrder(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    endpoint = models.ForeignKey(
        IntegrationEndpoint, on_delete=models.CASCADE, related_name="orders"
    )
    position = models.ForeignKey(
        ExternalPosition,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="orders",
    )
    instance = models.ForeignKey(
        "instances.StrategyInstance",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="external_orders",
    )
    mode = models.CharField(max_length=10, default="LIVE")
    symbol = models.CharField(max_length=100)
    broker_order_id = models.CharField(max_length=64, blank=True, default="")
    intent_type = models.CharField(max_length=16, blank=True, default="")
    order_type = models.CharField(max_length=10, blank=True, default="")
    side = models.CharField(max_length=8, blank=True, default="")
    quantity = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    filled_quantity = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    price = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    trigger_price = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    status = models.CharField(max_length=20, blank=True, default="")
    uncertain = models.BooleanField(default=False)
    source = models.CharField(max_length=16, default="st_reported")
    broker_payload_sha256 = models.CharField(max_length=64, blank=True, default="")
    event_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["endpoint", "broker_order_id"],
                condition=~models.Q(broker_order_id=""),
                name="uniq_endpoint_broker_order",
            )
        ]
        indexes = [models.Index(fields=["endpoint", "status"])]

    def __str__(self) -> str:  # pragma: no cover
        return f"ExternalOrder<{self.symbol}:{self.status}>"


class ExecutionEvent(models.Model):
    """Append-only execution ledger.

    Only services append. There is no update/delete path in application code.
    """

    class Authority(models.TextChoices):
        STRATEGY_REPORTED = "strategy_reported", "Strategy reported"
        BROKER_CONFIRMED = "broker_confirmed", "Broker confirmed"
        SHAREMARKET = "sharemarket", "ShareMarket"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event_key = models.CharField(max_length=64, unique=True)
    event_type = models.CharField(max_length=48)
    strategy_slug = models.CharField(max_length=100)
    endpoint = models.ForeignKey(
        IntegrationEndpoint,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="events",
    )
    instance = models.ForeignKey(
        "instances.StrategyInstance",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="execution_events",
    )
    position = models.ForeignKey(
        ExternalPosition,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="events",
    )
    mode = models.CharField(max_length=10, default="LIVE")
    broker_order_id = models.CharField(max_length=64, blank=True, default="")
    source_system = models.CharField(max_length=32, default="st_adapter")
    source_authority = models.CharField(
        max_length=20, choices=Authority.choices, default=Authority.STRATEGY_REPORTED
    )
    event_at = models.DateTimeField()
    trading_date = models.DateField(null=True, blank=True)
    previous_state = models.JSONField(default=dict, blank=True)
    new_state = models.JSONField(default=dict, blank=True)
    quantity = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    price = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    reason = models.CharField(max_length=255, blank=True, default="")
    correlation_id = models.CharField(max_length=64, blank=True, default="")
    payload_sha256 = models.CharField(max_length=64, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-event_at"]
        indexes = [
            models.Index(fields=["strategy_slug", "-event_at"]),
            models.Index(fields=["instance", "-event_at"]),
            models.Index(fields=["position", "-event_at"]),
            models.Index(fields=["event_type", "-event_at"]),
            models.Index(fields=["broker_order_id"]),
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"ExecutionEvent<{self.event_type}:{self.event_key[:12]}>"


class ReconciliationRun(models.Model):
    class Status(models.TextChoices):
        OK = "OK", "OK"
        ISSUES = "ISSUES", "Issues"
        ERROR = "ERROR", "Error"

    class Trigger(models.TextChoices):
        INGEST = "ingest", "Ingest"
        SCHEDULED = "scheduled", "Scheduled"
        MANUAL = "manual", "Manual"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    endpoint = models.ForeignKey(
        IntegrationEndpoint,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="reconciliation_runs",
    )
    instance = models.ForeignKey(
        "instances.StrategyInstance",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reconciliation_runs",
    )
    trigger = models.CharField(
        max_length=16, choices=Trigger.choices, default=Trigger.INGEST
    )
    snapshot = models.ForeignKey(
        IntegrationSnapshot,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reconciliation_runs",
    )
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OK)
    counts = models.JSONField(default=dict, blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]
        indexes = [models.Index(fields=["endpoint", "-started_at"])]

    def __str__(self) -> str:  # pragma: no cover
        return f"ReconciliationRun<{self.status}>"


class ReconciliationIssue(models.Model):
    class Severity(models.TextChoices):
        INFO = "INFO", "Info"
        WARN = "WARN", "Warning"
        CRITICAL = "CRITICAL", "Critical"

    class Status(models.TextChoices):
        OPEN = "OPEN", "Open"
        ACKNOWLEDGED = "ACKNOWLEDGED", "Acknowledged"
        RESOLVED = "RESOLVED", "Resolved"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    run = models.ForeignKey(
        ReconciliationRun, on_delete=models.CASCADE, related_name="issues"
    )
    position = models.ForeignKey(
        ExternalPosition,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="issues",
    )
    symbol = models.CharField(max_length=100, blank=True, default="")
    code = models.CharField(max_length=48)
    reconciliation_status = models.CharField(max_length=24, default="MISMATCH")
    severity = models.CharField(
        max_length=10, choices=Severity.choices, default=Severity.WARN
    )
    expected = models.JSONField(default=dict, blank=True)
    observed = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.OPEN)
    detected_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-detected_at"]
        indexes = [
            models.Index(fields=["status", "severity"]),
            models.Index(fields=["symbol"]),
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"ReconciliationIssue<{self.code}:{self.symbol}>"


class RiskEvent(models.Model):
    class Severity(models.TextChoices):
        INFO = "INFO", "Info"
        WARN = "WARN", "Warning"
        CRITICAL = "CRITICAL", "Critical"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    endpoint = models.ForeignKey(
        IntegrationEndpoint,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="risk_events",
    )
    instance = models.ForeignKey(
        "instances.StrategyInstance",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="integration_risk_events",
    )
    position = models.ForeignKey(
        ExternalPosition,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="risk_events",
    )
    code = models.CharField(max_length=48)
    severity = models.CharField(
        max_length=10, choices=Severity.choices, default=Severity.WARN
    )
    detail = models.JSONField(default=dict, blank=True)
    source = models.CharField(max_length=32, default="integration")
    detected_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-detected_at"]
        indexes = [models.Index(fields=["severity", "resolved_at"])]

    def __str__(self) -> str:  # pragma: no cover
        return f"RiskEvent<{self.code}>"


class ServiceHealth(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    service = models.CharField(max_length=32)
    state = models.CharField(max_length=16, default="UNKNOWN")
    detail = models.JSONField(default=dict, blank=True)
    checked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-checked_at"]
        indexes = [models.Index(fields=["service", "-checked_at"])]

    def __str__(self) -> str:  # pragma: no cover
        return f"ServiceHealth<{self.service}:{self.state}>"
