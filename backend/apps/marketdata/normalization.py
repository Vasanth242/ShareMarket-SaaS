"""Candle normalization, validation, ordering and timezone handling."""
from __future__ import annotations

from dataclasses import replace
from datetime import datetime
from zoneinfo import ZoneInfo

from .contracts import IST_TZ, Candle
from .errors import InvalidCandleError


def normalize_candles(candles: list[Candle]) -> list[Candle]:
    """Validate, timezone-normalize (IST), de-duplicate (keep first) and sort."""
    seen: dict[datetime, Candle] = {}
    for candle in candles:
        candle.validate()
        ts = candle.timestamp.astimezone(ZoneInfo(IST_TZ))
        normalized = replace(candle, timestamp=ts)
        seen.setdefault(ts, normalized)
    return sorted(seen.values(), key=lambda c: c.timestamp)


def ensure_aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=ZoneInfo(IST_TZ))
    return value


def validate_range(start: datetime, end: datetime) -> None:
    if end <= start:
        raise InvalidCandleError("Candle range end must be after start.")
