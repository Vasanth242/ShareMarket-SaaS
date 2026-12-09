"""Versioned deterministic golden tick datasets for Index-avg (synthetic only)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from .factories import at, ce, pe

GOLDEN_VERSION = "1.0"
SOURCE = (
    "Synthetic tick fixtures designed for Phase 11 deterministic parity. "
    "Not real market data; no broker or network used."
)


@dataclass(frozen=True)
class GoldenScenario:
    dataset_id: str
    version: str
    source: str
    events: tuple
    clock: datetime
    expected: dict
    remove_option: str | None = None


def opening_entry_scenario() -> GoldenScenario:
    return GoldenScenario(
        dataset_id="index-opening-entry-01",
        version=GOLDEN_VERSION,
        source=SOURCE,
        events=(ce(at(9, 16, 5), "171", ask="175", sequence=1),),
        clock=at(9, 16, 10),
        expected={"action": "ENTRY", "side": "CE", "price": "175"},
    )


def simultaneous_skip_scenario() -> GoldenScenario:
    return GoldenScenario(
        dataset_id="index-simultaneous-skip-01",
        version=GOLDEN_VERSION,
        source=SOURCE,
        events=(
            ce(at(9, 16, 0), "171", ask="175", sequence=1),
            pe(at(9, 16, 0), "171", ask="166", sequence=2),
        ),
        clock=at(9, 16, 1),
        expected={"action": "SIMULTANEOUS_SKIP", "skip": True},
    )


def trailing_exit_scenario() -> GoldenScenario:
    return GoldenScenario(
        dataset_id="index-trailing-exit-01",
        version=GOLDEN_VERSION,
        source=SOURCE,
        events=(
            ce(at(9, 16, 5), "171", ask="175", sequence=1),
            ce(at(9, 20, 0), "200", sequence=2),
            ce(at(9, 30, 0), "220", sequence=3),
            ce(at(9, 40, 0), "240", sequence=4),
            ce(at(9, 50, 0), "210", sequence=5),
        ),
        clock=at(9, 50, 1),
        expected={
            "action": "EXIT",
            "reason": "TRAILING_STOP",
            "price": "215",
            "t1": True,
        },
    )


def missing_option_day_scenario() -> GoldenScenario:
    return GoldenScenario(
        dataset_id="index-missing-option-day-01",
        version=GOLDEN_VERSION,
        source=SOURCE,
        events=(ce(at(9, 16, 5), "171", ask="175"),),
        clock=at(9, 16, 10),
        expected={"action": "DAY_SKIPPED", "prepared": False},
        remove_option="PE",
    )


GOLDEN_DATASETS = {
    "index-opening-entry-01": opening_entry_scenario,
    "index-simultaneous-skip-01": simultaneous_skip_scenario,
    "index-trailing-exit-01": trailing_exit_scenario,
    "index-missing-option-day-01": missing_option_day_scenario,
}
