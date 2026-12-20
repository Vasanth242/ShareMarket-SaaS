"""Persistence for the vendored Index-ST PAPER telemetry bridge."""
from __future__ import annotations

import uuid

from django.db import models


class IndexSTEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner = models.ForeignKey(
        "auth.User",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="index_st_events",
        db_index=True,
    )
    event_id = models.CharField(max_length=64, unique=True)
    event_type = models.CharField(max_length=64, db_index=True)
    index_name = models.CharField(max_length=64, blank=True, default="")
    trade_id = models.CharField(max_length=120, blank=True, default="")
    timestamp_utc = models.DateTimeField(db_index=True)
    trading_date = models.DateField(null=True, blank=True, db_index=True)
    message = models.TextField(blank=True, default="")
    payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-timestamp_utc"]
        indexes = [models.Index(fields=["event_type", "-timestamp_utc"])]

    def __str__(self) -> str:  # pragma: no cover
        return f"IndexSTEvent<{self.event_type}:{self.index_name}>"


class IndexSTIngestionState(models.Model):
    class Health(models.TextChoices):
        UNKNOWN = "UNKNOWN", "Unknown"
        OK = "OK", "OK"
        DEGRADED = "DEGRADED", "Degraded"

    file_name = models.CharField(max_length=255, unique=True)
    offset = models.BigIntegerField(default=0)
    file_size = models.BigIntegerField(default=0)
    events_processed = models.BigIntegerField(default=0)
    events_quarantined = models.BigIntegerField(default=0)
    last_success_at = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=255, blank=True, default="")
    health = models.CharField(
        max_length=16, choices=Health.choices, default=Health.UNKNOWN
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["file_name"]


class IndexSTQuarantine(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file_name = models.CharField(max_length=255, db_index=True)
    byte_offset = models.BigIntegerField()
    raw_line = models.TextField()
    error = models.CharField(max_length=255)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
