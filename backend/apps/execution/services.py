"""Execution service: validation → entitlement → risk → idempotency → paper fill.

Live execution is always rejected. No broker is contacted; fills use explicit,
configurable paper models. Rejection states are persisted (not rolled back), while
order materialization is atomic and protected by a one-to-one unique constraint.
"""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.db import IntegrityError, transaction

from apps.audit.services import record as audit_record
from apps.marketdata.registry import get_default_provider
from apps.notifications.services import notify
from apps.risk.services import evaluate_order_intent
from apps.subscriptions import entitlements

from .models import OrderIntent, PaperOrder, PaperOrderEvent

LIVE_DISABLED = "EXECUTION_MODE_DISABLED"
ENTITLEMENT_REQUIRED = "ENTITLEMENT_REQUIRED"
INTENT_INVALID = "INTENT_INVALID"
INVALID_FILL_MODEL = "INVALID_FILL_MODEL"


class ExecutionError(ValueError):
    def __init__(self, message: str, code: str = "EXECUTION_ERROR"):
        self.code = code
        super().__init__(message)


_FILL_MODELS = {"immediate_full", "partial", "no_fill"}
_RISK_REDUCING_INTENTS = {"EXIT", "STOP_LOSS"}

_ORDER_TRANSITIONS: dict[str, set[str]] = {
    PaperOrder.Status.CREATED: {PaperOrder.Status.VALIDATED, PaperOrder.Status.REJECTED, PaperOrder.Status.FAILED},
    PaperOrder.Status.VALIDATED: {PaperOrder.Status.RISK_APPROVED, PaperOrder.Status.REJECTED, PaperOrder.Status.FAILED},
    PaperOrder.Status.RISK_APPROVED: {PaperOrder.Status.SUBMITTED, PaperOrder.Status.REJECTED, PaperOrder.Status.FAILED},
    PaperOrder.Status.SUBMITTED: {
        PaperOrder.Status.OPEN,
        PaperOrder.Status.PARTIALLY_FILLED,
        PaperOrder.Status.FILLED,
        PaperOrder.Status.REJECTED,
        PaperOrder.Status.FAILED,
    },
    PaperOrder.Status.OPEN: {
        PaperOrder.Status.PARTIALLY_FILLED,
        PaperOrder.Status.FILLED,
        PaperOrder.Status.CANCELLED,
        PaperOrder.Status.EXPIRED,
        PaperOrder.Status.FAILED,
    },
    PaperOrder.Status.PARTIALLY_FILLED: {
        PaperOrder.Status.PARTIALLY_FILLED,
        PaperOrder.Status.FILLED,
        PaperOrder.Status.CANCELLED,
        PaperOrder.Status.EXPIRED,
        PaperOrder.Status.FAILED,
    },
}


def _decimal(value) -> Decimal | None:
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return dec if dec.is_finite() else None


def _add_event(order: PaperOrder, status: str, message: str = "") -> None:
    PaperOrderEvent.objects.create(order=order, status=status, message=message[:255])


def _set_status(order: PaperOrder, status: str, message: str = "") -> PaperOrder:
    if order.status != status:
        allowed = _ORDER_TRANSITIONS.get(order.status, set())
        if status not in allowed:
            raise ExecutionError(
                f"Invalid paper-order transition {order.status} -> {status}."
            )
    order.status = status
    order.save(update_fields=["status", "updated_at"])
    _add_event(order, status, message)
    return order


def validate_intent(intent: OrderIntent) -> list[str]:
    errors: list[str] = []
    if str(intent.execution_mode).upper() != OrderIntent.ExecutionMode.PAPER:
        errors.append("Live execution is disabled.")
    quantity = _decimal(intent.quantity)
    if quantity is None or quantity <= 0:
        errors.append("Quantity must be a positive decimal.")
    if str(intent.side).upper() not in {s.value for s in OrderIntent.Side}:
        errors.append("Invalid side.")
    try:
        instrument = get_default_provider().get_instrument(intent.instrument_id)
    except Exception:
        instrument = None
        errors.append("Instrument not found.")
    if instrument is not None:
        if intent.instrument_type and intent.instrument_type.upper() != instrument.instrument_type.value:
            errors.append("instrument_type does not match the instrument.")
    if str(intent.order_type).upper() == OrderIntent.OrderType.LIMIT:
        price = _decimal(intent.price)
        if price is None or price <= 0:
            errors.append("LIMIT orders require a positive price.")
    if str(intent.order_type).upper() == OrderIntent.OrderType.SL:
        trigger = _decimal(intent.trigger_price)
        if trigger is None or trigger <= 0:
            errors.append("SL orders require a positive trigger price.")
    if intent.instance is not None and intent.instance.user_id != intent.user_id:
        errors.append("Instance ownership mismatch.")
    if not intent.strategy_slug:
        errors.append("strategy_slug is required.")
    return errors


def _reference_price(instrument_id: str) -> Decimal | None:
    try:
        return get_default_provider().get_quote(instrument_id).last_price
    except Exception:
        return None


@transaction.atomic
def create_intent(
    *,
    user,
    instance,
    strategy_slug: str,
    instrument_id: str,
    side: str,
    quantity,
    order_type: str,
    intent_type: str,
    price=None,
    trigger_price=None,
    execution_mode: str = "PAPER",
    idempotency_key: str,
) -> OrderIntent:
    if not idempotency_key:
        raise ExecutionError("idempotency_key is required.", code="IDEMPOTENCY_REQUIRED")
    if str(execution_mode).upper() != OrderIntent.ExecutionMode.PAPER:
        raise ExecutionError("Live execution is disabled.", code=LIVE_DISABLED)
    if instance is not None and instance.user_id != user.pk:
        raise ExecutionError("Instance ownership mismatch.", code="OWNERSHIP_MISMATCH")

    existing = OrderIntent.objects.filter(
        user=user, idempotency_key=idempotency_key
    ).first()
    if existing:
        return existing

    try:
        instrument = get_default_provider().get_instrument(instrument_id)
    except Exception as exc:
        raise ExecutionError(f"Instrument not found: {instrument_id}", code=INTENT_INVALID) from exc

    resolved_strategy = instance.strategy.slug if instance is not None else strategy_slug
    qty = _decimal(quantity)
    ref = _decimal(price) or _decimal(trigger_price) or _reference_price(instrument_id)

    try:
        intent = OrderIntent.objects.create(
            user=user,
            instance=instance,
            strategy_slug=resolved_strategy,
            instrument_id=instrument.instrument_id,
            instrument_type=instrument.instrument_type.value,
            side=str(side).upper(),
            quantity=qty if qty is not None else Decimal("0"),
            order_type=str(order_type).upper(),
            price=_decimal(price),
            trigger_price=_decimal(trigger_price),
            reference_price=ref,
            intent_type=str(intent_type).upper(),
            execution_mode=OrderIntent.ExecutionMode.PAPER,
            idempotency_key=idempotency_key,
        )
    except IntegrityError:
        return OrderIntent.objects.get(user=user, idempotency_key=idempotency_key)

    errors = validate_intent(intent)
    intent.validation_errors = errors
    intent.status = OrderIntent.Status.VALIDATED if not errors else OrderIntent.Status.REJECTED
    intent.save(update_fields=["validation_errors", "status", "updated_at"])

    audit_record(
        event="intent.created",
        actor=user,
        user=user,
        resource_type="OrderIntent",
        resource_id=str(intent.pk),
        outcome="REJECTED" if errors else "SUCCESS",
        reason="; ".join(errors),
        metadata={"instrument_id": intent.instrument_id, "execution_mode": "PAPER"},
    )
    return intent


def _resolve_fill_price(intent: OrderIntent, explicit) -> Decimal:
    price = _decimal(explicit)
    if price is not None and price > 0:
        return price
    for candidate in (intent.price, intent.reference_price):
        dec = _decimal(candidate)
        if dec is not None and dec > 0:
            return dec
    quote = get_default_provider().get_quote(intent.instrument_id)
    return quote.last_price


@transaction.atomic
def _materialize_order(
    locked: OrderIntent,
    *,
    fill_model: str,
    fill_price=None,
    fill_quantity=None,
) -> PaperOrder:
    existing = PaperOrder.objects.filter(intent=locked).first()
    if existing:
        return existing

    order = PaperOrder.objects.create(
        intent=locked,
        user=locked.user,
        instance=locked.instance,
        instrument_id=locked.instrument_id,
        side=locked.side,
        quantity=locked.quantity,
        filled_quantity=Decimal("0"),
        price=locked.price,
        order_type=locked.order_type,
        status=PaperOrder.Status.SUBMITTED,
        fill_model=fill_model,
        mode="PAPER",
    )
    _add_event(order, PaperOrder.Status.SUBMITTED, "Paper order submitted")

    if fill_model == "no_fill":
        _set_status(order, PaperOrder.Status.OPEN, "Left open (no_fill model)")
    elif fill_model == "partial":
        qty = _decimal(fill_quantity)
        if qty is None or qty <= 0 or qty >= locked.quantity:
            raise ExecutionError(
                "Partial fill requires 0 < fill_quantity < quantity.",
                code=INVALID_FILL_MODEL,
            )
        order.filled_quantity = qty
        order.price = _resolve_fill_price(locked, fill_price)
        order.save(update_fields=["filled_quantity", "price", "updated_at"])
        _set_status(order, PaperOrder.Status.PARTIALLY_FILLED, "Partial paper fill")
    else:  # immediate_full
        order.filled_quantity = locked.quantity
        order.price = _resolve_fill_price(locked, fill_price)
        order.save(update_fields=["filled_quantity", "price", "updated_at"])
        _set_status(order, PaperOrder.Status.FILLED, "Paper fill (immediate_full model)")

    locked.status = OrderIntent.Status.EXECUTED
    locked.save(update_fields=["status", "updated_at"])
    return order


def _execute_paper_intent(
    intent: OrderIntent,
    *,
    fill_model: str = "immediate_full",
    fill_price=None,
    fill_quantity=None,
) -> PaperOrder:
    locked = OrderIntent.objects.get(pk=intent.pk)

    if str(locked.execution_mode).upper() != OrderIntent.ExecutionMode.PAPER:
        raise ExecutionError("Live execution is disabled.", code=LIVE_DISABLED)
    if fill_model not in _FILL_MODELS:
        raise ExecutionError(f"Unknown fill model: {fill_model}", code=INVALID_FILL_MODEL)

    existing = PaperOrder.objects.filter(intent=locked).first()
    if existing:
        return existing

    if (
        str(locked.intent_type).upper() not in _RISK_REDUCING_INTENTS
        and not entitlements.is_entitled(locked.user, locked.strategy_slug)
    ):
        locked.status = OrderIntent.Status.REJECTED
        locked.save(update_fields=["status", "updated_at"])
        audit_record(
            event="intent.rejected",
            actor=locked.user,
            user=locked.user,
            resource_type="OrderIntent",
            resource_id=str(locked.pk),
            outcome="REJECTED",
            reason="Entitlement required",
        )
        raise ExecutionError(
            "User is not entitled to this strategy.", code=ENTITLEMENT_REQUIRED
        )

    errors = validate_intent(locked)
    if errors:
        locked.status = OrderIntent.Status.REJECTED
        locked.validation_errors = errors
        locked.save(update_fields=["status", "validation_errors", "updated_at"])
        audit_record(
            event="intent.rejected",
            actor=locked.user,
            user=locked.user,
            resource_type="OrderIntent",
            resource_id=str(locked.pk),
            outcome="REJECTED",
            reason="; ".join(errors),
        )
        raise ExecutionError("; ".join(errors), code=INTENT_INVALID)

    locked.status = OrderIntent.Status.VALIDATED
    locked.validation_errors = []
    locked.save(update_fields=["status", "validation_errors", "updated_at"])

    risk_result = evaluate_order_intent(locked, user=locked.user, instance=locked.instance)
    locked.risk_result = {
        "approved": risk_result.approved,
        "code": risk_result.code,
        "reasons": risk_result.reasons,
        "snapshot": risk_result.snapshot,
    }
    if not risk_result.approved:
        locked.status = OrderIntent.Status.RISK_REJECTED
        locked.save(update_fields=["status", "risk_result", "updated_at"])
        audit_record(
            event="risk.rejected",
            actor=locked.user,
            user=locked.user,
            resource_type="OrderIntent",
            resource_id=str(locked.pk),
            outcome="REJECTED",
            reason=risk_result.code,
            metadata={"reasons": risk_result.reasons},
        )
        notify(
            event_type="risk.rejected",
            title=f"Risk rejected intent {locked.instrument_id}",
            body="; ".join(risk_result.reasons),
            severity="WARN",
            user=locked.user,
            metadata={"intent_id": str(locked.pk), "code": risk_result.code},
        )
        raise ExecutionError(f"Risk rejected: {risk_result.code}", code=risk_result.code)

    locked.status = OrderIntent.Status.RISK_APPROVED
    locked.save(update_fields=["status", "risk_result", "updated_at"])

    try:
        order = _materialize_order(
            locked,
            fill_model=fill_model,
            fill_price=fill_price,
            fill_quantity=fill_quantity,
        )
    except IntegrityError:
        # Concurrent execution: the unique one-to-one constraint won elsewhere.
        return PaperOrder.objects.get(intent=locked)

    audit_record(
        event="order.paper_executed",
        actor=locked.user,
        user=locked.user,
        resource_type="PaperOrder",
        resource_id=str(order.pk),
        metadata={
            "intent_id": str(locked.pk),
            "status": order.status,
            "fill_model": fill_model,
        },
    )
    notify(
        event_type="order.paper",
        title=f"Paper order {order.status}: {order.instrument_id}",
        severity="SUCCESS" if order.status == PaperOrder.Status.FILLED else "INFO",
        user=locked.user,
        metadata={"order_id": str(order.pk), "status": order.status},
    )
    return order


def execute_intent(
    intent: OrderIntent,
    *,
    fill_model: str = "immediate_full",
    fill_price=None,
    fill_quantity=None,
) -> PaperOrder:
    """Route an execution instruction through the platform execution adapter."""
    from .router import ExecutionModeRouter

    locked = OrderIntent.objects.get(pk=intent.pk)
    adapter = ExecutionModeRouter().select(
        locked.execution_mode, paper_executor=_execute_paper_intent
    )
    return adapter.execute(
        locked,
        fill_model=fill_model,
        fill_price=fill_price,
        fill_quantity=fill_quantity,
    )
