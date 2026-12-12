"""Separate persistence for the original Index-avg PAPER runner.

These tables must never receive broker-confirmed or ST-live rows.
"""
from __future__ import annotations

import uuid

from django.db import models


class IndexPaperEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        "auth.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="index_paper_events",
        db_index=True,
    )
    event_id = models.CharField(max_length=64, unique=True)
    event_type = models.CharField(max_length=64, db_index=True)
    symbol = models.CharField(max_length=100, blank=True, default="")
    side = models.CharField(max_length=8, blank=True, default="")
    status = models.CharField(max_length=32, blank=True, default="")
    timestamp_utc = models.DateTimeField(db_index=True)
    trading_date = models.DateField(null=True, blank=True, db_index=True)
    order_id = models.CharField(max_length=100, blank=True, default="")
    position_id = models.CharField(max_length=100, blank=True, default="")
    provenance = models.CharField(max_length=32, default="paper_simulated")
    payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp_utc"]
        indexes = [
            models.Index(fields=["event_type", "-timestamp_utc"]),
            models.Index(fields=["symbol", "-timestamp_utc"]),
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"IndexPaperEvent<{self.event_type}:{self.symbol}>"


class IndexPaperOrder(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        "auth.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="index_paper_orders",
        db_index=True,
    )
    order_id = models.CharField(max_length=100, unique=True)
    event = models.ForeignKey(
        IndexPaperEvent, null=True, blank=True, on_delete=models.SET_NULL
    )
    symbol = models.CharField(max_length=100)
    side = models.CharField(max_length=8)
    order_type = models.CharField(max_length=24, blank=True, default="")
    status = models.CharField(max_length=32, blank=True, default="")
    quantity = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    filled_quantity = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    remaining_quantity = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    price = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    trigger_price = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    reason = models.CharField(max_length=255, blank=True, default="")
    executed_at = models.DateTimeField(null=True, blank=True, db_index=True)
    provenance = models.CharField(max_length=32, default="paper_simulated")
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["symbol", "-executed_at"])]

    def __str__(self) -> str:  # pragma: no cover
        return f"IndexPaperOrder<{self.order_id}:{self.status}>"


class IndexPaperPosition(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        "auth.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="index_paper_positions",
        db_index=True,
    )
    position_id = models.CharField(max_length=120, unique=True)
    symbol = models.CharField(max_length=100)
    side = models.CharField(max_length=8)
    status = models.CharField(max_length=32, db_index=True)
    quantity = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    remaining_quantity = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    entry_price = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    current_price = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    stop_price = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    target1 = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    target2 = models.DecimalField(max_digits=20, decimal_places=4, null=True, blank=True)
    realized_pnl = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    unrealized_pnl = models.DecimalField(
        max_digits=20, decimal_places=4, null=True, blank=True
    )
    protection_status = models.CharField(max_length=32, blank=True, default="UNKNOWN")
    opened_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    provenance = models.CharField(max_length=32, default="paper_simulated")
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["status", "-updated_at"])]

    def __str__(self) -> str:  # pragma: no cover
        return f"IndexPaperPosition<{self.symbol}:{self.status}>"


class IndexPaperTrade(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        "auth.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="index_paper_trades",
        db_index=True,
    )
    trade_id = models.CharField(max_length=120, unique=True)
    position = models.ForeignKey(
        IndexPaperPosition, null=True, blank=True, on_delete=models.SET_NULL
    )
    symbol = models.CharField(max_length=100)
    side = models.CharField(max_length=8)
    quantity = models.DecimalField(max_digits=20, decimal_places=4)
    entry_price = models.DecimalField(max_digits=20, decimal_places=4)
    exit_price = models.DecimalField(max_digits=20, decimal_places=4)
    realized_pnl = models.DecimalField(max_digits=20, decimal_places=4)
    exit_reason = models.CharField(max_length=255, blank=True, default="")
    opened_at = models.DateTimeField(null=True, blank=True)
    closed_at = models.DateTimeField(db_index=True)
    provenance = models.CharField(max_length=32, default="paper_simulated")
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-closed_at"]

    def __str__(self) -> str:  # pragma: no cover
        return f"IndexPaperTrade<{self.trade_id}:{self.realized_pnl}>"


class IndexPaperIngestionState(models.Model):
    owner = models.ForeignKey(
        "auth.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="index_paper_ingestion_states",
        db_index=True,
    )
    file_name = models.CharField(max_length=255, unique=True)
    offset = models.BigIntegerField(default=0)
    file_size = models.BigIntegerField(default=0)
    events_processed = models.BigIntegerField(default=0)
    events_quarantined = models.BigIntegerField(default=0)
    last_success_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=255, blank=True, default="")
    health = models.CharField(max_length=16, default="UNKNOWN")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["file_name"]


class IndexPaperQuarantine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file_name = models.CharField(max_length=255, db_index=True)
    byte_offset = models.BigIntegerField()
    raw_line = models.TextField()
    error = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]


class IndexPaperRuntimeState(models.Model):
    class Status(models.TextChoices):
        STOPPED = "STOPPED", "Stopped"
        STARTING = "STARTING", "Starting"
        RUNNING = "RUNNING", "Running"
        STOPPING = "STOPPING", "Stopping"
        FAILED = "FAILED", "Failed"
        RECOVERY_REQUIRED = "RECOVERY_REQUIRED", "Recovery required"

    owner = models.ForeignKey(
        "auth.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="index_paper_runtime_states",
    )
    name = models.CharField(max_length=64, unique=True, default="index-avg-paper")
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.STOPPED)
    pid = models.IntegerField(null=True, blank=True)
    last_started_at = models.DateTimeField(null=True, blank=True)
    last_stopped_at = models.DateTimeField(null=True, blank=True)
    last_heartbeat_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=255, blank=True, default="")
    recovery_state = models.CharField(max_length=64, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self) -> str:  # pragma: no cover
        return f"IndexPaperRuntime<{self.status}>"


class IndexPaperManualCloseRequest(models.Model):
    class Status(models.TextChoices):
        PENDING_RUNTIME = "PENDING_RUNTIME", "Pending runtime"
        COMPLETED = "COMPLETED", "Completed"
        REJECTED = "REJECTED", "Rejected"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        "auth.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="index_paper_manual_close_requests",
        db_index=True,
    )
    position_id = models.CharField(max_length=120, db_index=True)
    price = models.DecimalField(max_digits=20, decimal_places=4)
    reason = models.CharField(max_length=255)
    operator = models.ForeignKey(
        "auth.User", on_delete=models.SET_NULL, null=True, blank=True
    )
    idempotency_key = models.CharField(max_length=100)
    status = models.CharField(
        max_length=24, choices=Status.choices, default=Status.PENDING_RUNTIME
    )
    result = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        unique_together = [("position_id", "idempotency_key")]
        ordering = ["-created_at"]
