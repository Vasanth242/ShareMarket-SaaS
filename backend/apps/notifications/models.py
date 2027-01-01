"""In-app notification records."""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models


class NotificationEvent(models.Model):
    class Severity(models.TextChoices):
        INFO = "INFO", "Info"
        SUCCESS = "SUCCESS", "Success"
        WARN = "WARN", "Warning"
        ERROR = "ERROR", "Error"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notification_events",
    )
    event_type = models.CharField(max_length=100)
    strategy_slug = models.CharField(max_length=64, blank=True, default="", db_index=True)
    strategy_name = models.CharField(max_length=100, blank=True, default="")
    trading_mode = models.CharField(max_length=8, blank=True, default="", db_index=True)
    severity = models.CharField(
        max_length=16, choices=Severity.choices, default=Severity.INFO
    )
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "is_read", "created_at"]),
            models.Index(fields=["event_type", "created_at"]),
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"Notification<{self.event_type}>"


class NotificationDelivery(models.Model):
    """Per-channel delivery attempt record (deduplicated by key)."""

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SENDING = "SENDING", "Sending"
        SENT = "SENT", "Sent"
        SKIPPED = "SKIPPED", "Skipped"
        FAILED = "FAILED", "Failed"
        DELIVERY_UNCERTAIN = "DELIVERY_UNCERTAIN", "Delivery uncertain"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(
        NotificationEvent, on_delete=models.CASCADE, related_name="deliveries"
    )
    channel = models.CharField(max_length=32)
    dedupe_key = models.CharField(max_length=128, unique=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    attempts = models.PositiveIntegerField(default=0)
    provider_message_id = models.CharField(max_length=128, blank=True, default="")
    last_error = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["event", "channel"]),
            models.Index(fields=["status", "-created_at"]),
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"Delivery<{self.channel}:{self.status}>"


class NotificationOutbox(models.Model):
    """Asynchronous, leased external-delivery queue.

    This is deliberately separate from NotificationDelivery. The outbox owns
    the send attempt; the legacy delivery ledger remains for existing callers.
    """

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SENDING = "SENDING", "Sending"
        SENT = "SENT", "Sent"
        FAILED = "FAILED", "Failed"
        DELIVERY_UNCERTAIN = "DELIVERY_UNCERTAIN", "Delivery uncertain"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    event = models.ForeignKey(
        NotificationEvent, on_delete=models.CASCADE, related_name="outbox_rows"
    )
    channel = models.CharField(max_length=32, default="telegram")
    dedupe_key = models.CharField(max_length=128, unique=True)
    payload = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.PENDING
    )
    current_attempt_id = models.UUIDField(null=True, blank=True)
    attempts = models.PositiveIntegerField(default=0)
    next_attempt_at = models.DateTimeField(db_index=True)
    retryable = models.BooleanField(default=True)
    lease_owner = models.CharField(max_length=100, blank=True, default="")
    lease_expires_at = models.DateTimeField(null=True, blank=True)
    request_started_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    provider_message_id = models.CharField(max_length=128, blank=True, default="")
    last_error_code = models.CharField(max_length=64, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["next_attempt_at", "created_at"]
        indexes = [
            models.Index(fields=["status", "next_attempt_at"]),
            models.Index(fields=["lease_expires_at"]),
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"Outbox<{self.channel}:{self.status}>"


class NotificationAttempt(models.Model):
    """Immutable attempt history used for fencing and audit."""

    class Status(models.TextChoices):
        SENDING = "SENDING", "Sending"
        SENT = "SENT", "Sent"
        FAILED = "FAILED", "Failed"
        DELIVERY_UNCERTAIN = "DELIVERY_UNCERTAIN", "Delivery uncertain"
        LATE_RESPONSE_IGNORED = "LATE_RESPONSE_IGNORED", "Late response ignored"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    outbox = models.ForeignKey(
        NotificationOutbox, on_delete=models.CASCADE, related_name="attempts_log"
    )
    worker = models.CharField(max_length=100)
    status = models.CharField(
        max_length=24, choices=Status.choices, default=Status.SENDING
    )
    http_status = models.PositiveIntegerField(null=True, blank=True)
    outcome = models.CharField(max_length=64, blank=True, default="")
    error_code = models.CharField(max_length=64, blank=True, default="")
    started_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]
        indexes = [
            models.Index(fields=["outbox", "started_at"]),
            models.Index(fields=["status", "started_at"]),
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"NotificationAttempt<{self.id}:{self.status}>"
