"""Authoritative platform risk gate for order intents (paper-only in Phase 8)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.utils import timezone

from .models import RiskConfiguration, RiskDecision

APPROVED = "APPROVED"
EXECUTION_MODE_DISABLED = "EXECUTION_MODE_DISABLED"
INVALID_QUANTITY = "INVALID_QUANTITY"
INVALID_PRICE = "INVALID_PRICE"
ORDER_VALUE_EXCEEDED = "ORDER_VALUE_EXCEEDED"
QUANTITY_EXCEEDED = "QUANTITY_EXCEEDED"
OPEN_POSITIONS_EXCEEDED = "OPEN_POSITIONS_EXCEEDED"
RATE_LIMIT_EXCEEDED = "RATE_LIMIT_EXCEEDED"
INSTRUMENT_NOT_ALLOWED = "INSTRUMENT_NOT_ALLOWED"
RISK_DISABLED = "RISK_DISABLED"
GROSS_EXPOSURE_EXCEEDED = "GROSS_EXPOSURE_EXCEEDED"
PORTFOLIO_UNAVAILABLE = "PORTFOLIO_UNAVAILABLE"
DAILY_LOSS_EXCEEDED = "DAILY_LOSS_EXCEEDED"
DAILY_LOSS_UNAVAILABLE = "DAILY_LOSS_UNAVAILABLE"


@dataclass(frozen=True)
class RiskResult:
    approved: bool
    code: str
    reasons: list[str] = field(default_factory=list)
    snapshot: dict = field(default_factory=dict)


def _to_decimal(value) -> Decimal | None:
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return dec if dec.is_finite() else None


def get_effective_config(user) -> RiskConfiguration:
    if user is not None and getattr(user, "is_authenticated", False):
        cfg = RiskConfiguration.objects.filter(user=user).first()
        if cfg:
            return cfg
    cfg = RiskConfiguration.objects.filter(user__isnull=True).first()
    if cfg:
        return cfg
    return RiskConfiguration()


def _portfolio_metrics(user) -> dict:
    from apps.portfolio import services as portfolio_services

    return portfolio_services.exposure_snapshot(user)


def _count_recent_intents(user) -> int:
    from apps.execution.models import OrderIntent  # lazy

    since = timezone.now() - timedelta(minutes=1)
    return OrderIntent.objects.filter(user=user, created_at__gte=since).count()


def _record(user, intent, instance, result: RiskResult) -> RiskResult:
    RiskDecision.objects.create(
        user=user,
        intent_id=getattr(intent, "pk", None),
        instance_id=getattr(instance, "pk", None),
        approved=result.approved,
        code=result.code,
        reasons=result.reasons,
        snapshot=result.snapshot,
    )
    return result


def evaluate_order_intent(
    intent,
    *,
    user=None,
    instance=None,
    open_positions: int | None = None,
    orders_last_minute: int | None = None,
    gross_exposure=None,
) -> RiskResult:
    user = user or getattr(intent, "user", None)
    config = get_effective_config(user)
    reasons: list[str] = []

    execution_mode = str(getattr(intent, "execution_mode", "PAPER")).upper()
    intent_type = str(getattr(intent, "intent_type", "")).upper()
    exit_exempt = intent_type in {"EXIT", "STOP_LOSS"}
    quantity = _to_decimal(getattr(intent, "quantity", None))
    price = _to_decimal(getattr(intent, "price", None))
    trigger = _to_decimal(getattr(intent, "trigger_price", None))
    reference = _to_decimal(getattr(intent, "reference_price", None))
    effective_price = price or trigger or reference
    instrument_type = str(getattr(intent, "instrument_type", "")).upper()

    snapshot = {
        "execution_mode": execution_mode,
        "quantity": str(quantity) if quantity is not None else None,
        "price": str(effective_price) if effective_price is not None else None,
        "instrument_type": instrument_type,
        "intent_type": intent_type,
        "exit_exempt": exit_exempt,
        "config": {
            "max_order_value": str(config.max_order_value),
            "max_quantity": str(config.max_quantity),
            "max_open_positions": config.max_open_positions,
            "max_daily_loss": str(config.max_daily_loss),
            "max_gross_exposure": str(config.max_gross_exposure),
            "max_orders_per_minute": config.max_orders_per_minute,
            "allowed_instrument_types": list(config.allowed_instrument_types or []),
            "is_enabled": config.is_enabled,
        },
    }

    if execution_mode != "PAPER":
        return _record(
            user, intent, instance,
            RiskResult(False, EXECUTION_MODE_DISABLED, ["Live execution is disabled."], snapshot),
        )
    if quantity is None or quantity <= 0:
        return _record(user, intent, instance, RiskResult(False, INVALID_QUANTITY, ["Quantity must be positive."], snapshot))
    if effective_price is None or effective_price <= 0:
        return _record(user, intent, instance, RiskResult(False, INVALID_PRICE, ["Price could not be determined."], snapshot))
    order_value = quantity * effective_price
    snapshot["order_value"] = str(order_value)

    # Closing/reducing an existing position must never be blocked by entry limits,
    # a disabled risk config, position/rate caps or instrument allow-lists.
    if exit_exempt:
        return _record(
            user, intent, instance,
            RiskResult(True, APPROVED, [], snapshot),
        )

    if not config.is_enabled:
        return _record(user, intent, instance, RiskResult(False, RISK_DISABLED, ["Risk is disabled."], snapshot))
    if quantity > config.max_quantity:
        reasons.append(f"Quantity {quantity} exceeds limit {config.max_quantity}.")
    if order_value > config.max_order_value:
        reasons.append(f"Order value {order_value} exceeds limit {config.max_order_value}.")
    allowed = {str(x).upper() for x in (config.allowed_instrument_types or [])}
    if allowed and instrument_type and instrument_type not in allowed:
        reasons.append(f"Instrument type {instrument_type} is not allowed.")

    metrics = None
    if open_positions is None or gross_exposure is None:
        try:
            metrics = _portfolio_metrics(user)
        except Exception:
            metrics = None
        if metrics is None:
            reasons.append("Portfolio exposure could not be determined.")
            return _record(
                user, intent, instance,
                RiskResult(False, PORTFOLIO_UNAVAILABLE, reasons, snapshot),
            )
    if open_positions is None:
        open_positions = int(metrics["open_positions"])
    if gross_exposure is None:
        gross_exposure = metrics["gross_exposure"]
    snapshot["open_positions"] = open_positions
    snapshot["gross_exposure"] = str(gross_exposure)

    if open_positions >= config.max_open_positions:
        reasons.append(f"Open positions {open_positions} reaches limit {config.max_open_positions}.")
    gross_value = _to_decimal(gross_exposure) or Decimal("0")
    if gross_value + order_value > config.max_gross_exposure:
        reasons.append(
            f"Gross exposure {gross_value + order_value} exceeds limit "
            f"{config.max_gross_exposure}."
        )

    from .daily_loss import daily_loss_status

    try:
        daily = daily_loss_status(user, config=config)
    except Exception:
        daily = {
            "status": "UNAVAILABLE",
            "available": False,
            "breached": False,
            "reason": "Daily loss status could not be computed.",
        }
    snapshot["daily_loss"] = daily
    if not daily.get("available"):
        reasons.append("Daily loss status unavailable.")
        return _record(
            user, intent, instance,
            RiskResult(False, DAILY_LOSS_UNAVAILABLE, reasons, snapshot),
        )
    if daily.get("breached"):
        reasons.append(
            f"Daily P&L {daily.get('daily_pnl')} reached limit {daily.get('limit')}."
        )

    if orders_last_minute is None:
        try:
            orders_last_minute = _count_recent_intents(user)
        except Exception:
            orders_last_minute = 0
    if orders_last_minute >= config.max_orders_per_minute:
        reasons.append(f"Order rate {orders_last_minute}/min reaches limit {config.max_orders_per_minute}.")

    if reasons:
        code = ORDER_VALUE_EXCEEDED if any("Order value" in r for r in reasons) else (
            QUANTITY_EXCEEDED if any("Quantity" in r for r in reasons) else (
                INSTRUMENT_NOT_ALLOWED if any("Instrument type" in r for r in reasons) else (
                    GROSS_EXPOSURE_EXCEEDED if any("Gross exposure" in r for r in reasons) else (
                        DAILY_LOSS_EXCEEDED if any("Daily P&L" in r for r in reasons) else (
                            OPEN_POSITIONS_EXCEEDED if any("Open positions" in r for r in reasons) else RATE_LIMIT_EXCEEDED
                        )
                    )
                )
            )
        )
        return _record(user, intent, instance, RiskResult(False, code, reasons, snapshot))

    return _record(user, intent, instance, RiskResult(True, APPROVED, [], snapshot))
