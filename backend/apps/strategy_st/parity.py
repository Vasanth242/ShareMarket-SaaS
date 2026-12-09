"""Pure strategy calculations extracted/reimplemented from STdailytouchzerodha.

References (original source):
  - scanner_FNO_reclaim_live-1min.py: calculate_atr, compute_supertrend,
    candle_body_pct, close_location_pct, candle_range_pct, avg_previous_volume,
    create_live_trade_from_setup (targets/risk), calculate_broker_margin_quantity.
  - order_manager.py: _calculate_sl_limit_prices_decimal, _round_to_tick.

These functions are platform-owned parity implementations. The original modules are
NOT imported at runtime.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR


def calculate_atr(
    highs: list[Decimal],
    lows: list[Decimal],
    closes: list[Decimal],
    period: int = 10,
) -> list[Decimal | None]:
    """Wilder ATR (alpha = 1/period), seeded at bar period-1 (matches original)."""
    n = len(closes)
    atr: list[Decimal | None] = [None] * n
    if n < period:
        return atr
    trs: list[Decimal] = []
    for i in range(n):
        if i == 0:
            trs.append(highs[i] - lows[i])
        else:
            prev_close = closes[i - 1]
            trs.append(
                max(
                    highs[i] - lows[i],
                    abs(highs[i] - prev_close),
                    abs(lows[i] - prev_close),
                )
            )
    seed = sum(trs[:period], Decimal("0")) / Decimal(period)
    atr[period - 1] = seed
    alpha = Decimal(1) / Decimal(period)
    for i in range(period, n):
        atr[i] = atr[i - 1] + alpha * (trs[i] - atr[i - 1])  # type: ignore[operator]
    return atr


def compute_supertrend(
    highs: list[Decimal],
    lows: list[Decimal],
    closes: list[Decimal],
    period: int = 10,
    multiplier: Decimal | float = Decimal("3.0"),
) -> dict:
    """SuperTrend matching the original direction/band-carry logic.

    direction: 1 = downtrend band (price below upper), -1 = uptrend band.
    """
    multiplier = Decimal(str(multiplier))
    n = len(closes)
    atr = calculate_atr(highs, lows, closes, period)
    st: list[Decimal | None] = [None] * n
    direction: list[int | None] = [None] * n
    upper: list[Decimal | None] = [None] * n
    lower: list[Decimal | None] = [None] * n

    first_valid = next((i for i, a in enumerate(atr) if a is not None), None)
    if first_valid is None:
        return {"atr": atr, "st": st, "direction": direction, "upper": upper, "lower": lower}

    final_upper: list[Decimal | None] = [None] * n
    final_lower: list[Decimal | None] = [None] * n

    for i in range(n):
        if atr[i] is None:
            continue
        hl2 = (highs[i] + lows[i]) / Decimal(2)
        basic_upper = hl2 + multiplier * atr[i]
        basic_lower = hl2 - multiplier * atr[i]
        if i == 0 or final_upper[i - 1] is None or final_lower[i - 1] is None:
            final_upper[i] = basic_upper
            final_lower[i] = basic_lower
            continue
        prev_fu = final_upper[i - 1]
        prev_fl = final_lower[i - 1]
        prev_close = closes[i - 1]
        final_upper[i] = (
            basic_upper
            if basic_upper < prev_fu or prev_close > prev_fu
            else prev_fu
        )
        final_lower[i] = (
            basic_lower
            if basic_lower > prev_fl or prev_close < prev_fl
            else prev_fl
        )

    for i in range(first_valid, n):
        if final_upper[i] is None or final_lower[i] is None:
            continue
        if i == 0 or st[i - 1] is None:
            if closes[i] <= final_upper[i]:
                st[i] = final_upper[i]
                direction[i] = 1
            else:
                st[i] = final_lower[i]
                direction[i] = -1
            continue
        prev_st = st[i - 1]
        if final_upper[i - 1] is not None and prev_st == final_upper[i - 1]:
            if closes[i] <= final_upper[i]:
                st[i] = final_upper[i]
                direction[i] = 1
            else:
                st[i] = final_lower[i]
                direction[i] = -1
        else:
            if closes[i] >= final_lower[i]:
                st[i] = final_lower[i]
                direction[i] = -1
            else:
                st[i] = final_upper[i]
                direction[i] = 1

    return {
        "atr": atr,
        "st": st,
        "direction": direction,
        "upper": final_upper,
        "lower": final_lower,
    }


def candle_body_pct(open_: Decimal, high: Decimal, low: Decimal, close: Decimal) -> Decimal:
    rng = high - low
    if rng <= 0:
        return Decimal("0")
    return abs(close - open_) / rng


def close_location_pct(high: Decimal, low: Decimal, close: Decimal) -> Decimal:
    rng = high - low
    if rng <= 0:
        return Decimal("0.5")
    return (close - low) / rng


def candle_range_pct(high: Decimal, low: Decimal, close: Decimal) -> Decimal:
    if close <= 0:
        return Decimal("999")
    return (high - low) / close * Decimal("100")


def avg_previous_volume(volumes: list[Decimal], lookback: int) -> Decimal:
    if not volumes or lookback <= 0:
        return Decimal("0")
    window = volumes[-lookback:]
    if not window:
        return Decimal("0")
    return sum(window, Decimal("0")) / Decimal(len(window))


def round_to_tick(price: Decimal, tick: Decimal, rounding: str) -> Decimal:
    if rounding not in (ROUND_FLOOR, ROUND_CEILING):
        raise ValueError(f"Unsupported rounding: {rounding!r}")
    units = (price / tick).to_integral_value(rounding=rounding)
    return units * tick


def sl_limit_prices(
    side: str,
    strategy_sl: Decimal,
    tick: Decimal,
    cushion: Decimal = Decimal("0.001"),
) -> tuple[Decimal, Decimal]:
    """Return (limit, trigger) exactly as order_manager._calculate_sl_limit_prices_decimal."""
    if side not in ("LONG", "SHORT"):
        raise ValueError(f"Invalid side: {side!r}")
    if strategy_sl <= 0:
        raise ValueError("strategy_sl must be positive")
    if tick <= 0:
        raise ValueError("tick must be positive")
    if cushion < 0 or cushion >= 1:
        raise ValueError("cushion out of range")
    if side == "LONG":
        trigger = round_to_tick(strategy_sl, tick, ROUND_FLOOR)
        limit = round_to_tick(strategy_sl * (Decimal(1) - cushion), tick, ROUND_FLOOR)
        if trigger > strategy_sl or limit > trigger:
            raise ValueError("LONG SL invariants violated")
    else:
        trigger = round_to_tick(strategy_sl, tick, ROUND_CEILING)
        limit = round_to_tick(strategy_sl * (Decimal(1) + cushion), tick, ROUND_CEILING)
        if trigger < strategy_sl or limit < trigger:
            raise ValueError("SHORT SL invariants violated")
    return limit, trigger


def entry_targets(
    side: str,
    entry: Decimal,
    partial_pct: Decimal,
    final_pct: Decimal,
) -> tuple[Decimal, Decimal]:
    if side == "LONG":
        return (
            entry * (Decimal(1) + partial_pct / Decimal(100)),
            entry * (Decimal(1) + final_pct / Decimal(100)),
        )
    return (
        entry * (Decimal(1) - partial_pct / Decimal(100)),
        entry * (Decimal(1) - final_pct / Decimal(100)),
    )


def stop_from_candle(side: str, high: Decimal, low: Decimal, sl_buffer_pct: Decimal) -> Decimal:
    factor = sl_buffer_pct / Decimal(100)
    if side == "LONG":
        return low * (Decimal(1) - factor)
    return high * (Decimal(1) + factor)


def risk_pct(entry: Decimal, stop: Decimal) -> Decimal:
    if entry <= 0:
        return Decimal("999")
    return abs(entry - stop) / entry * Decimal(100)


def margin_sized_even_quantity(
    price: Decimal,
    margin_budget: Decimal,
    leverage: Decimal,
    max_quantity: int | None = None,
) -> int | None:
    """Paper approximation of broker MIS margin sizing.

    The original queries broker `order_margins`. Paper mode cannot; we assume a
    fixed leverage and derive the largest even quantity whose estimated margin
    (price*qty/leverage) fits the budget. Documented as an approximation.
    """
    if price <= 0 or margin_budget <= 0 or leverage <= 0:
        return None
    max_qty = int((margin_budget * leverage) / price)
    qty = max_qty - (max_qty % 2)
    if max_quantity is not None:
        qty = min(qty, max_quantity - (max_quantity % 2))
    if qty < 2:
        return None
    return qty
