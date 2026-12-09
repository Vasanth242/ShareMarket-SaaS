"""Order intents, paper orders and lifecycle events."""
from __future__ import annotations

import uuid

from django.conf import settings
from django.db import models


class OrderIntent(models.Model):
    class Side(models.TextChoices):
        BUY = "BUY", "Buy"
        SELL = "SELL", "Sell"

    class OrderType(models.TextChoices):
        MARKET = "MARKET", "Market"
        LIMIT = "LIMIT", "Limit"
        SL = "SL", "Stop-loss"

    class IntentType(models.TextChoices):
        ENTRY = "ENTRY", "Entry"
        EXIT = "EXIT", "Exit"
        PARTIAL_EXIT = "PARTIAL_EXIT", "Partial exit"
        STOP_LOSS = "STOP_LOSS", "Stop loss"
        MODIFY = "MODIFY", "Modify"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        VALIDATED = "VALIDATED", "Validated"
        RISK_APPROVED = "RISK_APPROVED", "Risk approved"
        RISK_REJECTED = "RISK_REJECTED", "Risk rejected"
        REJECTED = "REJECTED", "Rejected"
        EXECUTED = "EXECUTED", "Executed"

    class ExecutionMode(models.TextChoices):
        PAPER = "PAPER", "Paper"
        LIVE = "LIVE", "Live (unavailable)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="order_intents"
    )
    instance = models.ForeignKey(
        "instances.StrategyInstance",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="order_intents",
    )
    strategy_slug = models.CharField(max_length=100)
    instrument_id = models.CharField(max_length=100)
    instrument_type = models.CharField(max_length=16, blank=True, default="")
    side = models.CharField(max_length=8, choices=Side.choices)
    quantity = models.DecimalField(max_digits=18, decimal_places=4)
    order_type = models.CharField(max_length=10, choices=OrderType.choices)
    price = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    trigger_price = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    reference_price = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    intent_type = models.CharField(max_length=16, choices=IntentType.choices)
    execution_mode = models.CharField(
        max_length=10, choices=ExecutionMode.choices, default=ExecutionMode.PAPER
    )
    idempotency_key = models.CharField(max_length=128)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.DRAFT)
    validation_errors = models.JSONField(default=list, blank=True)
    risk_result = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "idempotency_key"], name="uniq_user_intent_idempotency"
            )
        ]
        indexes = [
            models.Index(fields=["user", "status"]),
            models.Index(fields=["instance"]),
        ]

    def __str__(self) -> str:  # pragma: no cover
        return f"OrderIntent<{self.pk}:{self.instrument_id}:{self.side}>"


class PaperOrder(models.Model):
    class Status(models.TextChoices):
        CREATED = "CREATED", "Created"
        VALIDATED = "VALIDATED", "Validated"
        RISK_APPROVED = "RISK_APPROVED", "Risk approved"
        REJECTED = "REJECTED", "Rejected"
        SUBMITTED = "SUBMITTED", "Submitted"
        OPEN = "OPEN", "Open"
        PARTIALLY_FILLED = "PARTIALLY_FILLED", "Partially filled"
        FILLED = "FILLED", "Filled"
        CANCELLED = "CANCELLED", "Cancelled"
        EXPIRED = "EXPIRED", "Expired"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    intent = models.OneToOneField(
        OrderIntent, on_delete=models.CASCADE, related_name="paper_order"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="paper_orders"
    )
    instance = models.ForeignKey(
        "instances.StrategyInstance",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="paper_orders",
    )
    instrument_id = models.CharField(max_length=100)
    side = models.CharField(max_length=8, choices=OrderIntent.Side.choices)
    quantity = models.DecimalField(max_digits=18, decimal_places=4)
    filled_quantity = models.DecimalField(max_digits=18, decimal_places=4, default=0)
    price = models.DecimalField(max_digits=18, decimal_places=4, null=True, blank=True)
    order_type = models.CharField(max_length=10, choices=OrderIntent.OrderType.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.CREATED)
    fill_model = models.CharField(max_length=24, default="immediate_full")
    mode = models.CharField(
        max_length=10, choices=OrderIntent.ExecutionMode.choices, default="PAPER"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["user", "status"])]

    def __str__(self) -> str:  # pragma: no cover
        return f"PaperOrder<{self.pk}:{self.status}>"


class PaperOrderEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    order = models.ForeignKey(
        PaperOrder, on_delete=models.CASCADE, related_name="events"
    )
    status = models.CharField(max_length=20)
    message = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
