"""Incremental, idempotent ingestion of the ST telemetry JSONL spool.

Read-only with respect to the ST application. Records are committed together
with the file offset so a crash can never skip an accepted event.
"""
from __future__ import annotations

import json
import os
import time
from contextlib import contextmanager
from datetime import date, datetime, timezone as dt_timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.integration.models import (
    STEvent,
    STExecution,
    STIngestionState,
    STPositionSnapshot,
    STQuarantinedRecord,
)

SPOOL_GLOB = "st-telemetry-*.jsonl"
QUARANTINE_DIR = "quarantine"
LOCK_NAME = ".ingest.lock"
MAX_RAW_LINE = 4000


class IngestionLocked(RuntimeError):
    """Another ingestion process already owns the spool."""


@contextmanager
def ingestion_lock(spool: Path):
    """Cross-process lock using O_EXCL; stale locks older than one hour fail."""
    lock_path = spool / LOCK_NAME
    try:
        fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        try:
            age = time.time() - lock_path.stat().st_mtime
        except OSError:
            age = 0
        if age > 3600:
            try:
                lock_path.unlink()
            except OSError:
                pass
            fd = os.open(
                str(lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600
            )
        else:
            raise IngestionLocked(f"spool is locked: {lock_path.name}")
    try:
        os.write(fd, str(os.getpid()).encode("ascii"))
        os.close(fd)
        yield
    finally:
        try:
            os.close(fd)
        except OSError:
            pass
        try:
            lock_path.unlink()
        except OSError:
            pass


def _parse_timestamp(value: Any) -> datetime:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("timestamp_utc is required")
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_timezone.utc)
    return parsed.astimezone(dt_timezone.utc)


def _parse_date(value: Any, fallback: datetime) -> date:
    if isinstance(value, str) and len(value) >= 10:
        try:
            return date.fromisoformat(value[:10])
        except ValueError:
            pass
    return fallback.date()


def _decimal(value: Any) -> Optional[Decimal]:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None
    if not parsed.is_finite():
        return None
    return parsed


def _provenance(event: Dict[str, Any]) -> str:
    metadata = event.get("metadata")
    if isinstance(metadata, dict):
        candidate = str(metadata.get("provenance") or "")
        if candidate in STEvent.Provenance.values:
            return candidate
    event_type = str(event.get("event_type") or "")
    status = str(event.get("status") or "").upper()
    if event_type in ("ENTRY_FILLED", "EXIT_FILLED") and status == "CONFIRMED":
        return STEvent.Provenance.BROKER_CONFIRMED
    if event_type.endswith("_SUBMITTED"):
        return STEvent.Provenance.BROKER_SUBMITTED
    return STEvent.Provenance.STRATEGY_REPORTED


def _position_key(event: Dict[str, Any], trading_date: date) -> str:
    explicit = str(event.get("position_id") or "").strip()
    if explicit:
        return explicit
    symbol = str(event.get("symbol") or "").strip().upper()
    side = str(event.get("side") or "").strip().upper()
    return f"{trading_date.isoformat()}:{symbol}:{side}"


def build_event(event: Dict[str, Any]) -> STEvent:
    event_type = str(event.get("event_type") or "").strip()
    event_id = str(event.get("event_id") or "").strip()
    if not event_type or not event_id:
        raise ValueError("event_id and event_type are required")

    timestamp_utc = _parse_timestamp(event.get("timestamp_utc"))
    trading_date = _parse_date(event.get("trading_date"), timestamp_utc)

    return STEvent(
        event_id=event_id[:64],
        event_type=event_type[:64],
        source=str(event.get("source") or "")[:48],
        strategy_id=str(event.get("strategy_id") or "st-daily-touch")[:64],
        symbol=str(event.get("symbol") or "")[:100],
        side=str(event.get("side") or "")[:8],
        status=str(event.get("status") or "")[:32],
        timestamp_utc=timestamp_utc,
        timestamp_ist=str(event.get("timestamp_ist") or "")[:40],
        trading_date=trading_date,
        correlation_id=str(event.get("correlation_id") or "")[:64],
        broker_order_id=str(event.get("broker_order_id") or "")[:64],
        position_id=str(event.get("position_id") or "")[:100],
        payload=event,
        provenance=_provenance(event),
    )


def _build_execution(event: Dict[str, Any], st_event: STEvent) -> Optional[STExecution]:
    event_type = st_event.event_type
    if event_type not in ("ENTRY_FILLED", "EXIT_FILLED"):
        return None
    if st_event.provenance != STEvent.Provenance.BROKER_CONFIRMED:
        return None
    if st_event.status.upper() != "CONFIRMED":
        return None
    quantity = _decimal(event.get("filled_quantity"))
    price = _decimal(event.get("price"))
    if quantity is None or quantity <= 0 or price is None or price <= 0:
        return None

    return STExecution(
        execution_id=st_event.event_id,
        event=st_event,
        broker_order_id=st_event.broker_order_id,
        position_key=_position_key(event, st_event.trading_date),
        symbol=st_event.symbol,
        side=st_event.side,
        execution_type=(
            STExecution.ExecutionType.ENTRY
            if event_type == "ENTRY_FILLED"
            else STExecution.ExecutionType.EXIT
        ),
        quantity=quantity,
        average_price=price,
        executed_at=st_event.timestamp_utc,
        broker_status="COMPLETE",
        provenance=st_event.provenance,
        metadata={
            "broker_status": "COMPLETE",
            "source_event": st_event.event_id,
        },
    )


def _metadata(event: Dict[str, Any]) -> Dict[str, Any]:
    value = event.get("metadata")
    return value if isinstance(value, dict) else {}


def _build_snapshot(
    event: Dict[str, Any], st_event: STEvent
) -> Optional[STPositionSnapshot]:
    if not st_event.event_type.startswith("POSITION_"):
        return None
    if not st_event.symbol:
        return None

    metadata = _metadata(event)
    position_key = _position_key(event, st_event.trading_date)
    remaining = _decimal(event.get("remaining_quantity"))
    filled = _decimal(event.get("filled_quantity"))
    price = _decimal(event.get("price"))

    broker_quantity = None
    if st_event.event_type in ("POSITION_OPENED", "POSITION_RESTORED"):
        broker_quantity = filled if filled is not None else remaining
    else:
        broker_quantity = remaining

    strategy_quantity = _decimal(metadata.get("strategy_quantity"))
    if strategy_quantity is None:
        strategy_quantity = _decimal(event.get("requested_quantity"))

    strategy_entry = _decimal(metadata.get("strategy_entry_price"))
    broker_entry = _decimal(metadata.get("broker_average_entry_price"))
    if broker_entry is None and st_event.event_type == "POSITION_OPENED":
        broker_entry = price

    protection = str(metadata.get("protection_state") or "").strip().upper()
    if not protection:
        protection = (
            "VERIFIED"
            if metadata.get("protection_verified") is True
            else "UNKNOWN"
        )

    return STPositionSnapshot(
        snapshot_id=st_event.event_id,
        event=st_event,
        position_key=position_key,
        symbol=st_event.symbol,
        side=st_event.side,
        strategy_quantity=strategy_quantity,
        broker_quantity=broker_quantity,
        strategy_entry_price=strategy_entry,
        broker_entry_price=broker_entry,
        current_price=_decimal(metadata.get("current_price")),
        strategy_sl=_decimal(metadata.get("strategy_sl")),
        broker_sl_status=str(metadata.get("broker_sl_status") or "")[:32],
        target1=_decimal(metadata.get("target1")),
        target2=_decimal(metadata.get("target2")),
        remaining_quantity=remaining,
        executed_exit_quantity=_decimal(metadata.get("executed_exit_quantity")),
        unrealized_pnl=_decimal(metadata.get("unrealized_pnl")),
        strategy_status=st_event.status,
        broker_status=str(metadata.get("broker_status") or st_event.status)[:32],
        protection_status=protection[:32],
        snapshot_at=st_event.timestamp_utc,
        provenance=st_event.provenance,
        metadata=metadata,
    )


def _configured_owner():
    email = str(getattr(settings, "ST_OWNER_EMAIL", "") or "").strip()
    if not email:
        return None
    from django.contrib.auth import get_user_model

    User = get_user_model()
    return User.objects.filter(email__iexact=email).first() or User.objects.filter(
        username__iexact=email
    ).first()


def _enqueue_st_notification(event: STEvent, raw: Dict[str, Any]) -> None:
    if not getattr(settings, "ST_NOTIFICATIONS_ENABLED", False):
        return
    from apps.notifications.outbox import enqueue_notification

    event_type = event.event_type
    if event_type not in _ST_NOTIFICATION_EVENTS:
        return
    owner = _configured_owner()
    if owner is None:
        # Never broadcast a private trading notification to every user.
        return
    payload = raw.get("payload")
    body = ""
    if isinstance(payload, dict):
        body = str(payload.get("message") or payload.get("reason") or "")
    body = body or event.symbol or event_type
    metadata = {
        "event_id": event.event_id,
        "strategy_slug": "st-daily-touch",
        "strategy_name": "ST Daily Touch",
        "trading_mode": "LIVE",
        "symbol": event.symbol,
        "side": event.side,
        "status": event.status,
        "broker_order_id": event.broker_order_id,
    }
    transaction.on_commit(
        lambda: enqueue_notification(
            event_type=f"st.{event_type.lower()}",
            title=f"ST Daily Touch LIVE: {event_type.replace('_', ' ').title()}",
            body=body[:1000],
            severity=(
                "ERROR" if event_type in _ST_ERROR_EVENTS
                else "WARN" if event_type in _ST_WARN_EVENTS
                else "INFO"
            ),
            dedupe_key=f"st:{event.event_id}",
            payload={"event_id": event.event_id, "symbol": event.symbol},
            user=owner,
            metadata=metadata,
            strategy_slug="st-daily-touch",
            strategy_name="ST Daily Touch",
            trading_mode="LIVE",
        )
    )


_ST_NOTIFICATION_EVENTS = frozenset(
    {
        "SERVICE_STARTED",
        "SERVICE_STOPPED",
        "ENTRY_SIGNAL",
        "ENTRY",
        "ENTRY_FILLED",
        "PARTIAL",
        "EXIT",
        "EXIT_FILLED",
        "POSITION_OPENED",
        "POSITION_RESTORED",
        "POSITION_CLOSED",
        "CRITICAL_PROTECTION",
        "RISK_FILTER",
        "RECONCILIATION_MISMATCH",
        "BROKER_DISCONNECTED",
        "DATA_STALE",
        "WORKER_FAILURE",
    }
)
_ST_ERROR_EVENTS = frozenset(
    {
        "CRITICAL_PROTECTION",
        "RECONCILIATION_MISMATCH",
        "BROKER_DISCONNECTED",
        "WORKER_FAILURE",
    }
)
_ST_WARN_EVENTS = frozenset({"RISK_FILTER", "DATA_STALE", "PARTIAL"})


def apply_event(event: Dict[str, Any]) -> bool:
    """Store one event and its derived rows. Returns False for a duplicate."""
    st_event = build_event(event)
    if STEvent.objects.filter(event_id=st_event.event_id).exists():
        return False

    with transaction.atomic():
        st_event.save()
        execution = _build_execution(event, st_event)
        if execution is not None:
            STExecution.objects.get_or_create(
                execution_id=execution.execution_id, defaults={
                    field.attname: getattr(execution, field.attname)
                    for field in execution._meta.concrete_fields
                    if field.attname != "id" and field.attname != "created_at"
                }
            )
        snapshot = _build_snapshot(event, st_event)
        if snapshot is not None:
            STPositionSnapshot.objects.get_or_create(
                snapshot_id=snapshot.snapshot_id, defaults={
                    field.attname: getattr(snapshot, field.attname)
                    for field in snapshot._meta.concrete_fields
                    if field.attname != "id" and field.attname != "created_at"
                }
            )
        _enqueue_st_notification(st_event, event)
    return True


def _quarantine(
    spool: Path,
    file_name: str,
    byte_offset: int,
    line_number: int,
    raw_line: str,
    error: str,
) -> None:
    directory = spool / QUARANTINE_DIR
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / f"{file_name}.quarantine.jsonl"
    payload = {
        "file": file_name,
        "byte_offset": byte_offset,
        "line_number": line_number,
        "error": error[:255],
        "raw_line": raw_line[:MAX_RAW_LINE],
        "quarantined_at": timezone.now().isoformat(),
    }
    flags = os.O_CREAT | os.O_APPEND | os.O_WRONLY
    fd = os.open(str(path), flags, 0o600)
    try:
        os.write(fd, (json.dumps(payload, ensure_ascii=False) + "\n").encode("utf-8"))
    finally:
        os.close(fd)
    STQuarantinedRecord.objects.create(
        file_name=file_name,
        byte_offset=byte_offset,
        line_number=line_number,
        raw_line=raw_line[:MAX_RAW_LINE],
        error=error[:255],
    )


def ingest_file(path: Path, spool: Path) -> Dict[str, Any]:
    state, _ = STIngestionState.objects.get_or_create(file_name=path.name)
    size = path.stat().st_size
    if state.offset > size:
        state.offset = 0
        state.last_error = "file shrank; offset reset"
        state.save(update_fields=["offset", "last_error", "updated_at"])

    processed = 0
    duplicates = 0
    quarantined = 0
    line_number = 0
    last_error = ""

    with path.open("rb") as handle:
        handle.seek(state.offset)
        while True:
            byte_offset = handle.tell()
            raw = handle.readline()
            if not raw:
                break
            if not raw.endswith(b"\n"):
                # Incomplete tail: leave the offset before it for the next run.
                break
            line_number += 1
            next_offset = byte_offset + len(raw)

            try:
                decoded = raw.decode("utf-8")
                event = json.loads(decoded)
                if not isinstance(event, dict):
                    raise ValueError("record is not a JSON object")
                created = apply_event(event)
            except Exception as exc:  # noqa: BLE001 - quarantine one bad record
                last_error = f"{type(exc).__name__}: {exc}"
                try:
                    _quarantine(
                        spool,
                        path.name,
                        byte_offset,
                        line_number,
                        raw.decode("utf-8", errors="replace"),
                        last_error,
                    )
                finally:
                    with transaction.atomic():
                        state.events_rejected += 1
                        state.events_quarantined += 1
                        state.offset = next_offset
                        state.last_error = last_error[:255]
                        state.health = STIngestionState.Health.DEGRADED
                        state.save()
                quarantined += 1
            else:
                with transaction.atomic():
                    state.offset = next_offset
                    state.events_processed += 1
                    state.last_success_at = timezone.now()
                    state.last_error = ""
                    state.health = STIngestionState.Health.OK
                    state.save()
                if created:
                    processed += 1
                else:
                    duplicates += 1

    state.file_size = size
    state.save(update_fields=["file_size", "updated_at"])
    return {
        "file": path.name,
        "offset": state.offset,
        "size": size,
        "processed": processed,
        "duplicates": duplicates,
        "quarantined": quarantined,
        "last_error": last_error,
    }


def ingest_spool(
    spool: Optional[Path] = None, file_name: Optional[str] = None
) -> Dict[str, Any]:
    directory = Path(spool or getattr(settings, "ST_TELEMETRY_DIR", ""))
    if not directory or not directory.is_dir():
        raise FileNotFoundError(f"telemetry spool not found: {directory}")

    if file_name:
        files: List[Path] = [directory / file_name]
    else:
        files = sorted(directory.glob(SPOOL_GLOB))

    results: List[Dict[str, Any]] = []
    with ingestion_lock(directory):
        for path in files:
            if not path.is_file():
                continue
            results.append(ingest_file(path, directory))
    return {"spool": str(directory), "files": results}
