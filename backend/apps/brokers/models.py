"""Broker connection model. Credentials are stored encrypted only."""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models


class BrokerConnection(models.Model):
    class Status(models.TextChoices):
        DISCONNECTED = "DISCONNECTED", "Disconnected"
        CONFIGURED = "CONFIGURED", "Configured"
        VALIDATION_PENDING = "VALIDATION_PENDING", "Validation pending"
        VALIDATED = "VALIDATED", "Validated"
        ERROR = "ERROR", "Error"
        DISABLED = "DISABLED", "Disabled"

    class CredentialStatus(models.TextChoices):
        UNVALIDATED = "UNVALIDATED", "Unvalidated"
        FORMAT_VALID = "FORMAT_VALID", "Format valid"
        FORMAT_INVALID = "FORMAT_INVALID", "Format invalid"
        SIMULATED_VALIDATED = "SIMULATED_VALIDATED", "Simulated validated"
        REAL_VALIDATED = "REAL_VALIDATED", "Real validated"
        ERROR = "ERROR", "Error"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="broker_connections",
    )
    broker_id = models.CharField(max_length=64)
    display_name = models.CharField(max_length=100)
    status = models.CharField(
        max_length=24, choices=Status.choices, default=Status.CONFIGURED
    )
    credential_status = models.CharField(
        max_length=24,
        choices=CredentialStatus.choices,
        default=CredentialStatus.UNVALIDATED,
    )
    # Encrypted JSON blob. Never expose; never log.
    credentials_enc = models.TextField()
    credential_hint = models.CharField(max_length=64, blank=True, default="")
    last_validated_at = models.DateTimeField(null=True, blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["broker_id"]),
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"BrokerConnection<{self.user_id}:{self.broker_id}:{self.status}>"
