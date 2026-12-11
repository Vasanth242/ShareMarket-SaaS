"""Read-only monitoring services for ST Daily Touch telemetry."""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, time, timedelta
from decimal import Decimal
from typing import Any, Dict, Iterable, List, Optional

from django.db.models import Count
from django.utils import timezone

from .models import (
    STEvent,
    STExecution,
    STIngestionState,
    STPositionSnapshot,
)

ORDER_EVENT_TYPES = (
    "ENTRY_SUBMITTED",
    "ENTRY_FILLED",
    "ENTRY_REJECTED",
    "ENTRY_UNCERTAIN",
    "EXIT_SUBMITTED",
    "EXIT_FILLED",
    "EXIT_REJECTED",
    "EXIT_UNCERTAIN",
    "EXIT_ERROR",
    "STOPLOSS_SUBMITTED",
    "STOPLOSS_PLACED",
    "STOPLOSS_MODIFICATION_REQUESTED",
    "STOPLOSS_MODIFICATION_FAILED",
    "STOPLOSS_CANCELLED",
)


def decimal_str(value: Optional[Decimal]) -> Optional[str]:
    if value is None:
        return None
    return format(value, "f")


def _iso(value) -> Optional[str]:
    if value is None:
        return None
    return value.isoformat()


def serialize_event(event: STEvent) -> Dict[str, Any]:
    return {
        "id": str(event.id),
        "event_id": event.event_id,
        "event_type": event.event_type,
        "source": event.source,
        "strategy_id": event.strategy_id,
        "symbol": event.symbol,
        "side": event.side,
        "status": event.status,
        "timestamp_utc": _iso(event.timestamp_utc),
        "timestamp_ist": event.timestamp_ist,
        "trading_date": event.trading_date.isoformat() if event.trading_date else None,
        "correlation_id": event.correlation_id,
        "broker_order_id": event.broker_order_id,
        "position_id": event.position_id,
        "provenance": event.provenance,
        "payload": event.payload,
        "created_at": _iso(event.created_at),
    }


def serialize_execution(execution: STExecution) -> Dict[str, Any]:
    return {
        "execution_id": execution.execution_id,
        "broker_order_id": execution.broker_order_id,
        "position_key": execution.position_key,
        "symbol": execution.symbol,
        "side": execution.side,
        "execution_type": execution.execution_type,
        "quantity": decimal_str(execution.quantity),
        "average_price": decimal_str(execution.average_price),
        "executed_at": _iso(execution.executed_at),
        "broker_status": execution.broker_status,
        "provenance": execution.provenance,
        "metadata": execution.metadata,
    }


def serialize_snapshot(snapshot: STPositionSnapshot) -> Dict[str, Any]:
    return {
        "snapshot_id": snapshot.snapshot_id,
        "position_key": snapshot.position_key,
        "symbol": snapshot.symbol,
        "side": snapshot.side,
        "strategy_quantity": decimal_str(snapshot.strategy_quantity),
        "broker_quantity": decimal_str(snapshot.broker_quantity),
        "strategy_entry_price": decimal_str(snapshot.strategy_entry_price),
        "broker_entry_price": decimal_str(snapshot.broker_entry_price),
        "current_price": decimal_str(snapshot.current_price),
        "strategy_sl": decimal_str(snapshot.strategy_sl),
        "broker_sl_status": snapshot.broker_sl_status,
        "target1": decimal_str(snapshot.target1),
        "target2": decimal_str(snapshot.target2),
        "remaining_quantity": decimal_str(snapshot.remaining_quantity),
        "executed_exit_quantity": decimal_str(snapshot.executed_exit_quantity),
        "unrealized_pnl": decimal_str(snapshot.unrealized_pnl),
        "strategy_status": snapshot.strategy_status,
        "broker_status": snapshot.broker_status,
        "protection_status": snapshot.protection_status,
        "snapshot_at": _iso(snapshot.snapshot_at),
        "provenance": snapshot.provenance,
        "metadata": snapshot.metadata,
    }


def serialize_ingestion_state(state: STIngestionState) -> Dict[str, Any]:
    return {
        "file_name": state.file_name,
        "offset": state.offset,
        "file_size": state.file_size,
        "events_processed": state.events_processed,
        "events_rejected": state.events_rejected,
        "events_quarantined": state.events_quarantined,
        "last_success_at": _iso(state.last_success_at),
        "last_error": state.last_error,
        "health": state.health,
        "updated_at": _iso(state.updated_at),
    }


def latest_snapshots(include_closed: bool = False) -> List[STPositionSnapshot]:
    seen = set()
    latest: List[STPositionSnapshot] = []
    for snapshot in STPositionSnapshot.objects.order_by(
        "position_key", "-snapshot_at", "-created_at"
    ):
        if snapshot.position_key in seen:
            continue
        seen.add(snapshot.position_key)
        if not include_closed and snapshot.strategy_status in ("EXITED", "CLOSED"):
            continue
        latest.append(snapshot)
    return latest


def realized_pnl(
    executions: Optional[Iterable[STExecution]] = None,
) -> Dict[str, Any]:
    """Average-cost realised P&L from broker-confirmed executions only."""
    rows = list(
        executions
        if executions is not None
        else STExecution.objects.filter(provenance="broker_confirmed").order_by(
            "position_key", "executed_at"
        )
    )

    positions: Dict[str, Dict[str, Any]] = defaultdict(
        lambda: {
            "position_key": "",
            "side": "",
            "realized": Decimal("0"),
            "open_quantity": Decimal("0"),
            "open_cost": Decimal("0"),
            "matched_exit_quantity": Decimal("0"),
            "unmatched_exit_quantity": Decimal("0"),
        }
    )

    for execution in rows:
        key = execution.position_key or f"{execution.symbol}:{execution.side}"
        bucket = positions[key]
        bucket["position_key"] = key
        bucket["side"] = execution.side

        quantity = execution.quantity or Decimal("0")
        price = execution.average_price
        if quantity <= 0 or price is None:
            continue

        if execution.execution_type == STExecution.ExecutionType.ENTRY:
            bucket["open_quantity"] += quantity
            bucket["open_cost"] += quantity * price
            continue

        if bucket["open_quantity"] <= 0:
            bucket["unmatched_exit_quantity"] += quantity
            continue

        close_qty = min(quantity, bucket["open_quantity"])
        average_entry = bucket["open_cost"] / bucket["open_quantity"]
        if execution.side.upper() == "SHORT":
            pnl = (average_entry - price) * close_qty
        else:
            pnl = (price - average_entry) * close_qty

        bucket["realized"] += pnl
        bucket["open_cost"] -= average_entry * close_qty
        bucket["open_quantity"] -= close_qty
        bucket["matched_exit_quantity"] += close_qty
        if quantity > close_qty:
            bucket["unmatched_exit_quantity"] += quantity - close_qty

    total = sum((item["realized"] for item in positions.values()), Decimal("0"))
    return {
        "total_realized": total,
        "positions": list(positions.values()),
        "verified": True,
        "provenance": "broker_confirmed",
    }


def _freshness(last_seen) -> Dict[str, Any]:
    if last_seen is None:
        return {"label": "UNKNOWN", "age_seconds": None}
    age = max(0, int((timezone.now() - last_seen).total_seconds()))
    if age <= 60:
        label = "LIVE"
    elif age <= 180:
        label = "DELAYED"
    else:
        label = "STALE"
    return {"label": label, "age_seconds": age}


def health_payload() -> Dict[str, Any]:
    heartbeat = (
        STEvent.objects.filter(event_type="HEARTBEAT")
        .order_by("-timestamp_utc")
        .first()
    )
    service_event = (
        STEvent.objects.filter(event_type__in=("SERVICE_STARTED", "SERVICE_STOPPED"))
        .order_by("-timestamp_utc")
        .first()
    )
    ingestion = list(STIngestionState.objects.order_by("file_name"))
    last_success = max(
        (row.last_success_at for row in ingestion if row.last_success_at),
        default=None,
    )
    if not ingestion:
        ingestion_health = "UNKNOWN"
    elif any(row.health != STIngestionState.Health.OK for row in ingestion):
        ingestion_health = "DEGRADED"
    elif last_success is None or (timezone.now() - last_success).total_seconds() > 300:
        ingestion_health = "STALE"
    else:
        ingestion_health = "OK"

    return {
        "freshness": _freshness(heartbeat.timestamp_utc if heartbeat else None),
        "last_heartbeat": serialize_event(heartbeat) if heartbeat else None,
        "service": serialize_event(service_event) if service_event else None,
        "service_state": (
            (
                service_event.status
                if service_event
                and service_event.event_type == "SERVICE_STOPPED"
                and (heartbeat is None or service_event.timestamp_utc >= heartbeat.timestamp_utc)
                else (heartbeat.status if heartbeat else (service_event.status if service_event else "UNKNOWN"))
            )
        ),
        "ingestion": [serialize_ingestion_state(row) for row in ingestion],
        "ingestion_health": ingestion_health,
        "ingestion_lag_seconds": (
            int((timezone.now() - last_success).total_seconds())
            if last_success is not None
            else None
        ),
    }


def overview_payload() -> Dict[str, Any]:
    today = timezone.localdate()
    today_events = STEvent.objects.filter(trading_date=today)
    counts = {
        row["event_type"]: row["count"]
        for row in today_events.values("event_type").annotate(count=Count("id"))
    }
    executions = STExecution.objects.filter(
        executed_at__gte=timezone.make_aware(datetime.combine(today, time.min)),
        executed_at__lt=timezone.make_aware(
            datetime.combine(today + timedelta(days=1), time.min)
        ),
    )
    pnl = realized_pnl(executions)
    positions = latest_snapshots()
    unrealized = [
        snapshot.unrealized_pnl
        for snapshot in positions
        if snapshot.unrealized_pnl is not None
    ]

    return {
        "trading_date": today.isoformat(),
        "service_state": health_payload()["service_state"],
        "event_counts": counts,
        "today_signals": counts.get("ENTRY_SIGNAL", 0) + counts.get("ENTRY", 0),
        "today_entries": counts.get("ENTRY_FILLED", 0),
        "open_positions": len(positions),
        "executions_today": executions.count(),
        "realized_pnl_today": decimal_str(pnl["total_realized"]),
        "realized_pnl_provenance": "broker_confirmed",
        "unrealized_pnl": (
            decimal_str(sum(unrealized, Decimal("0"))) if unrealized else None
        ),
        "unrealized_pnl_provenance": "strategy_reported" if unrealized else "UNVERIFIED",
        "positions": [serialize_snapshot(snapshot) for snapshot in positions],
        "freshness": health_payload()["freshness"],
    }
