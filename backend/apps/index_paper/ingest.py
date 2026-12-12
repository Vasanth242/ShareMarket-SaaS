"""Incremental ingestion of the isolated Index-avg PAPER JSONL spool."""
from __future__ import annotations

import json
import os
import time
from contextlib import contextmanager
from datetime import date, datetime, timezone as dt_timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Dict, Optional

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from .models import (
    IndexPaperEvent,
    IndexPaperIngestionState,
    IndexPaperOrder,
    IndexPaperPosition,
    IndexPaperQuarantine,
    IndexPaperTrade,
)

SPOOL_GLOB = "index-paper-*.jsonl"
LOCK_NAME = ".ingest.lock"
QUARANTINE_DIR = "quarantine"
MAX_RAW_LINE = 4000


class IndexPaperLocked(RuntimeError):
    pass


class IndexPaperOwnerMissing(RuntimeError):
    pass


def _configured_owner():
    email = str(getattr(settings, "INDEX_PAPER_OWNER_EMAIL", "") or "").strip()
    if not email:
        return None
    User = get_user_model()
    return User.objects.filter(email__iexact=email).first() or User.objects.filter(
        username__iexact=email
    ).first()


@contextmanager
def ingest_lock(spool: Path):
    path = spool / LOCK_NAME
    try:
        fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    except FileExistsError:
        try:
            age = time.time() - path.stat().st_mtime
        except OSError:
            age = 0
        if age > 3600:
            try:
                path.unlink()
            except OSError:
                pass
            fd = os.open(str(path), os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        else:
            raise IndexPaperLocked("index paper spool is locked")
    try:
        os.write(fd, str(os.getpid()).encode("ascii"))
        yield
    finally:
        os.close(fd)
        try:
            path.unlink()
        except OSError:
            pass


def _decimal(value: Any) -> Optional[Decimal]:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return parsed if parsed.is_finite() else None


def _timestamp(value: Any) -> datetime:
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_timezone.utc)
    return parsed.astimezone(dt_timezone.utc)


def _date(value: Any, fallback: datetime) -> date:
    try:
        return date.fromisoformat(str(value)[:10])
    except (TypeError, ValueError):
        return fallback.date()


def _position(
    event: IndexPaperEvent, payload: Dict[str, Any], now: datetime, owner=None
) -> Optional[IndexPaperPosition]:
    if not event.position_id or not event.symbol:
        return None
    defaults = {
        "owner": owner,
        "symbol": event.symbol,
        "side": event.side,
        "status": event.status or str(payload.get("position_status") or "OPEN"),
        "quantity": _decimal(payload.get("quantity")),
        "remaining_quantity": _decimal(payload.get("remaining_quantity")),
        "entry_price": _decimal(payload.get("entry_price")),
        "current_price": _decimal(payload.get("current_price")),
        "stop_price": _decimal(payload.get("stop_price")),
        "target1": _decimal(payload.get("target1")),
        "target2": _decimal(payload.get("target2")),
        "realized_pnl": _decimal(payload.get("realized_pnl")),
        "unrealized_pnl": _decimal(payload.get("unrealized_pnl")),
        "protection_status": str(payload.get("protection_status") or "UNKNOWN"),
        "opened_at": payload.get("opened_at") or now,
        "closed_at": payload.get("closed_at"),
        "provenance": event.provenance,
        "metadata": payload,
    }
    obj, _ = IndexPaperPosition.objects.update_or_create(
        position_id=event.position_id, defaults=defaults
    )
    return obj


def _order(
    event: IndexPaperEvent, payload: Dict[str, Any], owner=None
) -> Optional[IndexPaperOrder]:
    if not event.order_id:
        return None
    defaults = {
        "owner": owner,
        "event": event,
        "symbol": event.symbol,
        "side": event.side,
        "order_type": str(payload.get("order_type") or ""),
        "status": event.status or str(payload.get("order_status") or ""),
        "quantity": _decimal(payload.get("quantity")),
        "filled_quantity": _decimal(payload.get("filled_quantity")),
        "remaining_quantity": _decimal(payload.get("remaining_quantity")),
        "price": _decimal(payload.get("price")),
        "trigger_price": _decimal(payload.get("trigger_price")),
        "reason": str(payload.get("reason") or "")[:255],
        "executed_at": payload.get("executed_at") or event.timestamp_utc,
        "provenance": event.provenance,
        "metadata": payload,
    }
    obj, _ = IndexPaperOrder.objects.update_or_create(
        order_id=event.order_id, defaults=defaults
    )
    return obj


def _trade(
    event: IndexPaperEvent, payload: Dict[str, Any], owner=None
) -> Optional[IndexPaperTrade]:
    trade_id = str(payload.get("trade_id") or event.event_id)
    quantity = _decimal(payload.get("quantity"))
    entry = _decimal(payload.get("entry_price"))
    exit_price = _decimal(payload.get("exit_price"))
    pnl = _decimal(payload.get("realized_pnl"))
    if quantity is None or entry is None or exit_price is None or pnl is None:
        return None
    position = None
    if event.position_id:
        position = IndexPaperPosition.objects.filter(
            position_id=event.position_id, owner=owner
        ).first()
    obj, _ = IndexPaperTrade.objects.update_or_create(
        trade_id=trade_id,
        defaults={
            "owner": owner,
            "position": position,
            "symbol": event.symbol,
            "side": event.side,
            "quantity": quantity,
            "entry_price": entry,
            "exit_price": exit_price,
            "realized_pnl": pnl,
            "exit_reason": str(payload.get("exit_reason") or "")[:255],
            "opened_at": payload.get("opened_at"),
            "closed_at": payload.get("closed_at") or event.timestamp_utc,
            "provenance": event.provenance,
            "metadata": payload,
        },
    )
    if position is not None:
        position.status = "CLOSED"
        position.closed_at = payload.get("closed_at") or event.timestamp_utc
        position.realized_pnl = pnl
        position.remaining_quantity = 0
        position.save(
            update_fields=["status", "closed_at", "realized_pnl", "remaining_quantity", "updated_at"]
        )
    return obj


def apply_event(raw: Dict[str, Any], owner=None) -> bool:
    event_id = str(raw.get("event_id") or "").strip()
    event_type = str(raw.get("event_type") or "").strip()
    if not event_id or not event_type:
        raise ValueError("event_id and event_type are required")
    if IndexPaperEvent.objects.filter(event_id=event_id).exists():
        return False
    owner = owner if owner is not None else _configured_owner()
    stamp = _timestamp(raw.get("timestamp_utc"))
    trading_date = _date(raw.get("trading_date"), stamp)
    provenance = str(raw.get("provenance") or "paper_simulated")
    if provenance not in ("paper_simulated", "manual_operator_close"):
        provenance = "paper_simulated"
    payload = raw.get("payload") if isinstance(raw.get("payload"), dict) else {}
    with transaction.atomic():
        event = IndexPaperEvent.objects.create(
            owner=owner,
            event_id=event_id[:64],
            event_type=event_type[:64],
            symbol=str(raw.get("symbol") or "")[:100],
            side=str(raw.get("side") or "")[:8],
            status=str(raw.get("status") or "")[:32],
            timestamp_utc=stamp,
            trading_date=trading_date,
            order_id=str(raw.get("order_id") or "")[:100],
            position_id=str(raw.get("position_id") or "")[:100],
            provenance=provenance,
            payload=raw,
        )
        _order(event, payload, owner)
        _position(event, payload, stamp, owner)
        if event_type in ("TRADE_CLOSED", "PAPER_TRADE_CLOSED", "MANUAL_CLOSE"):
            _trade(event, payload, owner)
        if event_type in (
            "SIGNAL",
            "ENTRY_FILLED",
            "SL_UPDATED",
            "EXIT_PENDING",
            "EXIT_FILLED",
            "TRADE_CLOSED",
            "ERROR",
            "RECOVERY",
            "MANUAL_CLOSE_COMPLETED",
        ) and getattr(settings, "INDEX_PAPER_NOTIFICATIONS_ENABLED", False):
            from apps.notifications.outbox import enqueue_notification

            transaction.on_commit(
                lambda: enqueue_notification(
                    event_type=f"index_paper.{event_type.lower()}",
                    title=f"Index-avg PAPER: {event_type.replace('_', ' ').title()}",
                    body=str(
                        payload.get("message")
                        or payload.get("exit_reason")
                        or event.symbol
                        or event_type
                    ),
                    severity="WARN" if event_type in ("ERROR", "EXIT_PENDING") else "INFO",
                    dedupe_key=f"indexpaper:{event.event_id}",
                    payload={"event_id": event.event_id, "symbol": event.symbol},
                )
            )
    return True


def _quarantine(
    spool: Path, file_name: str, offset: int, raw_line: str, error: str, owner=None
) -> None:
    directory = spool / QUARANTINE_DIR
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / f"{file_name}.quarantine.jsonl"
    fd = os.open(str(path), os.O_CREAT | os.O_APPEND | os.O_WRONLY, 0o600)
    try:
        os.write(
            fd,
            (
                json.dumps(
                    {
                        "file": file_name,
                        "byte_offset": offset,
                        "error": error[:255],
                        "raw_line": raw_line[:MAX_RAW_LINE],
                    }
                )
                + "\n"
            ).encode("utf-8"),
        )
    finally:
        os.close(fd)
    IndexPaperQuarantine.objects.create(
        file_name=file_name,
        byte_offset=offset,
        raw_line=raw_line[:MAX_RAW_LINE],
        error=error[:255],
    )


def ingest_file(path: Path, spool: Path) -> Dict[str, Any]:
    owner = _configured_owner()
    if owner is None:
        raise IndexPaperOwnerMissing(
            "INDEX_PAPER_OWNER_EMAIL is not configured or does not match a user"
        )
    state, created = IndexPaperIngestionState.objects.get_or_create(
        file_name=path.name, defaults={"owner": owner}
    )
    if not created and owner is not None and state.owner_id != owner.pk:
        state.owner = owner
        state.save(update_fields=["owner", "updated_at"])
    size = path.stat().st_size
    if state.offset > size:
        state.offset = 0
        state.save(update_fields=["offset", "updated_at"])
    processed = 0
    duplicates = 0
    quarantined = 0
    with path.open("rb") as handle:
        handle.seek(state.offset)
        while True:
            offset = handle.tell()
            line = handle.readline()
            if not line or not line.endswith(b"\n"):
                break
            next_offset = offset + len(line)
            try:
                raw = json.loads(line.decode("utf-8"))
                if not isinstance(raw, dict):
                    raise ValueError("record is not an object")
                created = apply_event(raw, owner=owner)
            except Exception as exc:
                error = f"{type(exc).__name__}: {exc}"
                _quarantine(
                    spool,
                    path.name,
                    offset,
                    line.decode("utf-8", errors="replace"),
                    error,
                )
                with transaction.atomic():
                    state.offset = next_offset
                    state.events_quarantined += 1
                    state.last_error = error[:255]
                    state.health = "DEGRADED"
                    state.save()
                quarantined += 1
            else:
                with transaction.atomic():
                    state.offset = next_offset
                    state.events_processed += 1
                    state.last_success_at = timezone.now()
                    state.last_error = ""
                    state.health = "OK"
                    state.save()
                processed += int(created)
                duplicates += int(not created)
    state.file_size = size
    state.save(update_fields=["file_size", "updated_at"])
    return {
        "file": path.name,
        "processed": processed,
        "duplicates": duplicates,
        "quarantined": quarantined,
        "offset": state.offset,
        "size": size,
    }


def ingest_spool(spool: Optional[Path] = None) -> Dict[str, Any]:
    directory = Path(spool or settings.INDEX_PAPER_TELEMETRY_DIR)
    if not directory.is_dir():
        raise FileNotFoundError(f"index paper spool not found: {directory}")
    with ingest_lock(directory):
        results = [
            ingest_file(path, directory)
            for path in sorted(directory.glob(SPOOL_GLOB))
            if path.is_file()
        ]
    return {"spool": str(directory), "files": results}
