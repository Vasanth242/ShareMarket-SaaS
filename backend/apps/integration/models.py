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
from django.utils import timezone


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


# ---------------------------------------------------------------------------
# Phase 14E — control plane foundations
#
# These models describe ownership, declared execution mode, LIVE authorization
# and external-service lifecycle. They never store broker secrets and never
# execute anything. Execution remains in the external ST process.
# ---------------------------------------------------------------------------


class TradingAccount(models.Model):
    """A trading identity owned by a ShareMarket user.

    Stores only a safe external reference. Credentials and broker tokens are
    explicitly out of scope and must never be added here.
    """

    class Environment(models.TextChoices):
        PAPER = "PAPER", "Paper"
        LIVE = "LIVE", "Live"

    class Broker(models.TextChoices):
        ZERODHA = "ZERODHA", "Zerodha"
        SIMULATED = "SIMULATED", "Simulated"
        OTHER = "OTHER", "Other"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="trading_accounts",
    )
    name = models.CharField(max_length=150)
    external_ref = models.CharField(
        max_length=100,
        help_text="Safe external identifier (e.g. broker client code). Never a secret.",
    )
    broker = models.CharField(
        max_length=16, choices=Broker.choices, default=Broker.ZERODHA
    )
    environment = models.CharField(
        max_length=10, choices=Environment.choices, default=Environment.PAPER
    )
    is_active = models.BooleanField(default=True)
    strategies = models.ManyToManyField(
        "catalog.Strategy", related_name="trading_accounts", blank=True
    )
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "external_ref"], name="uniq_user_trading_account_ref"
            )
        ]
        indexes = [models.Index(fields=["user", "is_active"])]

    def __str__(self) -> str:  # pragma: no cover
        return f"TradingAccount<{self.user_id}:{self.external_ref}>"


class StrategyExecutionMode(models.Model):
    """Declared execution mode policy for a strategy.

    This is a registry-level declaration, not a per-request override. A strategy
    that does not support LIVE can never be placed in LIVE mode.
    """

    class Mode(models.TextChoices):
        PAPER = "PAPER", "Paper"
        LIVE = "LIVE", "Live"

    class Location(models.TextChoices):
        INTERNAL = "INTERNAL", "Internal (ShareMarket)"
        EXTERNAL = "EXTERNAL", "External service"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    strategy = models.OneToOneField(
        "catalog.Strategy",
        on_delete=models.CASCADE,
        related_name="execution_mode_policy",
    )
    mode = models.CharField(max_length=10, choices=Mode.choices, default=Mode.PAPER)
    supports_live = models.BooleanField(default=False)
    execution_location = models.CharField(
        max_length=10, choices=Location.choices, default=Location.INTERNAL
    )
    reason = models.CharField(max_length=255, blank=True, default="")
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="execution_mode_changes",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["strategy__name"]

    def __str__(self) -> str:  # pragma: no cover
        return f"ExecutionMode<{self.strategy_id}:{self.mode}>"


class LiveAuthorization(models.Model):
    """Explicit, expiring authorization for LIVE execution.

    Default is NOT authorized: absence of a row, or a PENDING/REVOKED/EXPIRED row,
    means the user may not act on LIVE. Existing external services are not
    implicitly authorized by this model.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACTIVE = "ACTIVE", "Active"
        REVOKED = "REVOKED", "Revoked"
        EXPIRED = "EXPIRED", "Expired"
        DENIED = "DENIED", "Denied"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="live_authorizations",
    )
    strategy = models.ForeignKey(
        "catalog.Strategy", on_delete=models.PROTECT, related_name="live_authorizations"
    )
    trading_account = models.ForeignKey(
        TradingAccount, on_delete=models.PROTECT, related_name="live_authorizations"
    )
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.PENDING
    )
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="granted_live_authorizations",
    )
    granted_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)
    revoked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="revoked_live_authorizations",
    )
    reason = models.CharField(max_length=255, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "strategy", "trading_account"],
                condition=models.Q(status="ACTIVE"),
                name="uniq_active_live_authorization",
            )
        ]
        indexes = [
            models.Index(fields=["user", "strategy", "status"]),
            models.Index(fields=["expires_at"]),
        ]

    def effective_status(self, at=None) -> str:
        from django.utils import timezone

        now = at or timezone.now()
        if self.status == self.Status.ACTIVE:
            if self.expires_at is None or now >= self.expires_at:
                return self.Status.EXPIRED
        return self.status

    def is_usable(self, at=None) -> bool:
        return self.effective_status(at) == self.Status.ACTIVE

    def __str__(self) -> str:  # pragma: no cover
        return f"LiveAuthorization<{self.user_id}:{self.strategy_id}:{self.status}>"


class ExternalService(models.Model):
    """A registered external process (for example the ST trading service)."""

    class ReportedState(models.TextChoices):
        UNKNOWN = "UNKNOWN", "Unknown"
        RUNNING = "RUNNING", "Running"
        STOPPED = "STOPPED", "Stopped"
        DEGRADED = "DEGRADED", "Degraded"
        DISCONNECTED = "DISCONNECTED", "Disconnected"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="external_services",
    )
    name = models.CharField(max_length=150)
    strategy = models.ForeignKey(
        "catalog.Strategy", on_delete=models.PROTECT, related_name="external_services"
    )
    trading_account = models.ForeignKey(
        TradingAccount,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="external_services",
    )
    execution_mode = models.CharField(
        max_length=10, choices=StrategyExecutionMode.Mode.choices, default="LIVE"
    )
    host_ref = models.CharField(
        max_length=100, blank=True, default="",
        help_text="Safe host label. Never a filesystem path or credential.",
    )
    heartbeat_interval_seconds = models.PositiveIntegerField(default=30)
    adapter_version = models.CharField(max_length=32, blank=True, default="")
    is_enabled = models.BooleanField(default=True)
    reported_state = models.CharField(
        max_length=16, choices=ReportedState.choices, default=ReportedState.UNKNOWN
    )
    endpoint = models.ForeignKey(
        IntegrationEndpoint,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="services",
    )
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["owner", "name"], name="uniq_owner_external_service_name"
            )
        ]
        indexes = [models.Index(fields=["owner", "is_enabled"])]

    def __str__(self) -> str:  # pragma: no cover
        return f"ExternalService<{self.owner_id}:{self.name}>"


class ServiceHeartbeat(models.Model):
    """Control-plane heartbeat from an external service.

    Distinct from `IntegrationHeartbeat`, which records snapshot ingest. A missing
    heartbeat means UNKNOWN, never STOPPED.
    """

    class Health(models.TextChoices):
        OK = "OK", "OK"
        DEGRADED = "DEGRADED", "Degraded"
        STALE = "STALE", "Stale"
        STOPPED = "STOPPED", "Stopped"
        UNKNOWN = "UNKNOWN", "Unknown"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    service = models.ForeignKey(
        ExternalService, on_delete=models.CASCADE, related_name="heartbeats"
    )
    sequence = models.BigIntegerField()
    captured_at = models.DateTimeField()
    received_at = models.DateTimeField(auto_now_add=True)
    health = models.CharField(max_length=10, choices=Health.choices, default=Health.OK)
    adapter_version = models.CharField(max_length=32, blank=True, default="")
    diagnostics = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-sequence"]
        constraints = [
            models.UniqueConstraint(
                fields=["service", "sequence"], name="uniq_service_heartbeat_sequence"
            )
        ]
        indexes = [models.Index(fields=["service", "-captured_at"])]

    def __str__(self) -> str:  # pragma: no cover
        return f"ServiceHeartbeat<{self.service_id}:{self.sequence}>"


class ServiceLifecycleEvent(models.Model):
    """Append-only lifecycle/audit trail for an external service."""

    class EventType(models.TextChoices):
        REGISTERED = "REGISTERED", "Registered"
        HEARTBEAT = "HEARTBEAT", "Heartbeat received"
        STARTED = "STARTED", "Started"
        STOPPED = "STOPPED", "Stopped"
        DEGRADED = "DEGRADED", "Degraded"
        DISCONNECTED = "DISCONNECTED", "Disconnected"
        HEARTBEAT_STALE = "HEARTBEAT_STALE", "Heartbeat stale"
        RECOVERED = "RECOVERED", "Recovered"
        HEALTH_CHECK = "HEALTH_CHECK", "Health check"
        COMMAND_REQUESTED = "COMMAND_REQUESTED", "Command requested"
        COMMAND_APPROVED = "COMMAND_APPROVED", "Command approved"
        COMMAND_REJECTED = "COMMAND_REJECTED", "Command rejected"
        COMMAND_CANCELLED = "COMMAND_CANCELLED", "Command cancelled"
        COMMAND_FAILED = "COMMAND_FAILED", "Command failed"

    class Result(models.TextChoices):
        SUCCESS = "SUCCESS", "Success"
        FAILED = "FAILED", "Failed"
        INFO = "INFO", "Info"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    service = models.ForeignKey(
        ExternalService, on_delete=models.CASCADE, related_name="lifecycle_events"
    )
    event_type = models.CharField(max_length=32, choices=EventType.choices)
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="service_lifecycle_events",
    )
    occurred_at = models.DateTimeField(default=timezone.now)
    result = models.CharField(
        max_length=10, choices=Result.choices, default=Result.INFO
    )
    correlation_id = models.CharField(max_length=64, blank=True, default="")
    error_summary = models.CharField(max_length=255, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-occurred_at"]
        indexes = [
            models.Index(fields=["service", "-occurred_at"]),
            models.Index(fields=["event_type", "-occurred_at"]),
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"ServiceLifecycleEvent<{self.event_type}>"


class ServiceCommand(models.Model):
    """A request to perform an allowlisted operation on an external service.

    Creating a row never performs the operation. Dispatch is disabled in this
    phase; approval only records intent.
    """

    class Action(models.TextChoices):
        START = "START", "Start"
        STOP = "STOP", "Stop"
        RESTART = "RESTART", "Restart"
        HEALTH_CHECK = "HEALTH_CHECK", "Health check"

    class State(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        DISPATCHED = "DISPATCHED", "Dispatched"
        ACKNOWLEDGED = "ACKNOWLEDGED", "Acknowledged"
        RUNNING = "RUNNING", "Running"
        SUCCEEDED = "SUCCEEDED", "Succeeded"
        FAILED = "FAILED", "Failed"
        EXPIRED = "EXPIRED", "Expired"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    service = models.ForeignKey(
        ExternalService, on_delete=models.CASCADE, related_name="commands"
    )
    action = models.CharField(max_length=20, choices=Action.choices)
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="service_commands",
    )
    requested_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    state = models.CharField(max_length=16, choices=State.choices, default=State.PENDING)
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="approved_service_commands",
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    rejected_reason = models.CharField(max_length=255, blank=True, default="")
    reason = models.CharField(max_length=255, blank=True, default="")
    live_authorization = models.ForeignKey(
        LiveAuthorization,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="commands",
    )
    correlation_id = models.CharField(max_length=64, unique=True)
    idempotency_key = models.CharField(max_length=64, blank=True, default="")
    result = models.JSONField(default=dict, blank=True)
    error_summary = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-requested_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["service", "action", "idempotency_key"],
                condition=~models.Q(idempotency_key=""),
                name="uniq_service_command_idempotency",
            )
        ]
        indexes = [
            models.Index(fields=["service", "-requested_at"]),
            models.Index(fields=["state", "expires_at"]),
            models.Index(fields=["requested_by", "-requested_at"]),
        ]

    def is_expired(self, at=None) -> bool:
        from django.utils import timezone

        now = at or timezone.now()
        return now >= self.expires_at

    def __str__(self) -> str:  # pragma: no cover
        return f"ServiceCommand<{self.action}:{self.state}>"


# ---------------------------------------------------------------------------
# ST Daily Touch telemetry (read-only monitoring; Phase 2)
# ---------------------------------------------------------------------------


class STEvent(models.Model):
    """Immutable event reported by the external ST application."""

    class Provenance(models.TextChoices):
        STRATEGY_REPORTED = "strategy_reported", "Strategy reported"
        BROKER_SUBMITTED = "broker_submitted", "Broker submitted"
        BROKER_CONFIRMED = "broker_confirmed", "Broker confirmed"
        BROKER_UNVERIFIED = "broker_unverified", "Broker unverified"
        HISTORICAL_STRATEGY = "historical_strategy", "Historical strategy"
        SYSTEM = "system", "System"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event_id = models.CharField(max_length=64, unique=True)
    event_type = models.CharField(max_length=64, db_index=True)
    source = models.CharField(max_length=48, blank=True, default="")
    strategy_id = models.CharField(max_length=64, blank=True, default="st-daily-touch")
    symbol = models.CharField(max_length=100, blank=True, default="")
    side = models.CharField(max_length=8, blank=True, default="")
    status = models.CharField(max_length=32, blank=True, default="")
    timestamp_utc = models.DateTimeField(db_index=True)
    timestamp_ist = models.CharField(max_length=40, blank=True, default="")
    trading_date = models.DateField(null=True, blank=True, db_index=True)
    correlation_id = models.CharField(max_length=64, blank=True, default="")
    broker_order_id = models.CharField(max_length=64, blank=True, default="")
    position_id = models.CharField(max_length=100, blank=True, default="")
    payload = models.JSONField(default=dict, blank=True)
    provenance = models.CharField(
        max_length=24, choices=Provenance.choices, default=Provenance.STRATEGY_REPORTED
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp_utc"]
        indexes = [
            models.Index(fields=["event_type", "-timestamp_utc"]),
            models.Index(fields=["symbol", "-timestamp_utc"]),
            models.Index(fields=["position_id", "-timestamp_utc"]),
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"STEvent<{self.event_type}:{self.symbol}>"


class STExecution(models.Model):
    """Broker-confirmed execution extracted from a telemetry event."""

    class ExecutionType(models.TextChoices):
        ENTRY = "ENTRY", "Entry"
        EXIT = "EXIT", "Exit"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    execution_id = models.CharField(max_length=64, unique=True)
    event = models.ForeignKey(
        STEvent, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="executions",
    )
    broker_order_id = models.CharField(max_length=64, blank=True, default="", db_index=True)
    position_key = models.CharField(max_length=150, blank=True, default="", db_index=True)
    symbol = models.CharField(max_length=100)
    side = models.CharField(max_length=8)
    execution_type = models.CharField(max_length=8, choices=ExecutionType.choices)
    quantity = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    average_price = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    executed_at = models.DateTimeField(db_index=True)
    broker_status = models.CharField(max_length=24, blank=True, default="")
    fees = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    provenance = models.CharField(max_length=24, blank=True, default="broker_confirmed")
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["executed_at"]
        indexes = [
            models.Index(fields=["position_key", "executed_at"]),
            models.Index(fields=["symbol", "executed_at"]),
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"STExecution<{self.execution_type}:{self.symbol}>"


class STPositionSnapshot(models.Model):
    """Point-in-time strategy/broker position report; fields are never merged."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    snapshot_id = models.CharField(max_length=64, unique=True)
    event = models.ForeignKey(
        STEvent, on_delete=models.SET_NULL, null=True, blank=True,
        related_name="position_snapshots",
    )
    position_key = models.CharField(max_length=150, db_index=True)
    symbol = models.CharField(max_length=100)
    side = models.CharField(max_length=8, blank=True, default="")
    strategy_quantity = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    broker_quantity = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    strategy_entry_price = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    broker_entry_price = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    current_price = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    strategy_sl = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    broker_sl_status = models.CharField(max_length=32, blank=True, default="")
    target1 = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    target2 = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    remaining_quantity = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    executed_exit_quantity = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    unrealized_pnl = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    strategy_status = models.CharField(max_length=32, blank=True, default="")
    broker_status = models.CharField(max_length=32, blank=True, default="")
    protection_status = models.CharField(max_length=32, blank=True, default="UNKNOWN")
    snapshot_at = models.DateTimeField(db_index=True)
    provenance = models.CharField(max_length=24, blank=True, default="strategy_reported")
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-snapshot_at"]
        indexes = [models.Index(fields=["position_key", "-snapshot_at"])]

    def __str__(self) -> str:  # pragma: no cover
        return f"STPositionSnapshot<{self.symbol}:{self.snapshot_at}>"


class STIngestionState(models.Model):
    class Health(models.TextChoices):
        OK = "OK", "OK"
        DEGRADED = "DEGRADED", "Degraded"
        STALE = "STALE", "Stale"
        UNKNOWN = "UNKNOWN", "Unknown"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file_name = models.CharField(max_length=255, unique=True)
    offset = models.BigIntegerField(default=0)
    file_size = models.BigIntegerField(default=0)
    events_processed = models.BigIntegerField(default=0)
    events_rejected = models.BigIntegerField(default=0)
    events_quarantined = models.BigIntegerField(default=0)
    last_success_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=255, blank=True, default="")
    health = models.CharField(max_length=12, choices=Health.choices, default=Health.UNKNOWN)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["file_name"]

    def __str__(self) -> str:  # pragma: no cover
        return f"STIngestionState<{self.file_name}:{self.offset}>"


class STQuarantinedRecord(models.Model):
    """Original malformed line retained for diagnosis."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file_name = models.CharField(max_length=255, db_index=True)
    byte_offset = models.BigIntegerField()
    line_number = models.BigIntegerField()
    raw_line = models.TextField()
    error = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:  # pragma: no cover
        return f"STQuarantine<{self.file_name}:{self.line_number}>"

