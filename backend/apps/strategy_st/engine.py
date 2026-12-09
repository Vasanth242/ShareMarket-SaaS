"""ST Daily Touch engine: deterministic, paper-only orchestration.

Uses platform market data, execution (order intents → risk → paper fill), instance
state, audit and notifications. It never touches a broker, network or live data.
The original modules are not imported; parity math lives in ``parity.py``.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any

from apps.audit.services import record as audit_record
from apps.execution import services as execution_services
from apps.execution.services import ExecutionError
from apps.instances import services as instance_services
from apps.marketdata.contracts import Candle, Timeframe
from apps.marketdata.registry import get_marketdata_registry
from apps.notifications.services import notify

from . import parity
from .config import DEFAULT_CONFIG


class StrategyError(ValueError):
    pass


def _d(value) -> Decimal:
    return Decimal(str(value))


def _time(config: dict, key: str, default: str):
    return datetime.strptime(config.get(key, default), "%H:%M").time()


def _cfg(config: dict) -> dict:
    merged = dict(DEFAULT_CONFIG)
    merged.update(config or {})
    return merged


def _new_state(trade_date: date | None = None) -> dict:
    return {
        "trade_date": trade_date.isoformat() if trade_date else "",
        "daily_st": {},
        "waiting_reclaim": {},
        "waiting_breakout": {},
        "live_trades": {},
        "completed": [],
        "last_processed_5m": {},
        "last_managed_1m": {},
        "entry_locks": {},
    }


class StDailyTouchEngine:
    def __init__(self, *, instance, provider, at: datetime, state: dict, config: dict):
        self.instance = instance
        self.provider = provider
        self.at = at
        self.state = state
        self.config = _cfg(config)
        self.actions: list[dict] = []
        self.errors: list[str] = []

    # --- helpers ---------------------------------------------------------
    def _log(self, action: str, instrument: str, **extra) -> None:
        payload = {"type": action, "instrument": instrument}
        payload.update(extra)
        self.actions.append(payload)

    def _completed(self, candles: list[Candle], minutes: int) -> list[Candle]:
        delta = timedelta(minutes=minutes)
        return [c for c in candles if c.timestamp + delta <= self.at]

    # --- daily context ---------------------------------------------------
    def refresh_daily_st(self) -> None:
        period = int(self.config["st_period"])
        mult = _d(self.config["st_multiplier"])
        today = self.at.date()
        for instrument in self.config["instruments"]:
            cached = self.state["daily_st"].get(instrument)
            if cached:
                continue
            candles = self.provider.get_candles(
                instrument, Timeframe.DAY, self.at - timedelta(days=400), self.at
            )
            previous = [c for c in candles if c.timestamp.date() < today]
            if len(previous) < period + 20:
                continue
            result = parity.compute_supertrend(
                [c.high for c in previous],
                [c.low for c in previous],
                [c.close for c in previous],
                period,
                mult,
            )
            st_val = result["st"][-1]
            direction = result["direction"][-1]
            if st_val is None or direction is None:
                continue
            self.state["daily_st"][instrument] = {
                "st_val": str(st_val),
                "st_dir": int(direction),
                "source_date": previous[-1].timestamp.date().isoformat(),
            }

    # --- watchlist -------------------------------------------------------
    def scan_watchlist(self) -> None:
        start = _time(self.config, "watchlist_start", "09:30")
        end = _time(self.config, "watchlist_end", "14:30")
        if not (start <= self.at.time() < end):
            return
        instruments = self.config["instruments"]
        for instrument in instruments:
            if (
                instrument in self.state["waiting_reclaim"]
                or instrument in self.state["waiting_breakout"]
                or instrument in self.state["live_trades"]
                or instrument in self.state["completed"]
            ):
                continue
            st = self.state["daily_st"].get(instrument)
            if not st:
                continue
            candles = self.provider.get_candles(
                instrument, Timeframe.MINUTE_5, self.at - timedelta(days=7), self.at
            )
            closed = self._completed(candles, 5)
            closed = [c for c in closed if start <= c.timestamp.time() < end]
            last_raw = self.state["last_processed_5m"].get(instrument)
            last_ts = datetime.fromisoformat(last_raw) if last_raw else None
            new = [c for c in closed if last_ts is None or c.timestamp > last_ts]
            st_val = _d(st["st_val"])
            st_dir = int(st["st_dir"])
            for candle in new:
                self.state["last_processed_5m"][instrument] = candle.timestamp.isoformat()
                if st_dir == -1 and candle.low <= st_val:
                    side, touch = "LONG", candle.low
                elif st_dir == 1 and candle.high >= st_val:
                    side, touch = "SHORT", candle.high
                else:
                    continue
                self.state["waiting_reclaim"][instrument] = {
                    "side": side,
                    "daily_st": str(st_val),
                    "armed_time": candle.timestamp.isoformat(),
                    "touch_time": candle.timestamp.isoformat(),
                    "touch_price": str(touch),
                }
                self._log("WATCHLIST", instrument, side=side, touch_price=str(touch))
                break

    # --- entry -----------------------------------------------------------
    def _open_trade(
        self,
        instrument: str,
        side: str,
        entry: Decimal,
        stop: Decimal,
        entry_ts: datetime | None = None,
    ) -> bool:
        risk = parity.risk_pct(entry, stop)
        if risk > _d(self.config["max_risk_pct"]):
            self._log("SKIPPED", instrument, reason="RISK_FILTER", risk_pct=str(risk))
            return False
        if instrument in self.state["entry_locks"]:
            self._log("SKIPPED", instrument, reason="DAILY_ENTRY_LOCK")
            return False
        qty = parity.margin_sized_even_quantity(
            entry,
            _d(self.config["margin_budget"]),
            _d(self.config["assumed_leverage"]),
        )
        if qty is None:
            self._log("SKIPPED", instrument, reason="MARGIN_SIZING")
            return False
        order_side = "BUY" if side == "LONG" else "SELL"
        # One entry per symbol per trading day (mirrors the original daily entry lock);
        # a stable key also makes crash/replay idempotent.
        key = f"st:{self.instance.pk}:{instrument}:ENTRY:{self.at.date().isoformat()}"
        try:
            intent = execution_services.create_intent(
                user=self.instance.user,
                instance=self.instance,
                strategy_slug=self.instance.strategy.slug,
                instrument_id=instrument,
                side=order_side,
                quantity=Decimal(qty),
                order_type="MARKET",
                intent_type="ENTRY",
                price=entry,
                execution_mode=self.instance.execution_mode,
                idempotency_key=key,
            )
            order = execution_services.execute_intent(
                intent, fill_model="immediate_full", fill_price=entry
            )
        except ExecutionError as exc:
            self._log("REJECTED", instrument, code=exc.code, reason=str(exc))
            return False
        actual_entry = _d(order.price) if order.price is not None else entry
        target1, target2 = parity.entry_targets(
            side,
            actual_entry,
            _d(self.config["partial_book_pct"]),
            _d(self.config["final_target_pct"]),
        )
        self.state["live_trades"][instrument] = {
            "side": side,
            "qty": int(order.quantity),
            "remaining_qty": int(order.filled_quantity),
            "entry": str(actual_entry),
            "initial_sl": str(stop),
            "current_sl": str(stop),
            "target1": str(target1),
            "target2": str(target2),
            "partial_done": False,
            "entry_time": (entry_ts or self.at).isoformat(),
            "entry_order_id": str(order.pk),
        }
        self.state["entry_locks"][instrument] = self.at.date().isoformat()
        audit_record(
            event="st.entry",
            actor=self.instance.user,
            user=self.instance.user,
            resource_type="StrategyInstance",
            resource_id=str(self.instance.pk),
            metadata={"instrument": instrument, "side": side, "qty": qty},
        )
        notify(
            event_type="st.entry",
            title=f"ST entry {side} {instrument}",
            body=f"Paper entry {actual_entry} qty {qty}",
            severity="SUCCESS",
            user=self.instance.user,
            metadata={"instance_id": str(self.instance.pk)},
        )
        self._log("ENTRY", instrument, side=side, price=str(actual_entry), qty=qty)
        return True

    def _exit(
        self,
        instrument: str,
        trade: dict,
        qty: int,
        price: Decimal,
        reason: str,
        intent_type: str,
    ) -> bool:
        if qty <= 0:
            return False
        order_side = "SELL" if trade["side"] == "LONG" else "BUY"
        # Stable per-trade key: a retried/restarted exit reuses the same intent/order.
        key = (
            f"st:{self.instance.pk}:{instrument}:{intent_type}:{reason}:"
            f"{trade.get('entry_order_id', 'na')}"
        )
        try:
            intent = execution_services.create_intent(
                user=self.instance.user,
                instance=self.instance,
                strategy_slug=self.instance.strategy.slug,
                instrument_id=instrument,
                side=order_side,
                quantity=Decimal(qty),
                order_type="MARKET",
                intent_type=intent_type,
                price=price,
                execution_mode=self.instance.execution_mode,
                idempotency_key=key,
            )
            order = execution_services.execute_intent(
                intent, fill_model="immediate_full", fill_price=price
            )
        except ExecutionError as exc:
            self._log("EXIT_REJECTED", instrument, reason=reason, code=exc.code)
            return False
        filled = int(order.filled_quantity)
        trade["remaining_qty"] = max(0, int(trade["remaining_qty"]) - filled)
        audit_record(
            event="st.exit",
            actor=self.instance.user,
            user=self.instance.user,
            resource_type="StrategyInstance",
            resource_id=str(self.instance.pk),
            metadata={"instrument": instrument, "reason": reason, "qty": filled},
        )
        self._log("EXIT", instrument, reason=reason, price=str(price), qty=filled)
        return True

    # --- reclaim ---------------------------------------------------------
    def process_reclaim(self) -> None:
        min_entry = _time(self.config, "min_entry_time", "09:35")
        cutoff = _time(self.config, "entry_cutoff_time", "14:30")
        immediate_time = _time(self.config, "last_immediate_reclaim_time", "12:00")
        for instrument in list(self.state["waiting_reclaim"].keys()):
            setup = self.state["waiting_reclaim"][instrument]
            touch_ts = datetime.fromisoformat(setup["touch_time"])
            candles = self.provider.get_candles(
                instrument, Timeframe.MINUTE_5, self.at - timedelta(days=7), self.at
            )
            closed = self._completed(candles, 5)
            for idx, candle in enumerate(closed):
                if candle.timestamp <= touch_ts:
                    continue
                if candle.timestamp.time() < min_entry:
                    continue
                if candle.timestamp.time() >= cutoff:
                    break
                candles_after = int(
                    (candle.timestamp - touch_ts).total_seconds() // 300
                )
                if candles_after > int(self.config["max_reclaim_candles"]):
                    del self.state["waiting_reclaim"][instrument]
                    break
                # fast recovery
                if self._try_fast_recovery(instrument, setup, closed, idx):
                    del self.state["waiting_reclaim"][instrument]
                    break
                side = setup["side"]
                st_val = _d(setup["daily_st"])
                body = parity.candle_body_pct(candle.open, candle.high, candle.low, candle.close)
                rng = parity.candle_range_pct(candle.high, candle.low, candle.close)
                loc = parity.close_location_pct(candle.high, candle.low, candle.close)
                if body < _d(self.config["reclaim_body_pct"]):
                    continue
                if not (
                    _d(self.config["reclaim_min_range_pct"])
                    <= rng
                    <= _d(self.config["reclaim_max_range_pct"])
                ):
                    continue
                if side == "LONG":
                    if candle.close <= st_val or loc < _d(self.config["reclaim_close_location"]):
                        continue
                    stop = parity.stop_from_candle("LONG", candle.high, candle.low, _d(self.config["sl_buffer_pct"]))
                else:
                    if candle.close >= st_val or loc > (Decimal(1) - _d(self.config["reclaim_close_location"])):
                        continue
                    stop = parity.stop_from_candle("SHORT", candle.high, candle.low, _d(self.config["sl_buffer_pct"]))
                avg_vol = parity.avg_previous_volume(
                    [c.volume for c in closed[max(0, idx - int(self.config["breakout_volume_lookback"])) : idx]],
                    int(self.config["breakout_volume_lookback"]),
                )
                if self._try_immediate_entry(
                    instrument, setup, candle, body, loc, avg_vol, immediate_time
                ):
                    del self.state["waiting_reclaim"][instrument]
                    break
                self.state["waiting_breakout"][instrument] = {
                    "side": side,
                    "daily_st": setup["daily_st"],
                    "reclaim_time": candle.timestamp.isoformat(),
                    "reclaim_high": str(candle.high),
                    "reclaim_low": str(candle.low),
                    "eff_sl": str(stop),
                    "body_pct": str(body),
                    "reclaim_range_pct": str(rng),
                    "reclaim_close_location": str(loc),
                }
                del self.state["waiting_reclaim"][instrument]
                self._log("WAITING_BREAKOUT", instrument, side=side)
                break

    def _try_fast_recovery(self, instrument: str, setup: dict, closed: list[Candle], idx: int) -> bool:
        if not self.config["enable_fast_recovery"]:
            return False
        touch_ts = datetime.fromisoformat(setup["touch_time"])
        candle = closed[idx]
        candles_after = int((candle.timestamp - touch_ts).total_seconds() // 300)
        if candles_after < 1 or candles_after > int(self.config["fast_recovery_max_candles"]):
            return False
        if idx <= 0:
            return False
        prev = closed[idx - 1]
        side = setup["side"]
        st_val = _d(setup["daily_st"])
        body = parity.candle_body_pct(candle.open, candle.high, candle.low, candle.close)
        loc = parity.close_location_pct(candle.high, candle.low, candle.close)
        if body < _d(self.config["fast_recovery_body_pct"]):
            return False
        avg_vol = parity.avg_previous_volume(
            [c.volume for c in closed[max(0, idx - int(self.config["breakout_volume_lookback"])) : idx]],
            int(self.config["breakout_volume_lookback"]),
        )
        if avg_vol > 0 and candle.volume < _d(self.config["fast_recovery_volume_factor"]) * avg_vol:
            return False
        if side == "LONG":
            if candle.close <= st_val or loc < _d(self.config["fast_recovery_close_location"]):
                return False
            if candle.close <= prev.high:
                return False
            stop = parity.stop_from_candle("LONG", candle.high, candle.low, _d(self.config["sl_buffer_pct"]))
            return self._open_trade(instrument, "LONG", candle.close, stop, candle.timestamp)
        if candle.close >= st_val or loc > (Decimal(1) - _d(self.config["fast_recovery_close_location"])):
            return False
        if candle.close >= prev.low:
            return False
        stop = parity.stop_from_candle("SHORT", candle.high, candle.low, _d(self.config["sl_buffer_pct"]))
        return self._open_trade(instrument, "SHORT", candle.close, stop, candle.timestamp)

    def _try_immediate_entry(
        self,
        instrument: str,
        setup: dict,
        candle: Candle,
        body: Decimal,
        loc: Decimal,
        avg_vol: Decimal,
        immediate_time,
    ) -> bool:
        if not self.config["enable_immediate_reclaim"]:
            return False
        if candle.timestamp.time() > immediate_time:
            return False
        if body < _d(self.config["immediate_body_pct"]):
            return False
        side = setup["side"]
        if side == "LONG":
            if loc < _d(self.config["immediate_close_location"]):
                return False
        else:
            if loc > (Decimal(1) - _d(self.config["immediate_close_location"])):
                return False
        if avg_vol > 0 and candle.volume < _d(self.config["immediate_volume_factor"]) * avg_vol:
            return False
        stop = parity.stop_from_candle(side, candle.high, candle.low, _d(self.config["sl_buffer_pct"]))
        return self._open_trade(instrument, side, candle.close, stop, candle.timestamp)

    # --- breakout --------------------------------------------------------
    def process_breakout(self) -> None:
        min_entry = _time(self.config, "min_entry_time", "09:35")
        cutoff = _time(self.config, "entry_cutoff_time", "14:30")
        for instrument in list(self.state["waiting_breakout"].keys()):
            setup = self.state["waiting_breakout"][instrument]
            reclaim_ts = datetime.fromisoformat(setup["reclaim_time"])
            reclaim_close = reclaim_ts + timedelta(minutes=5)
            candles = self.provider.get_candles(
                instrument, Timeframe.MINUTE_1, self.at - timedelta(days=3), self.at
            )
            closed = self._completed(candles, 1)
            for idx, candle in enumerate(closed):
                if candle.timestamp < reclaim_close:
                    continue
                if not (min_entry <= candle.timestamp.time() < cutoff):
                    continue
                body = parity.candle_body_pct(candle.open, candle.high, candle.low, candle.close)
                if body < _d(self.config["breakout_body_pct"]):
                    continue
                avg_vol = parity.avg_previous_volume(
                    [c.volume for c in closed[max(0, idx - int(self.config["breakout_volume_lookback_1min"])) : idx]],
                    int(self.config["breakout_volume_lookback_1min"]),
                )
                if avg_vol > 0 and candle.volume < _d(self.config["breakout_volume_factor"]) * avg_vol:
                    continue
                side = setup["side"]
                eff_sl = _d(setup["eff_sl"])
                if side == "LONG":
                    if candle.low < eff_sl:
                        del self.state["waiting_breakout"][instrument]
                        self._log("INVALIDATED", instrument, side=side)
                        break
                    if candle.close <= _d(setup["reclaim_high"]):
                        continue
                    entry = _d(setup["reclaim_high"])
                else:
                    if candle.high > eff_sl:
                        del self.state["waiting_breakout"][instrument]
                        self._log("INVALIDATED", instrument, side=side)
                        break
                    if candle.close >= _d(setup["reclaim_low"]):
                        continue
                    entry = _d(setup["reclaim_low"])
                if self._open_trade(instrument, side, entry, eff_sl, candle.timestamp):
                    del self.state["waiting_breakout"][instrument]
                break

    # --- trade management ------------------------------------------------
    def manage_trades(self) -> None:
        for instrument in list(self.state["live_trades"].keys()):
            trade = self.state["live_trades"].get(instrument)
            if trade is None:
                continue
            candles = self.provider.get_candles(
                instrument, Timeframe.MINUTE_1, self.at - timedelta(days=3), self.at
            )
            closed = self._completed(candles, 1)
            last_raw = self.state["last_managed_1m"].get(instrument)
            last_ts = datetime.fromisoformat(last_raw) if last_raw else None
            entry_raw = trade.get("entry_time")
            entry_ts = datetime.fromisoformat(entry_raw) if entry_raw else None
            if last_ts is None:
                # Never manage candles before the actual entry.
                bars = [c for c in closed if entry_ts is None or c.timestamp >= entry_ts]
            else:
                bars = [c for c in closed if c.timestamp > last_ts]
            for candle in bars:
                outcome = self._manage_candle(instrument, trade, candle)
                # Only advance past a candle when it was fully handled. A failed exit is
                # retried on the next step against the same candle.
                if outcome != "failed":
                    self.state["last_managed_1m"][instrument] = candle.timestamp.isoformat()
                if outcome in ("closed", "failed"):
                    break

    def _partial_qty(self, trade: dict) -> int:
        qty = int(trade["qty"])
        partial = int(Decimal(qty) * _d(self.config["partial_book_qty"]))
        partial = max(1, partial)
        return min(partial, int(trade["remaining_qty"]))

    def _manage_candle(self, instrument: str, trade: dict, candle: Candle) -> str:
        eod = _time(self.config, "eod_exit_time", "15:10")
        side = trade["side"]
        entry = _d(trade["entry"])
        current_sl = _d(trade["current_sl"])
        target1 = _d(trade["target1"])
        target2 = _d(trade["target2"])
        partial_done = bool(trade.get("partial_done", False))

        def full_exit(price, reason: str, intent_type: str) -> str:
            if self._exit(
                instrument, trade, int(trade["remaining_qty"]), price, reason, intent_type
            ):
                self._close_trade(instrument)
                return "closed"
            return "failed"

        if side == "LONG":
            if not partial_done:
                if candle.low <= current_sl:
                    return full_exit(current_sl, "INITIAL_SL_FULL", "STOP_LOSS")
                if candle.high >= target1:
                    if self._exit(
                        instrument, trade, self._partial_qty(trade), target1,
                        "PARTIAL_T1_50PCT", "PARTIAL_EXIT",
                    ):
                        trade["partial_done"] = True
                        trade["current_sl"] = trade["entry"]
                    else:
                        return "failed"
            else:
                if candle.low <= entry:
                    return full_exit(entry, "COST_SL_REMAINING", "EXIT")
                if candle.high >= target2:
                    return full_exit(target2, "FINAL_TARGET_2PCT", "EXIT")
        else:
            if not partial_done:
                if candle.high >= current_sl:
                    return full_exit(current_sl, "INITIAL_SL_FULL", "STOP_LOSS")
                if candle.low <= target1:
                    if self._exit(
                        instrument, trade, self._partial_qty(trade), target1,
                        "PARTIAL_T1_50PCT", "PARTIAL_EXIT",
                    ):
                        trade["partial_done"] = True
                        trade["current_sl"] = trade["entry"]
                    else:
                        return "failed"
            else:
                if candle.high >= entry:
                    return full_exit(entry, "COST_SL_REMAINING", "EXIT")
                if candle.low <= target2:
                    return full_exit(target2, "FINAL_TARGET_2PCT", "EXIT")
        if candle.timestamp.time() >= eod:
            return full_exit(candle.close, "EOD", "EXIT")
        return "continue"

    def _close_trade(self, instrument: str) -> None:
        trade = self.state["live_trades"].pop(instrument, None)
        if trade is not None:
            if instrument not in self.state["completed"]:
                self.state["completed"].append(instrument)
            self.state["last_managed_1m"].pop(instrument, None)
            self._log("CLOSED", instrument, side=trade.get("side"))

    # --- run -------------------------------------------------------------
    def run(self) -> dict:
        if self.state["trade_date"] != self.at.date().isoformat():
            previous = self.state
            fresh = _new_state(self.at.date())
            # Never silently drop an active paper trade on a date rollover.
            fresh["live_trades"] = dict(previous.get("live_trades", {}))
            fresh["last_managed_1m"] = dict(previous.get("last_managed_1m", {}))
            self.state.clear()
            self.state.update(fresh)
        self.refresh_daily_st()
        self.scan_watchlist()
        self.process_reclaim()
        self.process_breakout()
        self.manage_trades()
        return {"actions": self.actions, "errors": self.errors}


def run_step(instance, at: datetime) -> dict:
    """Load state, run one deterministic paper cycle, persist state (CAS)."""
    if instance.execution_mode != "PAPER":
        raise StrategyError("Live execution is not available.")
    if instance.plugin_id != "st-daily-touch":
        raise StrategyError("Not an ST strategy instance.")
    if instance.status != instance.Status.RUNNING:
        raise StrategyError("Instance must be RUNNING to run a paper step.")

    config = _cfg(instance.config)
    provider_id = config.get("marketdata_provider", "fixture")

    entry = instance_services.get_state(instance, "st", "engine")
    state = dict(entry.value) if entry else _new_state()
    version = entry.version if entry else 0

    try:
        provider = get_marketdata_registry().get(provider_id)
        engine = StDailyTouchEngine(
            instance=instance, provider=provider, at=at, state=state, config=config
        )
        result = engine.run()
    except StrategyError:
        raise
    except Exception as exc:
        instance_services.set_health(instance, "FAIL", f"step error: {exc}"[:200])
        audit_record(
            event="st.step_error",
            actor=instance.user,
            user=instance.user,
            resource_type="StrategyInstance",
            resource_id=str(instance.pk),
            outcome="ERROR",
            reason=str(exc),
        )
        raise StrategyError(f"Strategy step failed: {exc}") from exc

    try:
        instance_services.set_state(
            instance, "st", "engine", engine.state, expected_version=version
        )
    except Exception as exc:  # state conflict -> surface, do not silently drop
        instance_services.set_health(instance, "FAIL", "state persistence failed")
        raise StrategyError(f"State update failed: {exc}") from exc

    health = "OK" if not result["errors"] else "DEGRADED"
    instance_services.set_health(instance, health, "paper step complete")
    return {
        "actions": result["actions"],
        "state": engine.state,
        "health": health,
    }
