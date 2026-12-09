"""Risk configuration and decision records."""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models


def _defaults():
    return dict(
        max_order_value="200000",
        max_quantity="100000",
        max_open_positions=10,
        max_daily_loss="50000",
        max_gross_exposure="1000000",
        max_orders_per_minute=30,
        allowed_instrument_types=["EQUITY", "INDEX", "FUTURE", "OPTION"],
    )


def default_instrument_types() -> list[str]:
    return ["EQUITY", "INDEX", "FUTURE", "OPTION"]


class RiskConfiguration(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="risk_configurations",
    )
    is_enabled = models.BooleanField(default=True)
    max_order_value = models.DecimalField(max_digits=18, decimal_places=4, default=200000)
    max_quantity = models.DecimalField(max_digits=18, decimal_places=4, default=100000)
    max_open_positions = models.PositiveIntegerField(default=10)
    max_daily_loss = models.DecimalField(max_digits=18, decimal_places=4, default=50000)
    max_gross_exposure = models.DecimalField(
        max_digits=18, decimal_places=4, default=1000000
    )
    max_orders_per_minute = models.PositiveIntegerField(default=30)
    allowed_instrument_types = models.JSONField(
        default=default_instrument_types
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:  # pragma: no cover
        return f"RiskConfig<{self.user_id or 'global'}>"


class DailyRiskSnapshot(models.Model):
    """Persisted paper-only daily-loss baseline per user and IST trading day."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="daily_risk_snapshots",
    )
    trade_date = models.DateField()
    start_realized = models.DecimalField(max_digits=20, decimal_places=4, default=0)
    start_unrealized = models.DecimalField(max_digits=20, decimal_places=4, default=0)
    baseline_complete = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-trade_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "trade_date"], name="uniq_user_daily_risk_date"
            )
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"DailyRiskSnapshot<{self.user_id}:{self.trade_date}>"


class RiskDecision(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="risk_decisions"
    )
    intent_id = models.UUIDField(null=True, blank=True)
    instance_id = models.UUIDField(null=True, blank=True)
    approved = models.BooleanField(default=False)
    code = models.CharField(max_length=40)
    reasons = models.JSONField(default=list)
    snapshot = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "created_at"]),
            models.Index(fields=["intent_id"]),
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"RiskDecision<{self.code}>"
