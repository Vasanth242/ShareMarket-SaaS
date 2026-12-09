"""Versioned deterministic golden datasets for ST parity tests.

All data is SYNTHETIC and designed for deterministic behaviour checks. It is NOT real
market data. Each dataset is versioned and traceable to the phase that introduced it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from zoneinfo import ZoneInfo

from apps.marketdata.contracts import Timeframe

from .factories import make_candle

IST = ZoneInfo("Asia/Kolkata")
GOLDEN_VERSION = "1.0"
SOURCE = (
    "Synthetic fixtures designed for Phase 10 deterministic parity testing. "
    "Not real market data; no external API used."
)
DAY = date(2026, 1, 5)  # Monday


def _at(hour: int, minute: int) -> datetime:
    return datetime(DAY.year, DAY.month, DAY.day, hour, minute, tzinfo=IST)


@dataclass(frozen=True)
class GoldenScenario:
    dataset_id: str
    version: str
    source: str
    day: date
    at: datetime
    candles: tuple
    daily_st: dict
    config_overrides: dict
    trade_state: dict | None = None
    expected: dict = field(default_factory=dict)


def entry_immediate_scenario() -> GoldenScenario:
    candles = [
        make_candle(_at(9, h), open_="100.5", high="100.7", low="100.2", close="100.6")
        for h in range(15, 35, 5)
    ]
    candles.append(make_candle(_at(9, 35), open_="100.4", high="100.6", low="99.9", close="100.5"))
    candles.append(
        make_candle(_at(9, 40), open_="100.4", high="101.2", low="100.3", close="101.1", volume="2000")
    )
    return GoldenScenario(
        dataset_id="entry-immediate-01",
        version=GOLDEN_VERSION,
        source=SOURCE,
        day=DAY,
        at=_at(9, 45),
        candles=tuple(candles),
        daily_st={"NSE:DEMO-EQ": {"st_val": "100", "st_dir": -1, "source_date": "2026-01-02"}},
        config_overrides={"enable_fast_recovery": False},
        expected={"entry_action": "ENTRY", "side": "LONG", "order_status": "FILLED"},
    )


def exit_t1_t2_scenario() -> GoldenScenario:
    candles = [
        make_candle(
            _at(9, 55), open_="100.8", high="101.5", low="100.5", close="101.2",
            timeframe=Timeframe.MINUTE_1,
        ),
        make_candle(
            _at(9, 59), open_="101.5", high="102.5", low="101.0", close="102.2",
            timeframe=Timeframe.MINUTE_1,
        ),
    ]
    trade = {
        "side": "LONG",
        "qty": 50,
        "remaining_qty": 50,
        "entry": "100",
        "initial_sl": "99",
        "current_sl": "99",
        "target1": "101",
        "target2": "102",
        "partial_done": False,
        "entry_time": _at(9, 40).isoformat(),
        "entry_order_id": "golden-entry",
    }
    return GoldenScenario(
        dataset_id="exit-t1-t2-01",
        version=GOLDEN_VERSION,
        source=SOURCE,
        day=DAY,
        at=_at(10, 0),
        candles=tuple(candles),
        daily_st={},
        config_overrides={},
        trade_state=trade,
        expected={"exit_reasons": ["PARTIAL_T1_50PCT", "FINAL_TARGET_2PCT"], "closed": True},
    )


GOLDEN_DATASETS = {
    "entry-immediate-01": entry_immediate_scenario,
    "exit-t1-t2-01": exit_t1_t2_scenario,
}
