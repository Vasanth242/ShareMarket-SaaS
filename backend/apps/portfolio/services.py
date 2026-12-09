"""Read-only paper portfolio ledger derived from filled paper orders.

No new fill/position tables: the ledger replays immutable `PaperOrder` rows using
average-cost matching. It is a reporting/exposure view, not accounting-grade.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal

from django.utils import timezone

from apps.execution.models import PaperOrder
from apps.marketdata.registry import get_default_provider, get_marketdata_registry


@dataclass
class _Position:
    instance_id: str | None
    instance_name: str
    strategy_slug: str
    instrument_id: str
    side: str
    quantity: Decimal = Decimal("0")
    cost: Decimal = Decimal("0")
    entry_value: Decimal = Decimal("0")
    exit_value: Decimal = Decimal("0")
    realized: Decimal = Decimal("0")
    entry_quantity: Decimal = Decimal("0")
    opened_at: datetime | None = None
    last_fill_at: datetime | None = None
    last_price: Decimal | None = None


def _filled_orders(user):
    return (
        PaperOrder.objects.filter(
            user=user,
            filled_quantity__gt=0,
            price__isnull=False,
        )
        .select_related("intent", "instance")
        .order_by("created_at", "id")
    )


def _replay(user, *, with_marks: bool = True):
    positions: dict[tuple[str | None, str], _Position] = {}
    closed: list[dict] = []
    realized_today = Decimal("0")
    today = timezone.localdate()

    for order in _filled_orders(user):
        price = order.price
        filled = order.filled_quantity
        if price is None or filled <= 0:
            continue
        key = (order.instance_id, order.instrument_id)
        intent = order.intent
        state = positions.get(key)
        if state is None:
            state = _Position(
                instance_id=str(order.instance_id) if order.instance_id else None,
                instance_name=order.instance.name if order.instance else "Direct",
                strategy_slug=intent.strategy_slug if intent else "",
                instrument_id=order.instrument_id,
                side="LONG",
            )
            positions[key] = state

        if order.side == "BUY":
            if state.quantity == 0:
                state.opened_at = order.created_at
                state.entry_value = Decimal("0")
                state.exit_value = Decimal("0")
                state.realized = Decimal("0")
                state.entry_quantity = Decimal("0")
            state.quantity += filled
            state.cost += filled * price
            state.entry_value += filled * price
            state.entry_quantity += filled
        else:
            if state.quantity <= 0:
                # Long-only strategies: an unmatched paper sell has no position to reduce.
                continue
            matched = min(state.quantity, filled)
            average = state.cost / state.quantity
            pnl = (price - average) * matched
            state.realized += pnl
            state.cost -= average * matched
            state.quantity -= matched
            state.exit_value += matched * price
            if timezone.localdate(order.created_at) == today:
                realized_today += pnl
            if state.quantity == 0:
                closed.append(
                    {
                        "strategy_slug": state.strategy_slug,
                        "instance_id": state.instance_id,
                        "instance_name": state.instance_name,
                        "instrument_id": state.instrument_id,
                        "quantity": str(state.entry_quantity),
                        "entry_value": str(state.entry_value),
                        "exit_value": str(state.exit_value),
                        "realized_pnl": str(state.realized),
                        "opened_at": state.opened_at.isoformat() if state.opened_at else "",
                        "closed_at": order.created_at.isoformat(),
                    }
                )
                del positions[key]
                state = None

        if state is not None:
            state.last_fill_at = order.created_at
            state.last_price = price

    open_positions = []
    for state in positions.values():
        if state.quantity <= 0:
            continue
        average = state.cost / state.quantity
        if with_marks:
            mark, priced = _mark_price(state.instance_id, state.instrument_id)
        else:
            mark, priced = None, False
        unrealized = (mark - average) * state.quantity if mark is not None else Decimal("0")
        open_positions.append(
            {
                "strategy_slug": state.strategy_slug,
                "instance_id": state.instance_id,
                "instance_name": state.instance_name,
                "instrument_id": state.instrument_id,
                "side": state.side,
                "quantity": str(state.quantity),
                "average_cost": str(average),
                "cost_basis": str(state.cost),
                "mark_price": str(mark) if mark is not None else None,
                "unrealized_pnl": str(unrealized),
                "priced": priced,
                "opened_at": state.opened_at.isoformat() if state.opened_at else "",
                "last_fill_at": state.last_fill_at.isoformat() if state.last_fill_at else "",
            }
        )

    realized_total = sum((Decimal(c["realized_pnl"]) for c in closed), Decimal("0"))
    realized_total += sum(
        (state.realized for state in positions.values()), Decimal("0")
    )
    gross = sum((state.cost for state in positions.values()), Decimal("0"))
    unrealized_total = sum(
        (Decimal(p["unrealized_pnl"]) for p in open_positions), Decimal("0")
    )
    return {
        "positions": open_positions,
        "closed_trades": closed,
        "summary": {
            "realized_total": str(realized_total),
            "realized_today": str(realized_today),
            "unrealized_pnl": str(unrealized_total),
            "gross_exposure": str(gross),
            "open_positions": len(open_positions),
            "closed_trades": len(closed),
            "priced": all(p["priced"] for p in open_positions),
            "daily_loss_enforced": True,
            "note": (
                "Derived paper ledger: average cost, zero fees/slippage, synthetic marks. "
                "Daily-loss enforcement is a central paper guardrail."
            ),
        },
    }


def _mark_price(instance_id: str | None, instrument_id: str) -> tuple[Decimal | None, bool]:
    try:
        provider = get_default_provider()
        if instance_id:
            from apps.instances.models import StrategyInstance

            instance = StrategyInstance.objects.filter(pk=instance_id).first()
            if instance is not None:
                provider_id = (instance.config or {}).get("marketdata_provider")
                if provider_id:
                    provider = get_marketdata_registry().get(provider_id)
        quote = provider.get_quote(instrument_id)
        if quote.last_price is None or quote.last_price <= 0:
            return None, False
        return quote.last_price, True
    except Exception:
        return None, False


def build_portfolio(user) -> dict:
    return _replay(user)


def open_positions(user, *, instance=None, with_marks: bool = True) -> list[dict]:
    positions = _replay(user, with_marks=with_marks)["positions"]
    if instance is not None:
        positions = [p for p in positions if p["instance_id"] == str(instance.pk)]
    return positions


def exposure_snapshot(user) -> dict:
    data = _replay(user, with_marks=False)
    return {
        "open_positions": data["summary"]["open_positions"],
        "gross_exposure": Decimal(data["summary"]["gross_exposure"]),
    }


def closed_trades(user) -> list[dict]:
    return _replay(user)["closed_trades"]


def gross_exposure(user) -> Decimal:
    return exposure_snapshot(user)["gross_exposure"]


def summary(user) -> dict:
    return _replay(user)["summary"]
