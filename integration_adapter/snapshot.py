"""Snapshot normalization.

Maps ST's persisted trade dictionaries to the platform snapshot contract.

ST persists `tool_positions_today.json` as:
    {"trading_date": "...", "positions": {"<symbol>": {trade fields}}}

Known trade keys used here: side, qty, remaining_qty, entry, current_sl,
initial_sl, target1, target2, partial_done, broker_order_id,
broker_sl_order_id, entry_time.

Anything absent is emitted as null/UNKNOWN. A strategy-reported value is never
labelled as broker-verified.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from .sources import SourceRead, positions_from, symbols_from, trading_date_from

SCHEMA_VERSION = "1.0"
STRATEGY_ID = "st-daily-touch"
SOURCE_SYSTEM = "st_dailytouchzerodha"
EXECUTION_MODE = "LIVE"


def _num(value: Any) -> str | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return repr(number)


def _text(value: Any, limit: int = 64) -> str:
    if value is None:
        return ""
    return str(value)[:limit]


def _strategy_sl(trade: dict) -> str | None:
    """`current_sl` is the live strategy stop; `initial_sl` is the original."""
    return _num(trade.get("current_sl")) or _num(trade.get("initial_sl"))


def _position_status(remaining: str | None) -> str:
    if remaining is None:
        return "UNKNOWN"
    try:
        quantity = float(remaining)
    except ValueError:
        return "UNKNOWN"
    return "CLOSED" if quantity <= 0 else "OPEN"


def _protection_state(trade: dict) -> str:
    """Strategy-reported protection. The adapter cannot verify broker SL state."""
    if trade.get("broker_sl_order_id"):
        return "UNKNOWN"
    return "UNPROTECTED"


def normalize_position(symbol: str, trade: dict) -> dict:
    remaining = _num(trade.get("remaining_qty"))
    partial_done = bool(trade.get("partial_done"))
    return {
        "symbol": symbol,
        "side": _text(trade.get("side") or "LONG", 8).upper(),
        "original_qty": _num(trade.get("qty")),
        # ST does not persist a separate confirmed-fill quantity. Never infer it.
        "filled_entry_qty": None,
        "remaining_qty": remaining,
        "avg_entry_price": _num(trade.get("entry")),
        "strategy_sl": _strategy_sl(trade),
        "broker_verified_sl": None,
        "target1": _num(trade.get("target1")),
        "target2": _num(trade.get("target2")),
        "t1_status": "DONE" if partial_done else "PENDING",
        "t2_status": "",
        "protection_state": _protection_state(trade),
        "position_status": _position_status(remaining),
        "broker_order_id": _text(trade.get("broker_order_id")),
        "broker_sl_order_id": _text(trade.get("broker_sl_order_id")),
        "provenance": "strategy_reported",
        "entry_time": _text(trade.get("entry_time"), 40),
    }


def _source_meta(source: SourceRead | None) -> dict:
    if source is None:
        return {"ok": False, "error": "not_read"}
    return {
        "ok": source.ok,
        "sha256": source.sha256,
        "size": source.size,
        "mtime_utc": source.mtime_utc,
        "error": source.error,
    }


def build_snapshot(
    *,
    snapshot_id: str,
    sequence: int,
    source_instance: str,
    sources: dict[str, SourceRead | None],
    captured_at: datetime | None = None,
) -> dict:
    """Assemble the versioned snapshot payload from already-read sources."""
    captured = (captured_at or datetime.now(tz=timezone.utc)).astimezone(timezone.utc)

    tool = sources.get("tool_positions_today.json")
    duplicate = sources.get("broker_duplicate_today.json")
    closed = sources.get("closed_trades_today.json")
    ip_state = sources.get("ip_state.json")

    positions: list[dict] = []
    trading_date = None
    if tool is not None and tool.ok and tool.payload:
        trading_date = trading_date_from(tool.payload)
        for symbol, trade in sorted(positions_from(tool.payload).items()):
            positions.append(normalize_position(symbol, trade))

    ip_fields: dict = {}
    if ip_state is not None and ip_state.ok and ip_state.payload:
        for key in ("ip_match", "last_checked", "last_update_status", "last_error"):
            value = ip_state.payload.get(key)
            if isinstance(value, (str, bool)) or value is None:
                ip_fields[key] = value

    degraded = [
        {"source": name, "reason": (source.error if source is not None else "not_read")}
        for name, source in sorted(sources.items())
        if source is None or not source.ok
    ]

    return {
        "schema_version": SCHEMA_VERSION,
        "snapshot_id": snapshot_id,
        "source_system": SOURCE_SYSTEM,
        "source_instance": source_instance,
        "sequence": sequence,
        "captured_at_utc": captured.isoformat().replace("+00:00", "Z"),
        "trading_date": trading_date,
        "strategy_id": STRATEGY_ID,
        "execution_mode": EXECUTION_MODE,
        "service_status": {
            "state_present": bool(tool is not None and tool.ok),
            # The adapter observes files only; it cannot confirm the ST process.
            "observed_service_hint": "UNKNOWN",
        },
        "positions": positions,
        # ST does not persist an order ledger; orders/events are unavailable.
        "orders": [],
        "events": [],
        "sources": {
            "allowlisted": sorted(sources),
            "files": {name: _source_meta(source) for name, source in sorted(sources.items())},
            "duplicate_guard_symbols": (
                symbols_from(duplicate.payload)
                if duplicate is not None and duplicate.ok
                else []
            ),
            "closed_trade_count": (
                len(positions_from(closed.payload))
                if closed is not None and closed.ok
                else None
            ),
            "ip_state": ip_fields,
        },
        "degraded": degraded,
        "provenance": {
            "entry_price": "strategy_reported",
            "strategy_sl": "strategy_reported",
            "broker_verified_sl": "unavailable",
            "quantities": "strategy_reported",
        },
    }
