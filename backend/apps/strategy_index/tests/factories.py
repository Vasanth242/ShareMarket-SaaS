"""Test helpers for the Index-avg strategy (synthetic ticks only)."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from apps.marketdata.contracts import StreamEvent

IST = ZoneInfo("Asia/Kolkata")
DAY = date(2026, 11, 30)
SPOT_ID = "NSE:NIFTY 50"
CE_ID = "NFO:NIFTY24DEC24050CE"
PE_ID = "NFO:NIFTY24DEC24050PE"


def at(hour: int, minute: int, second: int = 0, day: date = DAY) -> datetime:
    return datetime(
        day.year, day.month, day.day, hour, minute, second, tzinfo=IST
    )


def make_event(
    instrument_id: str,
    ts: datetime,
    price,
    *,
    ask=None,
    bid=None,
    sequence: int | None = None,
    volume="1000",
) -> StreamEvent:
    return StreamEvent(
        instrument_id=instrument_id,
        timestamp=ts,
        last_price=Decimal(str(price)),
        volume=Decimal(str(volume)) if volume is not None else None,
        is_synthetic=True,
        best_bid=Decimal(str(bid)) if bid is not None else None,
        best_ask=Decimal(str(ask)) if ask is not None else None,
        sequence=sequence,
        source="test_replay",
    )


def ce(ts: datetime, price, *, ask=None, sequence=None) -> StreamEvent:
    return make_event(CE_ID, ts, price, ask=ask, sequence=sequence)


def pe(ts: datetime, price, *, ask=None, sequence=None) -> StreamEvent:
    return make_event(PE_ID, ts, price, ask=ask, sequence=sequence)
