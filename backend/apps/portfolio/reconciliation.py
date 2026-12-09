"""Read-only reconciliation between plugin strategy state and the paper ledger.

No writes, no invented fills, no automatic correction.
"""
from __future__ import annotations

from decimal import Decimal

from apps.instances import services as instance_services
from apps.instances.models import StrategyInstance

from .services import open_positions


def _state_positions(instance: StrategyInstance) -> dict[str, Decimal]:
    positions: dict[str, Decimal] = {}
    if instance.plugin_id == "st-daily-touch":
        entry = instance_services.get_state(instance, "st", "engine")
        trades = (entry.value if entry else {}).get("live_trades", {})
        for instrument, trade in trades.items():
            positions[instrument] = Decimal(str(trade.get("remaining_qty", 0)))
    elif instance.plugin_id == "index-avg":
        entry = instance_services.get_state(instance, "index", "engine")
        position = (entry.value if entry else {}).get("active_position")
        if position:
            positions[position["instrument_id"]] = Decimal(
                str(position.get("quantity", 0))
            )
    return positions


def reconcile_user(user) -> dict:
    discrepancies: list[dict] = []
    checked = 0
    for instance in StrategyInstance.objects.filter(user=user).order_by("created_at"):
        if instance.plugin_id not in {"st-daily-touch", "index-avg"}:
            continue
        checked += 1
        state_positions = _state_positions(instance)
        ledger_positions = {
            p["instrument_id"]: Decimal(p["quantity"])
            for p in open_positions(user, instance=instance, with_marks=False)
        }
        for instrument in sorted(set(state_positions) | set(ledger_positions)):
            state_qty = state_positions.get(instrument)
            ledger_qty = ledger_positions.get(instrument)
            if state_qty is None:
                kind = "STATE_MISSING"
            elif ledger_qty is None:
                kind = "LEDGER_MISSING"
            elif state_qty != ledger_qty:
                kind = "QUANTITY_MISMATCH"
            else:
                continue
            discrepancies.append(
                {
                    "type": kind,
                    "strategy_slug": instance.strategy.slug,
                    "plugin_id": instance.plugin_id,
                    "instance_id": str(instance.pk),
                    "instance_name": instance.name,
                    "instrument_id": instrument,
                    "state_quantity": str(state_qty) if state_qty is not None else None,
                    "ledger_quantity": str(ledger_qty) if ledger_qty is not None else None,
                }
            )
    return {
        "ok": not discrepancies,
        "instances_checked": checked,
        "discrepancies": discrepancies,
        "note": "Read-only comparison; no fills or strategy state were changed.",
    }
