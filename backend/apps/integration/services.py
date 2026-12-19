"""Idempotent, read-only snapshot ingest and append-only execution ledger.

This module only observes. It never calls a broker, never imports the external
strategy, and never mutates external state. Unknown values stay None; an order's
requested quantity is never substituted for a confirmed fill.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone as dt_timezone
from decimal import Decimal, InvalidOperation
from typing import Any

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.utils.dateparse import parse_date, parse_datetime

from .models import (
    ExecutionEvent,
    ExternalOrder,
    ExternalPosition,
    IntegrationEndpoint,
    IntegrationHeartbeat,
    IntegrationSnapshot,
    ReconciliationIssue,
    ReconciliationRun,
    RiskEvent,
)

SCHEMA_VERSION = "1.0"
MAX_SNAPSHOT_BYTES = 1_048_576
STALE_AFTER_SECONDS = 30

_MONEY_FIELDS = (
    "original_qty",
    "filled_entry_qty",
    "remaining_qty",
    "avg_entry_price",
    "strategy_sl",
    "broker_verified_sl",
    "target1",
    "target2",
)


class SnapshotValidationError(ValueError):
    """A snapshot was rejected; the message is safe to return/log."""


def _decimal(value: Any, field: str) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise SnapshotValidationError(f"{field} is not a valid decimal.") from exc
    if not dec.is_finite():
        raise SnapshotValidationError(f"{field} is not finite.")
    return dec


def _require_mapping(payload: Any) -> dict:
    if not isinstance(payload, dict):
        raise SnapshotValidationError("Snapshot payload must be a JSON object.")
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    if len(encoded.encode("utf-8")) > MAX_SNAPSHOT_BYTES:
        raise SnapshotValidationError("Snapshot payload exceeds the size limit.")
    return payload


def canonical_sha256(payload: dict) -> str:
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def compute_event_key(
    *,
    strategy_slug: str,
    symbol: str,
    event_type: str,
    broker_order_id: str = "",
    sequence: int | None = None,
    quantity: Decimal | None = None,
    price: Decimal | None = None,
    event_at: datetime | None = None,
) -> str:
    identity = {
        "strategy": strategy_slug,
        "symbol": symbol,
        "type": event_type,
        "order": broker_order_id or f"seq:{sequence if sequence is not None else ''}",
        "qty": str(quantity) if quantity is not None else "",
        "price": str(price) if price is not None else "",
        "at": event_at.isoformat() if event_at else "",
    }
    return canonical_sha256(identity)


def _parse_dt(value: Any, field: str) -> datetime:
    parsed = parse_datetime(str(value)) if value else None
    if parsed is None:
        raise SnapshotValidationError(f"{field} must be an ISO-8601 datetime.")
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_timezone.utc)
    return parsed.astimezone(dt_timezone.utc)


def _parse_trading_date(value: Any) -> Any:
    if not value:
        return None
    return parse_date(str(value))


@transaction.atomic
def ingest_snapshot(endpoint: IntegrationEndpoint, payload: dict) -> dict:
    """Validate + persist a snapshot idempotently. Raises SnapshotValidationError."""
    data = _require_mapping(payload)

    if str(data.get("schema_version", "")) != SCHEMA_VERSION:
        raise SnapshotValidationError(
            f"Unsupported schema_version (expected {SCHEMA_VERSION})."
        )
    snapshot_id = data.get("snapshot_id")
    if not snapshot_id:
        raise SnapshotValidationError("snapshot_id is required.")
    sequence = data.get("sequence")
    if not isinstance(sequence, int) or sequence < 0:
        raise SnapshotValidationError("sequence must be a non-negative integer.")
    captured_at = _parse_dt(data.get("captured_at_utc"), "captured_at_utc")
    if captured_at > timezone.now() + timedelta(minutes=5):
        raise SnapshotValidationError("captured_at_utc is implausibly in the future.")

    digest = canonical_sha256(data)

    existing = IntegrationSnapshot.objects.filter(
        endpoint=endpoint, snapshot_id=snapshot_id
    ).first()
    if existing is not None:
        if existing.payload_sha256 == digest:
            return {"status": "duplicate", "snapshot_id": str(existing.snapshot_id)}
        raise SnapshotValidationError("Snapshot id reuse with a different payload.")

    conflicting = IntegrationSnapshot.objects.filter(
        endpoint=endpoint, sequence=sequence
    ).first()
    if conflicting is not None:
        if conflicting.payload_sha256 == digest:
            return {"status": "duplicate", "snapshot_id": str(conflicting.snapshot_id)}
        raise SnapshotValidationError(
            "Sequence already used by a different payload (replay/tamper suspected)."
        )

    last = (
        IntegrationSnapshot.objects.filter(endpoint=endpoint, accepted=True)
        .order_by("-sequence")
        .first()
    )
    if last is not None and sequence <= last.sequence:
        raise SnapshotValidationError("Snapshot sequence is out of order.")

    positions = data.get("positions", [])
    if not isinstance(positions, list):
        raise SnapshotValidationError("positions must be a list.")

    snapshot = IntegrationSnapshot.objects.create(
        endpoint=endpoint,
        snapshot_id=snapshot_id,
        sequence=sequence,
        schema_version=SCHEMA_VERSION,
        captured_at=captured_at,
        trading_date=_parse_trading_date(data.get("trading_date")),
        payload_sha256=digest,
        raw_payload=data,
        accepted=True,
    )

    age_ms = max(0, int((timezone.now() - captured_at).total_seconds() * 1000))
    IntegrationHeartbeat.objects.get_or_create(
        endpoint=endpoint,
        sequence=sequence,
        defaults={
            "captured_at": captured_at,
            "age_ms": age_ms,
            "health": (
                IntegrationHeartbeat.Health.OK
                if age_ms < STALE_AFTER_SECONDS * 1000
                else IntegrationHeartbeat.Health.STALE
            ),
            "payload_sha256": digest,
        },
    )

    applied = _apply_positions(endpoint, snapshot, positions)
    _apply_orders(endpoint, snapshot, data.get("orders", []))
    _apply_events(endpoint, snapshot, data.get("events", []))
    _reconcile_snapshot(endpoint, snapshot, data.get("positions", []))
    endpoint.last_seen_at = timezone.now()
    endpoint.save(update_fields=["last_seen_at", "updated_at"])

    return {
        "status": "accepted",
        "snapshot_id": str(snapshot.snapshot_id),
        "sequence": sequence,
        "positions_applied": applied,
    }


def _apply_positions(
    endpoint: IntegrationEndpoint, snapshot: IntegrationSnapshot, rows: list
) -> int:
    applied = 0
    for row in rows:
        if not isinstance(row, dict):
            raise SnapshotValidationError("Each position must be an object.")
        symbol = str(row.get("symbol") or "").strip()
        if not symbol:
            raise SnapshotValidationError("Position symbol is required.")
        values = {field: _decimal(row.get(field), field) for field in _MONEY_FIELDS}
        for field, value in values.items():
            if value is not None and value < 0:
                raise SnapshotValidationError(f"{field} must not be negative.")
        protection = str(row.get("protection_state") or "UNKNOWN").upper()
        if protection not in ExternalPosition.ProtectionState.values:
            protection = ExternalPosition.ProtectionState.UNKNOWN
        status = str(row.get("position_status") or "UNKNOWN").upper()
        if status not in ExternalPosition.PositionStatus.values:
            status = ExternalPosition.PositionStatus.UNKNOWN

        defaults = dict(values)
        defaults.update(
            {
                "side": str(row.get("side") or "LONG").upper(),
                "strategy_sl": values["strategy_sl"],
                "broker_verified_sl": values["broker_verified_sl"],
                "t1_status": str(row.get("t1_status") or "")[:16],
                "t2_status": str(row.get("t2_status") or "")[:16],
                "protection_state": protection,
                "position_status": status,
                "trading_date": snapshot.trading_date,
                "last_snapshot": snapshot,
                "strategy_reported_at": snapshot.captured_at,
            }
        )
        position, _created = ExternalPosition.objects.get_or_create(
            endpoint=endpoint,
            symbol=symbol,
            position_status=status,
            defaults=defaults,
        )
        if not _created:
            for field, value in defaults.items():
                setattr(position, field, value)
            position.save()
        applied += 1
    return applied


def _apply_orders(
    endpoint: IntegrationEndpoint, snapshot: IntegrationSnapshot, rows: list
) -> int:
    if not isinstance(rows, list):
        raise SnapshotValidationError("orders must be a list.")
    applied = 0
    for row in rows:
        if not isinstance(row, dict):
            raise SnapshotValidationError("Each order must be an object.")
        broker_order_id = str(row.get("broker_order_id") or "").strip()
        if not broker_order_id:
            continue
        symbol = str(row.get("symbol") or "").strip()
        if not symbol:
            raise SnapshotValidationError("Order symbol is required.")
        position = ExternalPosition.objects.filter(
            endpoint=endpoint, symbol=symbol
        ).order_by("-updated_at").first()
        ExternalOrder.objects.update_or_create(
            endpoint=endpoint,
            broker_order_id=broker_order_id,
            defaults={
                "position": position,
                "symbol": symbol,
                "intent_type": str(row.get("intent_type") or "")[:16],
                "order_type": str(row.get("order_type") or "")[:10],
                "side": str(row.get("side") or "")[:8],
                "quantity": _decimal(row.get("quantity"), "quantity"),
                "filled_quantity": _decimal(
                    row.get("filled_quantity"), "filled_quantity"
                ),
                "price": _decimal(row.get("price"), "price"),
                "trigger_price": _decimal(row.get("trigger_price"), "trigger_price"),
                "status": str(row.get("status") or "")[:20],
                "uncertain": bool(row.get("uncertain", False)),
                "source": str(row.get("source") or "st_reported")[:16],
                "event_at": _optional_dt(row.get("event_at"), "event_at"),
            },
        )
        applied += 1
    return applied


def _apply_events(
    endpoint: IntegrationEndpoint, snapshot: IntegrationSnapshot, rows: list
) -> int:
    if not isinstance(rows, list):
        raise SnapshotValidationError("events must be a list.")
    applied = 0
    for row in rows:
        if not isinstance(row, dict):
            raise SnapshotValidationError("Each event must be an object.")
        event_type = str(row.get("event_type") or "").strip()
        if not event_type:
            continue
        event_at = _optional_dt(row.get("event_at"), "event_at") or snapshot.captured_at
        record_event(
            event_type=event_type,
            strategy_slug=str(row.get("strategy_slug") or "st-daily-touch")[:100],
            event_at=event_at,
            endpoint=endpoint,
            mode="LIVE",
            broker_order_id=str(row.get("broker_order_id") or "")[:64],
            source_system="st_snapshot",
            source_authority=(
                row.get("source_authority")
                if row.get("source_authority") in ExecutionEvent.Authority.values
                else ExecutionEvent.Authority.STRATEGY_REPORTED
            ),
            quantity=_decimal(row.get("quantity"), "quantity"),
            price=_decimal(row.get("price"), "price"),
            reason=str(row.get("reason") or "")[:255],
            metadata={**row, "snapshot_id": str(snapshot.snapshot_id)},
            idempotency_key=(
                str(row.get("idempotency_key"))
                if row.get("idempotency_key")
                else f"{endpoint.pk}:{snapshot.sequence}:{event_type}:{row.get('broker_order_id', '')}"
            ),
        )
        applied += 1
    return applied


def _reconcile_snapshot(
    endpoint: IntegrationEndpoint, snapshot: IntegrationSnapshot, rows: list
) -> ReconciliationRun:
    run = ReconciliationRun.objects.create(
        endpoint=endpoint,
        snapshot=snapshot,
        trigger=ReconciliationRun.Trigger.INGEST,
        status=ReconciliationRun.Status.OK,
    )
    issues = 0
    for row in rows:
        if not isinstance(row, dict):
            continue
        symbol = str(row.get("symbol") or "")
        if not symbol:
            continue
        protection = str(row.get("protection_state") or "UNKNOWN").upper()
        if protection == "UNPROTECTED":
            ReconciliationIssue.objects.create(
                run=run,
                symbol=symbol,
                code="UNPROTECTED_POSITION",
                reconciliation_status="MISMATCH",
                severity=ReconciliationIssue.Severity.CRITICAL,
                expected={"protection_state": "PROTECTED"},
                observed={"protection_state": protection},
            )
            RiskEvent.objects.create(
                endpoint=endpoint,
                code="UNPROTECTED_POSITION",
                severity=RiskEvent.Severity.CRITICAL,
                detail={"symbol": symbol, "snapshot_id": str(snapshot.snapshot_id)},
                source="integration_reconciliation",
            )
            issues += 1
        elif (
            row.get("strategy_sl") not in (None, "")
            and row.get("broker_verified_sl") in (None, "")
        ):
            ReconciliationIssue.objects.create(
                run=run,
                symbol=symbol,
                code="BROKER_SL_UNVERIFIED",
                reconciliation_status="UNVERIFIED",
                severity=ReconciliationIssue.Severity.WARN,
                expected={"broker_verified_sl": row.get("strategy_sl")},
                observed={"broker_verified_sl": None},
            )
            issues += 1
    if issues:
        run.status = ReconciliationRun.Status.ISSUES
        run.finished_at = timezone.now()
        run.save(update_fields=["status", "finished_at"])
    return run


def _optional_dt(value: Any, field: str) -> datetime | None:
    if value in (None, ""):
        return None
    return _parse_dt(value, field)


@transaction.atomic
def record_event(
    *,
    event_type: str,
    strategy_slug: str,
    event_at: datetime,
    endpoint=None,
    instance=None,
    position=None,
    mode: str = "LIVE",
    broker_order_id: str = "",
    source_system: str = "st_adapter",
    source_authority: str = ExecutionEvent.Authority.STRATEGY_REPORTED,
    trading_date=None,
    previous_state: dict | None = None,
    new_state: dict | None = None,
    quantity: Decimal | None = None,
    price: Decimal | None = None,
    reason: str = "",
    correlation_id: str = "",
    metadata: dict | None = None,
    idempotency_key: str = "",
) -> ExecutionEvent:
    """Append one ledger event; duplicate event keys are a no-op.

    Pass ``idempotency_key`` for events derived from a snapshot (use the snapshot
    sequence) so a re-reported event with a drifted timestamp is still deduplicated.
    """
    symbol = ""
    if position is not None:
        symbol = position.symbol
    elif isinstance(metadata, dict):
        symbol = str(metadata.get("symbol") or "")

    if idempotency_key:
        key = canonical_sha256({"explicit": str(idempotency_key)})
    else:
        key = compute_event_key(
            strategy_slug=strategy_slug,
            symbol=symbol,
            event_type=event_type,
            broker_order_id=broker_order_id,
            quantity=quantity,
            price=price,
            event_at=event_at,
        )
    existing = ExecutionEvent.objects.filter(event_key=key).first()
    if existing is not None:
        return existing
    try:
        return ExecutionEvent.objects.create(
            event_key=key,
            event_type=event_type,
            strategy_slug=strategy_slug[:100],
            endpoint=endpoint,
            instance=instance,
            position=position,
            mode=mode,
            broker_order_id=broker_order_id[:64],
            source_system=source_system[:32],
            source_authority=source_authority,
            event_at=event_at,
            trading_date=trading_date,
            previous_state=previous_state or {},
            new_state=new_state or {},
            quantity=quantity,
            price=price,
            reason=reason[:255],
            correlation_id=str(correlation_id or "")[:64],
            payload_sha256=canonical_sha256(
                {"event_type": event_type, "symbol": symbol, "qty": str(quantity)}
            ),
            metadata=metadata or {},
        )
    except IntegrityError:
        return ExecutionEvent.objects.get(event_key=key)


def latest_accepted_snapshot(endpoint: IntegrationEndpoint) -> IntegrationSnapshot | None:
    return (
        IntegrationSnapshot.objects.filter(endpoint=endpoint, accepted=True)
        .order_by("-sequence")
        .first()
    )


def freshness(snapshot: IntegrationSnapshot | None) -> str:
    if snapshot is None:
        return "UNKNOWN"
    age = (timezone.now() - snapshot.captured_at).total_seconds()
    if age <= STALE_AFTER_SECONDS:
        return "LIVE"
    if age <= STALE_AFTER_SECONDS * 3:
        return "DELAYED"
    return "STALE"
