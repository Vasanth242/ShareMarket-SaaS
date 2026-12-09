"""Index-avg engine: deterministic, tick-driven, paper-only orchestration.

Consumes normalized platform tick events, uses platform market data and the central
order-intent/risk/paper-execution pipeline. It never imports or executes the original
strategy and never touches a broker, network or real market data.
"""
from __future__ import annotations

from datetime import date, datetime, time as dtime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from apps.audit.services import record as audit_record
from apps.execution import services as execution_services
from apps.execution.services import ExecutionError
from apps.instances import services as instance_services
from apps.marketdata.contracts import IST_TZ, StreamEvent, Timeframe
from apps.marketdata.errors import InvalidTickError
from apps.marketdata.registry import get_marketdata_registry
from apps.marketdata.ticks import event_key, normalize_tick_events
from apps.notifications.services import notify

from . import parity
from .config import DEFAULT_CONFIG

_IST = ZoneInfo(IST_TZ)
_RECENT_EVENT_LIMIT = 200


class StrategyError(ValueError):
    pass


def _d(value) -> Decimal:
    return Decimal(str(value))


def _time(config: dict, key: str) -> dtime:
    return datetime.strptime(config[key], "%H:%M").time()


def _cfg(config: dict) -> dict:
    merged = dict(DEFAULT_CONFIG)
    merged.update(config or {})
    return merged


def _new_state(trade_date: date | None = None) -> dict:
    return {
        "trade_date": trade_date.isoformat() if trade_date else "",
        "prepared": False,
        "prepare_error": "",
        "spot_instrument_id": "",
        "previous_session": "",
        "spot_close": "",
        "strike": "",
        "expiry": "",
        "contracts": {},
        "reference": "",
        "attempts": {"CE": 0, "PE": 0},
        "t1_hit_today": False,
        "simultaneous_skip": False,
        "entry_pending": False,
        "active_position": None,
        "completed": [],
        "last_tick_price": {},
        "last_tick_ts": {},
        "below_reference": {"CE": True, "PE": True},
        "signal_buffer": [],
        "last_event_ts": "",
        "recent_event_keys": [],
        "last_clock": "",
    }


class IndexAvgEngine:
    def __init__(self, *, instance, provider, state: dict, config: dict):
        self.instance = instance
        self.provider = provider
        self.state = state
        self.config = _cfg(config)
        self.actions: list[dict] = []
        self.errors: list[str] = []
        self._side_by_instrument: dict[str, str] = {}

    # --- helpers ---------------------------------------------------------
    def _log(self, action: str, **extra) -> None:
        payload = {"type": action}
        payload.update(extra)
        self.actions.append(payload)

    def _today(self) -> date | None:
        raw = self.state.get("trade_date")
        return date.fromisoformat(raw) if raw else None

    def _contracts(self) -> dict[str, dict]:
        return self.state.get("contracts") or {}

    def _contract(self, side: str) -> dict:
        return self._contracts()[side]

    def _side_for(self, instrument_id: str) -> str | None:
        if not self._side_by_instrument:
            self._side_by_instrument = {
                meta["instrument_id"]: side
                for side, meta in self._contracts().items()
            }
        return self._side_by_instrument.get(instrument_id)

    def _quote_ask(self, instrument_id: str) -> Decimal:
        try:
            quote = self.provider.get_quote(instrument_id)
        except Exception:
            return Decimal("0")
        if quote.best_ask is None:
            return Decimal("0")
        return _d(quote.best_ask)

    def _last_price(self, instrument_id: str) -> Decimal:
        side = self._side_for(instrument_id)
        if side and side in self.state["last_tick_price"]:
            return _d(self.state["last_tick_price"][side])
        try:
            return _d(self.provider.get_quote(instrument_id).last_price)
        except Exception:
            return Decimal("0")

    # --- day preparation -------------------------------------------------
    def _ensure_day(self, day: date) -> bool:
        current = self._today()
        if current is not None and day < current:
            return True
        if current == day:
            if not self.state.get("prepared"):
                self.prepare_day(day)
            return bool(self.state.get("prepared"))

        position = self.state.get("active_position")
        if position:
            instrument_id = position["instrument_id"]
            price = self._last_price(instrument_id)
            if price <= 0:
                self.errors.append("Date rollover with an open position and no price.")
                self._log("ERROR", reason="DATE_ROLLOVER_NO_PRICE")
                return False
            if not self._exit_position(
                reason="DATE_ROLLOVER", price=price, order_type="MARKET", intent_type="EXIT"
            ):
                return False

        fresh = _new_state(day)
        self.state.clear()
        self.state.update(fresh)
        self._side_by_instrument = {}
        self.prepare_day(day)
        return bool(self.state.get("prepared"))

    def prepare_day(self, day: date) -> None:
        try:
            spot_id = self.config["spot_instrument_id"]
            start = datetime.combine(day - timedelta(days=20), dtime(0, 0), tzinfo=_IST)
            end = datetime.combine(day, dtime(0, 0), tzinfo=_IST)
            spot_candles = self.provider.get_candles(
                spot_id, Timeframe.DAY, start, end
            )
            previous = [c for c in spot_candles if c.timestamp.date() < day]
            if not previous:
                raise ValueError("No prior-session spot daily candle found.")
            previous_candle = max(previous, key=lambda c: c.timestamp.date())
            previous_session = previous_candle.timestamp.date()
            spot_close = _d(previous_candle.close)

            strike = parity.round_up_strike(
                spot_close, int(self.config["strike_step"])
            )
            instruments = self.provider.list_instruments(
                exchange=self.config["option_exchange"]
            )
            contracts, expiry = parity.select_contracts(
                instruments,
                today=day,
                strike=strike,
                option_name=self.config["option_name"],
            )

            ranges: dict[str, tuple[Decimal, Decimal]] = {}
            range_start = datetime.combine(
                previous_session, dtime(0, 0), tzinfo=_IST
            )
            range_end = range_start + timedelta(days=1)
            for side, instrument in contracts.items():
                candles = self.provider.get_candles(
                    instrument.instrument_id,
                    Timeframe.DAY,
                    range_start,
                    range_end,
                )
                row = next(
                    (
                        c
                        for c in candles
                        if c.timestamp.date() == previous_session
                    ),
                    None,
                )
                if row is None:
                    raise ValueError(
                        f"Missing previous-session daily candle for "
                        f"{instrument.instrument_id}; skipping day."
                    )
                high, low = _d(row.high), _d(row.low)
                if high <= 0 or low <= 0 or high < low:
                    raise ValueError(
                        f"Invalid previous-session range for {instrument.instrument_id}."
                    )
                ranges[side] = (high, low)

            reference = parity.option_reference(
                ranges["CE"][0], ranges["CE"][1], ranges["PE"][0], ranges["PE"][1]
            )
            if reference <= 0:
                raise ValueError("Option reference must be positive.")

            meta = {}
            by_side = {}
            for side, instrument in contracts.items():
                record = {
                    "instrument_id": instrument.instrument_id,
                    "trading_symbol": instrument.trading_symbol,
                    "side": side,
                    "expiry": instrument.expiry.isoformat() if instrument.expiry else "",
                    "strike": str(instrument.strike),
                    "lot_size": int(instrument.lot_size or 0),
                    "tick_size": str(instrument.tick_size),
                }
                meta[side] = record
                by_side[side] = record

            self.state.update(
                {
                    "prepared": True,
                    "prepare_error": "",
                    "spot_instrument_id": spot_id,
                    "previous_session": previous_session.isoformat(),
                    "spot_close": str(spot_close),
                    "strike": str(strike),
                    "expiry": expiry.isoformat(),
                    "contracts": meta,
                    "reference": str(reference),
                }
            )
            self._side_by_instrument = {
                record["instrument_id"]: side for side, record in by_side.items()
            }
            self._log(
                "READY",
                strike=str(strike),
                expiry=expiry.isoformat(),
                reference=str(reference),
                ce=meta["CE"]["instrument_id"],
                pe=meta["PE"]["instrument_id"],
            )
            audit_record(
                event="index.ready",
                actor=self.instance.user,
                user=self.instance.user,
                resource_type="StrategyInstance",
                resource_id=str(self.instance.pk),
                metadata={
                    "strike": str(strike),
                    "expiry": expiry.isoformat(),
                    "reference": str(reference),
                },
            )
            notify(
                event_type="index.ready",
                title=f"Index-avg ready: strike {strike}",
                body=f"Expiry {expiry} reference {reference} (paper, synthetic data)",
                severity="INFO",
                user=self.instance.user,
                metadata={"instance_id": str(self.instance.pk)},
            )
        except Exception as exc:
            self.state["prepared"] = False
            self.state["prepare_error"] = str(exc)[:255]
            self.errors.append(f"Day preparation failed: {exc}")
            self._log("DAY_SKIPPED", reason=str(exc))
            audit_record(
                event="index.day_skipped",
                actor=self.instance.user,
                user=self.instance.user,
                resource_type="StrategyInstance",
                resource_id=str(self.instance.pk),
                outcome="SKIPPED",
                reason=str(exc),
            )

    def _is_blocked(self) -> bool:
        return bool(
            self.state.get("active_position")
            or self.state.get("entry_pending")
            or self.state.get("t1_hit_today")
            or self.state.get("simultaneous_skip")
        )

    # --- tick handling ---------------------------------------------------
    def _on_tick(self, event: StreamEvent) -> bool:
        side = self._side_for(event.instrument_id)
        if side is None:
            self._log("IGNORED_UNKNOWN", instrument=event.instrument_id)
            return False

        price = _d(event.last_price)
        previous = self.state["last_tick_price"].get(side)
        self.state["last_tick_price"][side] = str(price)
        self.state["last_tick_ts"][side] = event.timestamp.isoformat()

        reference = _d(self.state["reference"])
        if price < reference:
            self.state["below_reference"][side] = True
        else:
            start = _time(self.config, "entry_start_time")
            cutoff = _time(self.config, "entry_cutoff_time")
            if (
                parity.in_entry_window(event.timestamp, start, cutoff)
                and not self._is_blocked()
                and int(self.state["attempts"][side])
                < int(self.config["max_attempts_per_side"])
            ):
                kind = parity.signal_kind(
                    previous, reference, price, bool(self.state["below_reference"][side])
                )
                if kind is not None:
                    self.state["below_reference"][side] = False
                    self.state["signal_buffer"].append(
                        {
                            "side": side,
                            "event_ts": event.timestamp.isoformat(),
                            "last_price": str(price),
                            "ask": (
                                str(_d(event.best_ask))
                                if event.best_ask is not None
                                else ""
                            ),
                            "kind": kind,
                        }
                    )
                    self._log(
                        "SIGNAL",
                        side=side,
                        instrument=event.instrument_id,
                        kind=kind,
                        price=str(price),
                    )

        position = self.state.get("active_position")
        if position and position.get("instrument_id") == event.instrument_id:
            self._manage_position(price, event.timestamp)
        return True

    def _decide_expired(self, now: datetime, *, force: bool) -> bool:
        window = timedelta(milliseconds=int(self.config["simultaneous_window_ms"]))
        while self.state["signal_buffer"]:
            first_ts = datetime.fromisoformat(
                self.state["signal_buffer"][0]["event_ts"]
            )
            if not force and now < first_ts + window:
                break
            window_end = first_ts + window
            group = [
                sig
                for sig in self.state["signal_buffer"]
                if datetime.fromisoformat(sig["event_ts"]) <= window_end
            ]
            self.state["signal_buffer"] = self.state["signal_buffer"][len(group) :]
            sides = {sig["side"] for sig in group}
            if len(sides) > 1:
                self.state["simultaneous_skip"] = True
                self.state["signal_buffer"] = []
                self._log("SIMULTANEOUS_SKIP", sides=sorted(sides))
                audit_record(
                    event="index.simultaneous_skip",
                    actor=self.instance.user,
                    user=self.instance.user,
                    resource_type="StrategyInstance",
                    resource_id=str(self.instance.pk),
                    metadata={"sides": sorted(sides)},
                )
                notify(
                    event_type="index.simultaneous_skip",
                    title="Index-avg day skipped: simultaneous CE/PE signals",
                    severity="WARN",
                    user=self.instance.user,
                    metadata={"instance_id": str(self.instance.pk)},
                )
                return True

            sig = group[0]
            side = sig["side"]
            if self._is_blocked() or int(self.state["attempts"][side]) >= int(
                self.config["max_attempts_per_side"]
            ):
                self._log("SIGNAL_SKIPPED", side=side, reason="BLOCKED")
                continue

            contract = self._contract(side)
            cap = parity.entry_cap(
                _d(self.state["reference"]), self.config["entry_cap_multiplier"]
            )
            ask = _d(sig["ask"]) if sig.get("ask") else Decimal("0")
            if ask <= 0:
                ask = self._quote_ask(contract["instrument_id"])
            if ask <= 0:
                self._log("ENTRY_SKIPPED", side=side, reason="NO_ASK")
                continue
            if ask > cap:
                self._log(
                    "ENTRY_REJECTED",
                    side=side,
                    reason="ASK_ABOVE_CAP",
                    ask=str(ask),
                    cap=str(cap),
                )
                audit_record(
                    event="index.entry_rejected",
                    actor=self.instance.user,
                    user=self.instance.user,
                    resource_type="StrategyInstance",
                    resource_id=str(self.instance.pk),
                    outcome="REJECTED",
                    reason="ASK_ABOVE_CAP",
                    metadata={"ask": str(ask), "cap": str(cap)},
                )
                continue
            if self._enter(side, contract, cap, sig):
                return True
        return False

    def _enter(self, side: str, contract: dict, cap: Decimal, signal: dict) -> bool:
        self.state["entry_pending"] = True
        signal_ts = datetime.fromisoformat(signal["event_ts"])
        signal_ms = int(signal_ts.timestamp() * 1000)
        try:
            for attempt in range(int(self.config["max_reprices"]) + 1):
                ask = (
                    _d(signal["ask"])
                    if attempt == 0 and signal.get("ask")
                    else self._quote_ask(contract["instrument_id"])
                )
                if ask <= 0:
                    self._log(
                        "REPRICE",
                        side=side,
                        attempt=attempt + 1,
                        reason="NO_ASK",
                    )
                    continue
                if ask > cap:
                    self._log(
                        "ENTRY_REJECTED",
                        side=side,
                        reason="ASK_ABOVE_CAP",
                        ask=str(ask),
                        cap=str(cap),
                    )
                    return False
                tick = _d(contract["tick_size"] or self.config["tick_size_fallback"])
                limit = parity.round_to_tick(ask, tick)
                quantity = int(contract["lot_size"]) * int(self.config["lots_per_entry"])
                if quantity <= 0:
                    self._log("ENTRY_REJECTED", side=side, reason="INVALID_QUANTITY")
                    return False
                key = (
                    f"idx:{self.instance.pk}:{contract['instrument_id']}:ENTRY:"
                    f"{self.state['trade_date']}:{signal_ms}:{attempt}"
                )
                try:
                    intent = execution_services.create_intent(
                        user=self.instance.user,
                        instance=self.instance,
                        strategy_slug=self.instance.strategy.slug,
                        instrument_id=contract["instrument_id"],
                        side="BUY",
                        quantity=Decimal(quantity),
                        order_type="LIMIT",
                        intent_type="ENTRY",
                        price=limit,
                        execution_mode=self.instance.execution_mode,
                        idempotency_key=key,
                    )
                    order = execution_services.execute_intent(
                        intent, fill_model="immediate_full", fill_price=limit
                    )
                except ExecutionError as exc:
                    self._log(
                        "REJECTED",
                        side=side,
                        code=exc.code,
                        reason=str(exc),
                    )
                    return False

                entry_price = _d(order.price) if order.price is not None else limit
                self.state["attempts"][side] = int(self.state["attempts"][side]) + 1
                self.state["active_position"] = {
                    "side": side,
                    "instrument_id": contract["instrument_id"],
                    "trading_symbol": contract["trading_symbol"],
                    "quantity": quantity,
                    "entry_order_id": str(order.pk),
                    "entry_price": str(entry_price),
                    "entry_time": signal["event_ts"],
                    "stop_price": str(
                        parity.initial_stop(
                            entry_price, self.config["initial_sl_points"]
                        )
                    ),
                    "t1_hit": False,
                    "last_trail_level": None,
                }
                self.state["signal_buffer"] = []
                audit_record(
                    event="index.entry",
                    actor=self.instance.user,
                    user=self.instance.user,
                    resource_type="StrategyInstance",
                    resource_id=str(self.instance.pk),
                    metadata={
                        "instrument": contract["instrument_id"],
                        "side": side,
                        "qty": quantity,
                        "price": str(entry_price),
                    },
                )
                notify(
                    event_type="index.entry",
                    title=f"Index-avg paper entry {side} {contract['trading_symbol']}",
                    body=f"Entry {entry_price} qty {quantity} (synthetic tick replay)",
                    severity="SUCCESS",
                    user=self.instance.user,
                    metadata={"instance_id": str(self.instance.pk)},
                )
                self._log(
                    "ENTRY",
                    side=side,
                    instrument=contract["instrument_id"],
                    price=str(entry_price),
                    qty=quantity,
                    ask=str(ask),
                )
                return True
            self._log("ENTRY_TIMEOUT", side=side, reason="NO_VALID_ASK")
            return False
        finally:
            self.state["entry_pending"] = False

    # --- position management --------------------------------------------
    def _manage_position(self, price: Decimal, timestamp: datetime) -> None:
        position = self.state.get("active_position")
        if not position:
            return
        entry = _d(position["entry_price"])
        stop = _d(position["stop_price"])
        gain = price - entry

        if gain >= _d(self.config["t1_points"]) and not position.get("t1_hit"):
            position["t1_hit"] = True
            position["stop_price"] = str(entry)
            self.state["t1_hit_today"] = True
            stop = entry
            self._log("T1", side=position["side"], price=str(price), new_stop=str(stop))
            audit_record(
                event="index.t1",
                actor=self.instance.user,
                user=self.instance.user,
                resource_type="StrategyInstance",
                resource_id=str(self.instance.pk),
                metadata={"instrument": position["instrument_id"], "stop": str(stop)},
            )
            notify(
                event_type="index.t1",
                title=f"Index-avg T1 hit {position['trading_symbol']}",
                body=f"Stop moved to entry {stop}",
                severity="INFO",
                user=self.instance.user,
                metadata={"instance_id": str(self.instance.pk)},
            )

        desired = parity.trailing_stop(
            entry,
            gain,
            self.config["trail_start_points"],
            self.config["trail_step_points"],
        )
        level = parity.trailing_level(
            gain, self.config["trail_start_points"], self.config["trail_step_points"]
        )
        if desired is not None and level is not None:
            last = position.get("last_trail_level")
            if (last is None or level > int(last)) and desired > stop:
                position["stop_price"] = str(desired)
                position["last_trail_level"] = level
                stop = desired
                self._log(
                    "TRAILING",
                    side=position["side"],
                    price=str(price),
                    new_stop=str(stop),
                    level=level,
                )
                audit_record(
                    event="index.trailing",
                    actor=self.instance.user,
                    user=self.instance.user,
                    resource_type="StrategyInstance",
                    resource_id=str(self.instance.pk),
                    metadata={
                        "instrument": position["instrument_id"],
                        "stop": str(stop),
                        "level": level,
                    },
                )
                notify(
                    event_type="index.trailing",
                    title=f"Index-avg trailing stop {position['trading_symbol']}",
                    body=f"New stop {stop}",
                    severity="INFO",
                    user=self.instance.user,
                    metadata={"instance_id": str(self.instance.pk)},
                )

        if price <= stop:
            self._exit_position(
                reason="TRAILING_STOP",
                price=stop,
                order_type="SL",
                intent_type="STOP_LOSS",
            )

    def _exit_position(
        self,
        *,
        reason: str,
        price: Decimal,
        order_type: str,
        intent_type: str,
    ) -> bool:
        position = self.state.get("active_position")
        if not position:
            return True
        if price <= 0:
            self._log("EXIT_REJECTED", reason=reason, code="INVALID_PRICE")
            return False
        key = (
            f"idx:{self.instance.pk}:{position['instrument_id']}:{intent_type}:"
            f"{reason}:{position['entry_order_id']}"
        )
        trigger = price if order_type == "SL" else None
        try:
            intent = execution_services.create_intent(
                user=self.instance.user,
                instance=self.instance,
                strategy_slug=self.instance.strategy.slug,
                instrument_id=position["instrument_id"],
                side="SELL",
                quantity=Decimal(int(position["quantity"])),
                order_type=order_type,
                intent_type=intent_type,
                price=price,
                trigger_price=trigger,
                execution_mode=self.instance.execution_mode,
                idempotency_key=key,
            )
            order = execution_services.execute_intent(
                intent, fill_model="immediate_full", fill_price=price
            )
        except ExecutionError as exc:
            self._log(
                "EXIT_REJECTED",
                reason=reason,
                code=exc.code,
                detail=str(exc),
            )
            return False

        completed = {
            "instrument_id": position["instrument_id"],
            "side": position["side"],
            "quantity": int(position["quantity"]),
            "entry_price": position["entry_price"],
            "exit_price": str(_d(order.price) if order.price is not None else price),
            "reason": reason,
            "entry_order_id": position["entry_order_id"],
            "exit_order_id": str(order.pk),
        }
        self.state["completed"].append(completed)
        self.state["active_position"] = None
        event = "index.forced_exit" if reason.startswith("FORCED_EXIT") else "index.exit"
        self._log(
            "EXIT",
            side=position["side"],
            instrument=position["instrument_id"],
            reason=reason,
            price=completed["exit_price"],
        )
        audit_record(
            event=event,
            actor=self.instance.user,
            user=self.instance.user,
            resource_type="StrategyInstance",
            resource_id=str(self.instance.pk),
            metadata=completed,
        )
        notify(
            event_type=event,
            title=f"Index-avg exit {reason} {position['trading_symbol']}",
            body=f"Exit {completed['exit_price']} qty {int(position['quantity'])}",
            severity="SUCCESS",
            user=self.instance.user,
            metadata={"instance_id": str(self.instance.pk)},
        )
        return True

    def _force_exit_if_due(self, clock: datetime) -> None:
        position = self.state.get("active_position")
        if not position:
            return
        if clock.date().isoformat() != self.state.get("trade_date"):
            return
        if parity.should_force_exit(clock, _time(self.config, "force_exit_time")):
            price = self._last_price(position["instrument_id"])
            if price > 0:
                self._exit_position(
                    reason="FORCED_EXIT_15:35_IST",
                    price=price,
                    order_type="MARKET",
                    intent_type="EXIT",
                )

    # --- run -------------------------------------------------------------
    def run(
        self,
        events: list[StreamEvent],
        *,
        clock: datetime | None = None,
        flush: bool = True,
    ) -> dict:
        if not events and clock is None:
            raise StrategyError("At least one tick event or a clock time is required.")
        normalized = normalize_tick_events(
            events,
            leg_key=lambda e: 0 if self._side_for(e.instrument_id) == "CE" else 1,
        )
        target_day = (
            normalized[0].timestamp.date() if normalized else clock.date()
        )
        if not self._ensure_day(target_day):
            return {"actions": self.actions, "errors": self.errors}

        for event in normalized:
            if event.timestamp.date() != target_day:
                if not self._ensure_day(event.timestamp.date()):
                    break
                target_day = event.timestamp.date()
            self._decide_expired(event.timestamp, force=False)

            key = event_key(event)
            last_raw = self.state.get("last_event_ts")
            last_ts = datetime.fromisoformat(last_raw) if last_raw else None
            if last_ts is not None and event.timestamp < last_ts:
                self._log(
                    "OUT_OF_ORDER_IGNORED",
                    instrument=event.instrument_id,
                    timestamp=event.timestamp.isoformat(),
                )
                continue
            if key in self.state.get("recent_event_keys", []):
                self._log(
                    "DUPLICATE_TICK_IGNORED",
                    instrument=event.instrument_id,
                    timestamp=event.timestamp.isoformat(),
                )
                continue

            known = self._on_tick(event)
            if known:
                self.state["last_event_ts"] = event.timestamp.isoformat()
                recent = self.state.setdefault("recent_event_keys", [])
                recent.append(key)
                if len(recent) > _RECENT_EVENT_LIMIT:
                    del recent[: len(recent) - _RECENT_EVENT_LIMIT]

        final_clock = clock or (
            datetime.fromisoformat(self.state["last_event_ts"])
            if self.state.get("last_event_ts")
            else normalized[-1].timestamp
        )
        if self.state.get("last_event_ts"):
            last_event = datetime.fromisoformat(self.state["last_event_ts"])
            if last_event > final_clock:
                final_clock = last_event
        self.state["last_clock"] = final_clock.isoformat()
        if final_clock.date() != self._today():
            if not self._ensure_day(final_clock.date()):
                return {"actions": self.actions, "errors": self.errors}
        if flush:
            self._decide_expired(
                final_clock
                + timedelta(milliseconds=int(self.config["simultaneous_window_ms"])),
                force=True,
            )
        self._force_exit_if_due(final_clock)
        return {"actions": self.actions, "errors": self.errors}


def run_batch(instance, events: list[StreamEvent], *, clock=None, flush: bool = True) -> dict:
    """Load state, run one deterministic tick replay, persist state (CAS)."""
    if instance.execution_mode != "PAPER":
        raise StrategyError("Live execution is not available.")
    if instance.plugin_id != "index-avg":
        raise StrategyError("Not an Index-avg strategy instance.")
    if instance.status != instance.Status.RUNNING:
        raise StrategyError("Instance must be RUNNING to replay ticks.")

    config = _cfg(instance.config)
    provider_id = config.get("marketdata_provider", "index_fixture")

    entry = instance_services.get_state(instance, "index", "engine")
    state = dict(entry.value) if entry else _new_state()
    version = entry.version if entry else 0

    try:
        provider = get_marketdata_registry().get(provider_id)
        engine = IndexAvgEngine(
            instance=instance, provider=provider, state=state, config=config
        )
        result = engine.run(events, clock=clock, flush=flush)
    except StrategyError:
        raise
    except InvalidTickError as exc:
        raise StrategyError(str(exc)) from exc
    except Exception as exc:
        instance_services.set_health(instance, "FAIL", f"replay error: {exc}"[:200])
        audit_record(
            event="index.step_error",
            actor=instance.user,
            user=instance.user,
            resource_type="StrategyInstance",
            resource_id=str(instance.pk),
            outcome="ERROR",
            reason=str(exc),
        )
        raise StrategyError(f"Index-avg replay failed: {exc}") from exc

    try:
        instance_services.set_state(
            instance, "index", "engine", engine.state, expected_version=version
        )
    except Exception as exc:
        instance_services.set_health(instance, "FAIL", "state persistence failed")
        raise StrategyError(f"State update failed: {exc}") from exc

    health = "OK" if not result["errors"] else "DEGRADED"
    instance_services.set_health(instance, health, "tick replay complete")
    return {"actions": result["actions"], "state": engine.state, "health": health}
