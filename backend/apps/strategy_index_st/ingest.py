"""Durable, idempotent ingestion of Index-ST JSONL telemetry.

The runtime commits each event to its own SQLite database before exporting.
This bridge acknowledges a line only by advancing the byte offset, so a crash
cannot skip an accepted record. Malformed records are quarantined and skipped.
"""
from __future__ import annotations

import json
import os
import time
from contextlib import contextmanager
from datetime import date, datetime, timezone as dt_timezone
from pathlib import Path
from typing import Any, Dict, Optional

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone

from .models import IndexSTEvent, IndexSTIngestionState, IndexSTQuarantine

SPOOL_GLOB = "*.jsonl"
QUARANTINE_DIR = "quarantine"
LOCK_NAME = ".ingest.lock"
MAX_RAW_LINE = 4000


class IndexSTLocked(RuntimeError):
    pass


class IndexSTOwnerMissing(RuntimeError):
    pass


_EVENT_TYPES = {
    "SIGNAL": "SIGNAL",
    "BREAKOUT_TRIGGER": "BREAKOUT",
    "ENTRY": "ENTRY",
    "BUY": "ENTRY",
    "MARK": "SIGNAL",
    "SETUP": "SIGNAL",
    "REPLACED": "SIGNAL",
    "EXTEND": "SIGNAL",
    "READY": "SIGNAL",
    "TRAIL": "TRAIL",
    "WAIT": "EXIT_PENDING",
    "GAP": "GAP",
    "RESTORED": "RESTORED",
    "CLOSE": "TRADE_CLOSED",
    "CANCEL": "SETUP_CANCELLED",
    "RETRY_ELIGIBLE": "RETRY_ELIGIBLE",
    "TARGET_1": "TARGET_1",
    "TARGET_2": "TARGET_2",
    "TARGET_3": "TARGET_3",
    "PARTIAL_EXIT": "PARTIAL_EXIT",
    "EXIT_PENDING": "EXIT_PENDING",
    "EXIT": "TRADE_CLOSED",
    "TRADE_CLOSED": "TRADE_CLOSED",
    "RECOVERY_WARNING": "RECOVERY_WARNING",
    "RECOVERY_ERROR": "RECOVERY_ERROR",
    "MARKET_DATA_ERROR": "MARKET_DATA_ERROR",
    "SIGNAL_ERROR": "MARKET_DATA_ERROR",
    "SERVICE_FAILURE": "STRATEGY_SERVICE_FAILURE",
    "SERVICE_STARTED": "SERVICE_STARTED",
    "SERVICE_STOPPED": "SERVICE_STOPPED",
    "CANCELLED": "SETUP_CANCELLED",
}
_ERROR_EVENTS = {
    "RECOVERY_ERROR",
    "MARKET_DATA_ERROR",
    "STRATEGY_SERVICE_FAILURE",
}
_WARN_EVENTS = {
    "RECOVERY_WARNING",
    "EXIT_PENDING",
    "SETUP_CANCELLED",
    "GAP",
    "WAIT",
}
_SUCCESS_EVENTS = {
    "ENTRY",
    "TARGET_1",
    "TARGET_2",
    "TARGET_3",
    "TRADE_CLOSED",
    "RESTORED",
}


def _configured_owner():
    email = str(getattr(settings, "INDEX_ST_OWNER_EMAIL", "") or "").strip()
    if not email:
        return None
    User = get_user_model()
    return User.objects.filter(email__iexact=email).first() or User.objects.filter(
        username__iexact=email
    ).first()


def _timestamp(value: Any) -> datetime:
    parsed = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=dt_timezone.utc)
    return parsed.astimezone(dt_timezone.utc)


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
            raise IndexSTLocked("Index-ST spool is locked")
    try:
        os.write(fd, str(os.getpid()).encode("ascii"))
        yield
    finally:
        os.close(fd)
        try:
            path.unlink()
        except OSError:
            pass


def _normalise(event_type: str) -> str:
    return _EVENT_TYPES.get(event_type.strip().upper(), event_type.strip().upper()[:64])


def _severity(event_type: str) -> str:
    if event_type in _ERROR_EVENTS:
        return "ERROR"
    if event_type in _WARN_EVENTS:
        return "WARN"
    if event_type in _SUCCESS_EVENTS:
        return "SUCCESS"
    return "INFO"


def apply_event(raw: Dict[str, Any], owner=None) -> bool:
    event_id = str(raw.get("event_id") or "").strip()
    source_type = str(raw.get("event_type") or "").strip()
    if not event_id or not source_type:
        raise ValueError("event_id and event_type are required")
    if IndexSTEvent.objects.filter(event_id=event_id).exists():
        return False
    event_type = _normalise(source_type)
    stamp = _timestamp(raw.get("timestamp_utc") or raw.get("timestamp_ist"))
    payload = raw.get("payload") if isinstance(raw.get("payload"), dict) else {}
    message = str(payload.get("message") or raw.get("message") or "")
    index_name = str(raw.get("index_name") or "")[:64]
    trade_id = str(raw.get("trade_id") or "")[:120]
    owner = owner if owner is not None else _configured_owner()
    if getattr(settings, "INDEX_ST_NOTIFICATIONS_ENABLED", False) and owner is None:
        raise IndexSTOwnerMissing(
            "INDEX_ST_OWNER_EMAIL is not configured or does not match a user"
        )

    with transaction.atomic():
        event = IndexSTEvent.objects.create(
            owner=owner,
            event_id=event_id[:64],
            event_type=event_type,
            index_name=index_name,
            trade_id=trade_id,
            timestamp_utc=stamp,
            trading_date=stamp.date(),
            message=message,
            payload=raw,
        )
        if getattr(settings, "INDEX_ST_NOTIFICATIONS_ENABLED", False):
            from apps.notifications.outbox import enqueue_notification

            metadata = {
                "event_id": event.event_id,
                "strategy_slug": "index-st-paper",
                "strategy_name": "Index-ST",
                "trading_mode": "PAPER",
                "index_name": index_name,
                "trade_id": trade_id,
                "source_event_type": source_type,
            }
            transaction.on_commit(
                lambda: enqueue_notification(
                    event_type=f"index_st.{event_type.lower()}",
                    title=f"Index-ST PAPER: {event_type.replace('_', ' ').title()}",
                    body=message[:1000] or index_name or event_type,
                    severity=_severity(event_type),
                    dedupe_key=f"indexst:{event.event_id}",
                    payload={"event_id": event.event_id, "index_name": index_name},
                    user=owner,
                    metadata=metadata,
                    strategy_slug="index-st-paper",
                    strategy_name="Index-ST",
                    trading_mode="PAPER",
                )
            )
    return True


def ingest_v34_event(raw: Dict[str, Any], owner=None) -> bool:
    """Import one read-only V3.4 M11 event into the existing IndexSTEvent store.

    The deterministic id is ``v34:<day>:<seq>``. The original V3.4 payload is
    retained, with source metadata under ``_v34``. Notifications remain gated by
    ``INDEX_ST_NOTIFICATIONS_ENABLED``.
    """
    day = str(raw.get("day") or "").strip()
    seq = raw.get("seq")
    if not day or seq is None:
        raise ValueError("V3.4 event requires day and seq")
    event_id = f"v34:{day}:{seq}"[:64]
    if IndexSTEvent.objects.filter(event_id=event_id).exists():
        return False
    source_kind = str(raw.get("kind") or "").strip().upper()
    event_type = str(raw.get("event_type") or "").strip().upper()
    if not event_type:
        event_type = _normalise(source_kind)
    stamp = _timestamp(raw.get("timestamp_utc") or raw.get("timestamp"))
    try:
        trading_date = date.fromisoformat(day[:10])
    except ValueError:
        trading_date = stamp.date()
    original_payload = raw.get("payload")
    if not isinstance(original_payload, dict):
        raise ValueError("V3.4 payload must be a JSON object")
    payload = dict(original_payload)
    name = str(raw.get("name") or "")[:64]
    symbol = str(original_payload.get("symbol") or "")
    message = str(
        original_payload.get("msg")
        or original_payload.get("message")
        or f"{source_kind} {name} {symbol}".strip()
    )
    owner = owner if owner is not None else _configured_owner()
    if getattr(settings, "INDEX_ST_NOTIFICATIONS_ENABLED", False) and owner is None:
        raise IndexSTOwnerMissing(
            "INDEX_ST_OWNER_EMAIL is not configured or does not match a user"
        )

    with transaction.atomic():
        event = IndexSTEvent.objects.create(
            owner=owner,
            event_id=event_id,
            event_type=event_type[:64],
            index_name=name,
            trade_id=str(original_payload.get("trade_id") or "")[:120],
            timestamp_utc=stamp,
            trading_date=trading_date,
            message=message,
            payload=payload,
        )
        if getattr(settings, "INDEX_ST_NOTIFICATIONS_ENABLED", False):
            from apps.notifications.outbox import enqueue_notification

            metadata = {
                "event_id": event.event_id,
                "strategy_slug": "index-st-paper",
                "strategy_name": "Index-ST",
                "trading_mode": "PAPER",
                "runtime_version": "V3.4",
                "source": "v34",
                "day": day,
                "seq": seq,
                "index_name": name,
                "model": str(raw.get("model") or ""),
                "kind": source_kind,
                "symbol": symbol,
            }
            transaction.on_commit(
                lambda: enqueue_notification(
                    event_type=f"index_st.{event_type.lower()}",
                    title=(
                        f"Index-ST V3.4 PAPER: "
                        f"{event_type.replace('_', ' ').title()}"
                    ),
                    body=message[:1000] or name or event_type,
                    severity=_severity(event_type),
                    dedupe_key=f"indexst:{event.event_id}",
                    payload={
                        "event_id": event.event_id,
                        "index_name": name,
                        "symbol": symbol,
                    },
                    user=owner,
                    metadata=metadata,
                    strategy_slug="index-st-paper",
                    strategy_name="Index-ST",
                    trading_mode="PAPER",
                )
            )
    return True


def _quarantine(
    spool: Path, file_name: str, offset: int, raw_line: str, error: str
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
    IndexSTQuarantine.objects.create(
        file_name=file_name,
        byte_offset=offset,
        raw_line=raw_line[:MAX_RAW_LINE],
        error=error[:255],
    )


def ingest_file(path: Path, spool: Path) -> Dict[str, Any]:
    state, _ = IndexSTIngestionState.objects.get_or_create(file_name=path.name)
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
                created = apply_event(raw)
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
                    state.health = IndexSTIngestionState.Health.DEGRADED
                    state.save()
                quarantined += 1
            else:
                with transaction.atomic():
                    state.offset = next_offset
                    state.events_processed += 1
                    state.last_success_at = timezone.now()
                    state.last_error = ""
                    state.health = IndexSTIngestionState.Health.OK
                    state.save()
                processed += int(created)
                duplicates += int(not created)
    state.file_size = size
    state.save(update_fields=["file_size", "updated_at"])
    return {
        "file": path.name,
        "offset": state.offset,
        "size": size,
        "processed": processed,
        "duplicates": duplicates,
        "quarantined": quarantined,
    }


def ingest_spool(spool: Optional[Path] = None) -> Dict[str, Any]:
    directory = Path(spool or getattr(settings, "INDEX_ST_TELEMETRY_DIR", ""))
    if not directory.is_dir():
        raise FileNotFoundError(f"Index-ST telemetry spool not found: {directory}")
    if getattr(settings, "INDEX_ST_NOTIFICATIONS_ENABLED", False):
        if _configured_owner() is None:
            raise IndexSTOwnerMissing(
                "INDEX_ST_OWNER_EMAIL is not configured or does not match a user"
            )
    with ingest_lock(directory):
        results = [
            ingest_file(path, directory)
            for path in sorted(directory.glob("*.jsonl"))
            if path.is_file()
        ]
    return {"spool": str(directory), "files": results}
