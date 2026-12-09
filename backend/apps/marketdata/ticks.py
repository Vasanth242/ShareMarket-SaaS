"""Normalized tick-event validation, ordering and de-duplication.

Ticks are replayable platform data: no broker SDK, no websocket and no wall-clock
dependence. Events are ordered by event timestamp, then optional sequence, then
an optional leg-order key supplied by the strategy.
"""
from __future__ import annotations

from datetime import datetime
from decimal import Decimal, InvalidOperation
from typing import Callable, Iterable, Sequence
from zoneinfo import ZoneInfo

from .contracts import IST_TZ, StreamEvent
from .errors import InvalidTickError
from .normalization import ensure_aware

_IST = ZoneInfo(IST_TZ)


def _decimal(value) -> Decimal | None:
    try:
        dec = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None
    return dec if dec.is_finite() else None


def validate_tick_event(event: StreamEvent) -> list[str]:
    errors: list[str] = []
    if not event.instrument_id or not str(event.instrument_id).strip():
        errors.append("instrument_id is required.")
    if not isinstance(event.timestamp, datetime):
        errors.append("timestamp must be a datetime.")
    price = _decimal(event.last_price)
    if price is None or price <= 0:
        errors.append("last_price must be a positive decimal.")
    bid = _decimal(event.best_bid) if event.best_bid is not None else None
    ask = _decimal(event.best_ask) if event.best_ask is not None else None
    if bid is not None and bid <= 0:
        errors.append("best_bid must be positive when provided.")
    if ask is not None and ask <= 0:
        errors.append("best_ask must be positive when provided.")
    if bid is not None and ask is not None and ask < bid:
        errors.append("best_ask cannot be below best_bid.")
    if event.sequence is not None and int(event.sequence) < 0:
        errors.append("sequence must be non-negative.")
    return errors


def event_key(event: StreamEvent) -> str:
    ts = ensure_aware(event.timestamp).astimezone(_IST).isoformat()
    return "|".join(
        [
            str(event.instrument_id),
            ts,
            str(event.sequence if event.sequence is not None else ""),
            str(event.last_price),
            str(event.best_ask if event.best_ask is not None else ""),
        ]
    )


def normalize_tick_events(
    events: Iterable[StreamEvent],
    *,
    leg_key: Callable[[StreamEvent], int] | None = None,
) -> list[StreamEvent]:
    """Validate, normalize to IST, de-duplicate and sort tick events.

    Raises ``InvalidTickError`` with the first offending event index. Callers that
    want per-event rejection handling should call ``validate_tick_event`` first.
    """
    normalized: list[StreamEvent] = []
    seen: set[str] = set()
    for index, event in enumerate(events):
        errors = validate_tick_event(event)
        if errors:
            raise InvalidTickError(f"Event {index}: " + "; ".join(errors))
        ts = ensure_aware(event.timestamp).astimezone(_IST)
        normalized_event = StreamEvent(
            instrument_id=event.instrument_id,
            timestamp=ts,
            last_price=event.last_price,
            volume=event.volume,
            is_synthetic=event.is_synthetic,
            best_bid=event.best_bid,
            best_ask=event.best_ask,
            sequence=event.sequence,
            source=event.source,
        )
        key = event_key(normalized_event)
        if key in seen:
            continue
        seen.add(key)
        normalized.append(normalized_event)

    normalized.sort(
        key=lambda e: (
            e.timestamp,
            e.sequence if e.sequence is not None else 0,
            leg_key(e) if leg_key is not None else 0,
            e.instrument_id,
        )
    )
    return normalized
