"""Pure Index-avg math. No Django, broker, network or original-module imports."""
from __future__ import annotations

from datetime import date, datetime, time as dtime
from decimal import Decimal, ROUND_CEILING

from apps.marketdata.contracts import Instrument, InstrumentType, OptionType


class InstrumentSelectionError(ValueError):
    """Raised when the NIFTY option pair cannot be selected unambiguously."""


def round_up_strike(price, step: int = 50) -> Decimal:
    """Round spot close UP to the nearest strike step (original ROUND_CEILING)."""
    step_d = Decimal(str(step))
    return (Decimal(str(price)) / step_d).to_integral_value(
        rounding=ROUND_CEILING
    ) * step_d


def round_to_tick(price, tick) -> Decimal:
    """Tick-round exactly like the original: divide, quantize to integer, multiply."""
    tick_d = Decimal(str(tick))
    if tick_d <= 0:
        raise ValueError("tick must be positive.")
    return (Decimal(str(price)) / tick_d).quantize(Decimal("1")) * tick_d


def option_reference(ce_high, ce_low, pe_high, pe_low) -> Decimal:
    highest = max(Decimal(str(ce_high)), Decimal(str(pe_high)))
    lowest = min(Decimal(str(ce_low)), Decimal(str(pe_low)))
    return (highest + lowest) / Decimal("2")


def entry_cap(reference, multiplier) -> Decimal:
    return Decimal(str(reference)) * Decimal(str(multiplier))


def initial_stop(entry, points) -> Decimal:
    return Decimal(str(entry)) - Decimal(str(points))


def trailing_stop(entry, gain, start_points, step_points) -> Decimal | None:
    gain_d = Decimal(str(gain))
    start_d = Decimal(str(start_points))
    step_d = Decimal(str(step_points))
    if gain_d < start_d:
        return None
    level = int((gain_d - start_d) // step_d)
    return Decimal(str(entry)) + step_d * Decimal(level + 1)


def trailing_level(gain, start_points, step_points) -> int | None:
    gain_d = Decimal(str(gain))
    start_d = Decimal(str(start_points))
    if gain_d < start_d:
        return None
    return int((gain_d - start_d) // Decimal(str(step_points)))


def in_entry_window(ts: datetime, start: dtime, cutoff: dtime) -> bool:
    return start <= ts.time() <= cutoff


def should_force_exit(ts: datetime, force_time: dtime) -> bool:
    return ts.time() >= force_time


def signal_kind(prev, reference, price, below_reference: bool) -> str | None:
    if prev is None:
        return "OPENING"
    ref = Decimal(str(reference))
    if Decimal(str(prev)) < ref <= Decimal(str(price)) and below_reference:
        return "CROSS"
    return None


def select_contracts(
    instruments: list[Instrument],
    *,
    today: date,
    strike,
    option_name: str = "NIFTY",
) -> tuple[dict[str, Instrument], date]:
    """Select the nearest-expiry CE/PE pair at the exact strike.

    Requires exactly one CE and one PE at the nearest expiry. Never falls back to
    an older expiry.
    """
    strike_d = Decimal(str(strike))
    candidates: list[Instrument] = []
    for instrument in instruments:
        if instrument.instrument_type != InstrumentType.OPTION:
            continue
        if instrument.name != option_name:
            continue
        if instrument.option_type not in (OptionType.CE, OptionType.PE):
            continue
        if instrument.expiry is None or instrument.strike is None:
            continue
        if instrument.expiry < today:
            continue
        if instrument.strike != strike_d:
            continue
        candidates.append(instrument)
    if not candidates:
        raise InstrumentSelectionError(
            f"No eligible {option_name} CE/PE contracts for strike {strike} on {today}."
        )
    nearest_expiry = min(i.expiry for i in candidates if i.expiry is not None)
    selected: dict[str, Instrument] = {}
    for side in (OptionType.CE, OptionType.PE):
        rows = [
            i
            for i in candidates
            if i.expiry == nearest_expiry and i.option_type == side
        ]
        if len(rows) != 1:
            raise InstrumentSelectionError(
                f"Expected exactly one {side.value} contract at {strike}, "
                f"expiry {nearest_expiry}; found {len(rows)}."
            )
        selected[side.value] = rows[0]
    return selected, nearest_expiry
