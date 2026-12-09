"""Subscription, plan and entitlement models.

Financial values use Decimal. Dates are timezone-aware. Entitlement validity is
computed from effective dates + subscription state by the entitlement service,
so expiry never depends on a background job.
"""
from __future__ import annotations

import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.catalog.models import Strategy


class SubscriptionPlan(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    slug = models.SlugField(max_length=100, unique=True)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    duration_days = models.PositiveIntegerField(default=30)
    price = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    currency = models.CharField(max_length=3, default="INR")
    is_enabled = models.BooleanField(default=True)
    strategies = models.ManyToManyField(Strategy, related_name="plans", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:  # pragma: no cover
        return self.slug


class Subscription(models.Model):
    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"
        EXPIRED = "EXPIRED", "Expired"
        CANCELLED = "CANCELLED", "Cancelled"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="subscriptions",
    )
    plan = models.ForeignKey(
        SubscriptionPlan, on_delete=models.PROTECT, related_name="subscriptions"
    )
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.PENDING
    )
    start_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["status", "expires_at"]),
        ]

    def clean(self) -> None:
        if self.expires_at and self.start_at and self.expires_at <= self.start_at:
            raise ValidationError({"expires_at": "Expiry must be after the start date."})

    def effective_status(self, at=None) -> str:
        """Derive the true status from stored state + dates (authoritative)."""
        now = at or timezone.now()
        if self.status == self.Status.CANCELLED:
            return self.Status.CANCELLED
        if self.status == self.Status.SUSPENDED:
            return self.Status.SUSPENDED
        if now >= self.expires_at:
            return self.Status.EXPIRED
        if now < self.start_at:
            return self.Status.PENDING
        return self.Status.ACTIVE

    def is_currently_active(self, at=None) -> bool:
        return self.effective_status(at) == self.Status.ACTIVE

    def __str__(self) -> str:  # pragma: no cover
        return f"Subscription<{self.user_id}:{self.plan_id}:{self.status}>"


class StrategyEntitlement(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        SUSPENDED = "SUSPENDED", "Suspended"
        REVOKED = "REVOKED", "Revoked"
        EXPIRED = "EXPIRED", "Expired"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="entitlements",
    )
    strategy = models.ForeignKey(
        Strategy, on_delete=models.PROTECT, related_name="entitlements"
    )
    subscription = models.ForeignKey(
        Subscription, on_delete=models.CASCADE, related_name="entitlements"
    )
    status = models.CharField(
        max_length=16, choices=Status.choices, default=Status.ACTIVE
    )
    effective_from = models.DateTimeField()
    effective_until = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["subscription", "strategy"],
                name="uniq_entitlement_per_subscription_strategy",
            ),
            # At most one ACTIVE entitlement per user+strategy.
            models.UniqueConstraint(
                fields=["user", "strategy"],
                condition=Q(status="ACTIVE"),
                name="uniq_active_entitlement_per_user_strategy",
            ),
        ]
        indexes = [
            models.Index(fields=["user", "strategy", "status"]),
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"Entitlement<{self.user_id}:{self.strategy_id}>"
