"""Per-index paper-trading engine. No broker order-placement methods are used."""
from datetime import datetime, timedelta, time, date
from zoneinfo import ZoneInfo
import json
import uuid

import pandas as pd
from .indicators import add_supertrend

IST = ZoneInfo("Asia/Kolkata")


def now_ist():
    return datetime.now(IST)


def iso(value):
    stamp = pd.Timestamp(value)
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize(IST)
    else:
        stamp = stamp.tz_convert(IST)
    return stamp.isoformat()


def candle_key(value):
    return pd.Timestamp(value).tz_localize(IST) .strftime("%Y-%m-%d %H:%M") if pd.Timestamp(value).tzinfo is None else pd.Timestamp(value).tz_convert(IST).strftime("%Y-%m-%d %H:%M")


def _json_default(value):
    if isinstance(value, (datetime, date, pd.Timestamp)):
        return value.isoformat()
    if hasattr(value, "item"):
        return value.item()
    return str(value)


def _safe(value):
    return json.loads(json.dumps(value, default=_json_default))


def _dt(value):
    if not value:
        return None
    stamp = pd.Timestamp(value)
    if stamp.tzinfo is None:
        stamp = stamp.tz_localize(IST)
    else:
        stamp = stamp.tz_convert(IST)
    return stamp.to_pydatetime()


class IndexEngine:
    def __init__(self, name, cfg, kite, instruments, store, telegram, strategy):
        self.name, self.cfg, self.kite = name, cfg, kite
        self.instruments, self.store, self.telegram = instruments, store, telegram
        self.strategy = strategy
        self.enabled = bool(cfg.get("enabled", True))
        self.last_bar_key = None
        self.setup = None
        self.position = None
        self.latest_option_quote = None
        self.feed_healthy = False
        self.recovery_blocked = False
        self.history = pd.DataFrame(columns=["date", "open", "high", "low", "close", "volume"])

    def bind_spot_token(self, token):
        self.spot_token = int(token)

    def _send(self, message, event_type, trade_id=None):
        self.store.event(iso(now_ist()), self.name, trade_id, event_type, message)
        self.telegram.send(message)

    def _option_contract(self, spot, side, at_time):
        data = self.instruments
        expiries = pd.to_datetime(data["expiry"], errors="coerce").dt.date
        mask = (data["exchange"].eq(self.cfg["option_exchange"])
                & data["name"].eq(self.cfg["underlying_name"])
                & data["instrument_type"].eq(side)
                & expiries.ge(at_time.date()))
        candidates = data.loc[mask].copy()
        if candidates.empty:
            return None
        candidates["_expiry"] = pd.to_datetime(candidates["expiry"], errors="coerce").dt.date
        candidates = candidates[candidates["_expiry"].eq(candidates["_expiry"].min())]
        strikes = sorted(candidates["strike"].astype(float).unique())
        if not strikes:
            return None
        distance = min(abs(float(x) - float(spot)) for x in strikes)
        # In an exact tie, choose the higher strike.
        strike = max(x for x in strikes if abs(float(x) - float(spot)) == distance)
        row = candidates[candidates["strike"].astype(float).eq(float(strike))].iloc[0]
        return _safe(row.drop(labels=["_expiry"], errors="ignore").to_dict())

    def _option_candle_range(self, token, signal_time):
        start = signal_time.astimezone(IST).replace(tzinfo=None)
        bars = self.kite.historical_data(int(token), start, start + timedelta(minutes=5),
                                         "5minute", continuous=False)
        wanted = candle_key(signal_time)
        for bar in bars:
            if candle_key(bar["date"]) == wanted:
                high, low = float(bar["high"]), float(bar["low"])
                if high > low > 0:
                    return high, low
        return None

    def restore_state(self):
        pending = self.store.load_pending_signals(self.name)
        if pending:
            try:
                setup = json.loads(pending[-1]["setup_json"])
                token = int(setup["option"]["instrument_token"])
                available = set(self.instruments["instrument_token"].astype(int))
                if token in available and float(setup.get("target_range", 0) or 0) > 0:
                    setup["signal_dt"] = _dt(setup["signal_dt"])
                    self.setup = setup
                elif token in available:
                    self.store.signal({"signal_id": setup["signal_id"], "index_name": self.name,
                                       "status": "CANCELLED", "cancel_reason": "Legacy pending setup lacks option signal-candle range; cancelled during strategy migration."})
                    self._send(f"⚠️ {self.name}: old pending setup cancelled because it has no option premium target range. A fresh setup is required.", "RECOVERY_WARNING")
                else:
                    self._send(f"⚠️ {self.name}: pending setup contract is absent from the current instrument master; not reselected.", "RECOVERY_WARNING")
            except Exception:
                self._send(f"⚠️ {self.name}: pending setup could not be restored; database record retained.", "RECOVERY_WARNING")

        opened = self.store.load_open_trades(self.name)
        if len(opened) > 1:
            self.recovery_blocked = True
            self._send(f"🚨 {self.name}: multiple OPEN trades found. New entries are blocked; manual recovery is required.", "RECOVERY_ERROR")
            return
        if opened:
            try:
                position = json.loads(opened[0]["position_json"])
                position["last_quote_time"] = _dt(position.get("last_quote_time"))
                # Backward-compatible recovery for any legacy open position.
                position.setdefault("original_quantity", int(position.get("quantity", 0)))
                position.setdefault("remaining_quantity", int(position.get("quantity", 0)))
                position.setdefault("remaining_lots", 1)
                position.setdefault("partial_exits", [])
                position.setdefault("realized_pnl", 0.0)
                position.setdefault("target_stage", 0)
                position.setdefault("premium_trailing_sl", position.get("active_sl") if position.get("trailing") else None)
                if "spot_sl" not in position:
                    self.recovery_blocked = True
                    self._send(f"🚨 {self.name}: legacy OPEN position has no spot stop level. Position retained but automatic management is blocked for manual review.", "RECOVERY_ERROR")
                    return
                self.position = position
                self.setup = None
                self._send(f"♻️ {self.name}: restored OPEN PAPER position {position['symbol']}. Waiting for fresh quotes; no order placed.", "RECOVERY", position["trade_id"])
            except Exception:
                self.position = None
                self.recovery_blocked = True
                self._send(f"🚨 {self.name}: OPEN trade could not be restored. New entries blocked; database record retained for manual review.", "RECOVERY_ERROR")

    def process_bar(self, bars):
        """Process a completed 5-minute spot candle for signals and ST reversal only."""
        if not self.feed_healthy:
            return
        if self.recovery_blocked and not self.position:
            return
        if len(bars) < int(self.strategy["supertrend_period"]) + 3:
            return
        frame = add_supertrend(bars, int(self.strategy["supertrend_period"]),
                               float(self.strategy["supertrend_multiplier"]))
        bar = frame.iloc[-1]
        if pd.isna(bar["supertrend"]) or pd.isna(bar["direction"]):
            return
        bar_time = _dt(bar["date"])
        key = candle_key(bar_time)
        if key == self.last_bar_key:
            return
        self.last_bar_key = key

        # Open positions retain Supertrend reversal protection, checked at candle close.
        if self.position:
            self._manage_spot_bar(bar, bar_time + timedelta(minutes=5))
            return

        if self.setup and not self.enabled:
            self._cancel_setup(bar_time + timedelta(minutes=5), "Index disabled in configuration")
            return

        # Preserve the prior setup invalidation rule, but remove candle-close
        # breakout confirmation. Breakout entry itself is tick-driven.
        if self.setup:
            if not self.setup.get("trigger_time"):
                close, direction = float(bar["close"]), int(bar["direction"])
                if self.setup["side"] == "CE" and close < float(self.setup["marked_low"]) and direction == -1:
                    self._cancel_setup(bar_time + timedelta(minutes=5), "Marked low closed below and Supertrend turned bearish")
                elif self.setup["side"] == "PE" and close > float(self.setup["marked_high"]) and direction == 1:
                    self._cancel_setup(bar_time + timedelta(minutes=5), "Marked high closed above and Supertrend turned bullish")
            return
        if not self.enabled or self.recovery_blocked:
            return

        st = float(bar["supertrend"])
        bullish = int(bar["direction"]) == 1 and float(bar["low"]) <= st and float(bar["close"]) > st
        bearish = int(bar["direction"]) == -1 and float(bar["high"]) >= st and float(bar["close"]) < st
        if bullish:
            self._mark_setup("CE", bar, bar_time)
        elif bearish:
            self._mark_setup("PE", bar, bar_time)

    def process_spot_tick(self, price, tick_time, previous_price=None):
        """Handle live spot breakout entry and spot-based initial/ongoing stop."""
        if not self.feed_healthy or price is None or float(price) <= 0:
            return
        price = float(price)
        tick_time = _dt(tick_time)
        tick_age = (now_ist() - tick_time).total_seconds()
        if tick_age < -2 or tick_age > int(self.strategy.get("max_quote_age_seconds", 15)):
            return

        if self.position:
            p = self.position
            # Spot invalidation remains active for the full life of the position.
            if p["side"] == "CE" and price <= float(p["spot_sl"]):
                self._request_exit("SPOT_STOP_LOSS", tick_time)
            elif p["side"] == "PE" and price >= float(p["spot_sl"]):
                self._request_exit("SPOT_STOP_LOSS", tick_time)
            return

        setup = self.setup
        if not setup or not self.enabled or self.recovery_blocked:
            return
        if setup.get("trigger_time"):
            # A triggered-but-not-yet-filled setup is cancelled if spot invalidates
            # the marked candle or the entry cutoff passes before a valid ask arrives.
            if tick_time.time() >= time.fromisoformat(self.strategy["entry_cutoff_time_ist"]):
                self._cancel_setup(tick_time, "Entry cutoff time reached before a valid option ask arrived")
            elif setup["side"] == "CE" and price <= float(setup["marked_low"]):
                self._cancel_setup(tick_time, "Spot breached the marked candle low before option entry")
            elif setup["side"] == "PE" and price >= float(setup["marked_high"]):
                self._cancel_setup(tick_time, "Spot breached the marked candle high before option entry")
            return
        if tick_time.time() >= time.fromisoformat(self.strategy["entry_cutoff_time_ist"]):
            self._cancel_setup(tick_time, "Entry cutoff time reached before breakout")
            return

        if setup["side"] == "CE":
            crossed = previous_price is not None and float(previous_price) <= float(setup["marked_high"]) and price > float(setup["marked_high"])
        else:
            crossed = previous_price is not None and float(previous_price) >= float(setup["marked_low"]) and price < float(setup["marked_low"])

        if crossed:
            setup["trigger_time"] = iso(tick_time)
            setup["trigger_spot"] = price
            self._save_signal(setup, "PENDING", confirmation_time=setup["trigger_time"])
            self._send(f"⚡ {self.name} {setup['side']} LIVE SPOT BREAKOUT\n"
                       f"Spot: {price:.2f} | Marked high: {setup['marked_high']:.2f} | Marked low: {setup['marked_low']:.2f}\n"
                       f"Waiting for a fresh option ask. No candle-close confirmation required.", "BREAKOUT_TRIGGER")
            self._try_enter_triggered()

    def _try_enter_triggered(self):
        if not self.feed_healthy or not self.setup or not self.enabled or self.position:
            return
        trigger_time = _dt(self.setup.get("trigger_time"))
        if trigger_time is not None:
            self._enter(self.setup, trigger_time)

    def _save_signal(self, setup, status, confirmation_time=None, reason=None):
        contract = setup["option"]
        self.store.signal({
            "signal_id": setup["signal_id"], "index_name": self.name, "side": setup["side"],
            "signal_time": setup["signal_time"], "marked_high": setup["marked_high"],
            "marked_low": setup["marked_low"], "status": status,
            "confirmation_time": confirmation_time, "cancel_reason": reason,
            "option_symbol": contract["tradingsymbol"],
            "option_token": int(contract["instrument_token"]), "option_sl": None,
            "option_signal_high": setup.get("option_signal_high"),
            "option_signal_low": setup.get("option_signal_low"),
            "target_range": setup.get("target_range"), "trigger_time": setup.get("trigger_time"),
            "setup_json": json.dumps(_safe(setup), default=_json_default),
        })

    def _mark_setup(self, side, bar, bar_time):
        contract = self._option_contract(float(bar["close"]), side, bar_time)
        if not contract:
            self._send(f"⚠️ {self.name}: {side} touch signal found but no eligible contract exists.", "SIGNAL_ERROR")
            return
        option_range = self._option_candle_range(contract["instrument_token"], bar_time)
        if option_range is None:
            self._send(f"⚠️ {self.name}: matching 5-minute option candle high/low unavailable for {bar_time.strftime('%H:%M')} IST; setup skipped.", "SIGNAL_ERROR")
            return
        option_high, option_low = option_range
        target_range = option_high - option_low
        if target_range <= 0:
            self._send(f"⚠️ {self.name}: invalid option signal-candle range; setup skipped.", "SIGNAL_ERROR")
            return
        setup = {
            "signal_id": f"{self.name}-{bar_time:%Y%m%d-%H%M}-{side}-{uuid.uuid4().hex[:5]}",
            "side": side, "signal_time": iso(bar_time), "signal_dt": iso(bar_time),
            "marked_high": float(bar["high"]), "marked_low": float(bar["low"]),
            "option": contract, "option_signal_high": option_high,
            "option_signal_low": option_low, "target_range": target_range,
            "trigger_time": None, "trigger_spot": None,
        }
        self.setup = setup
        self.latest_option_quote = None
        self._save_signal(setup, "PENDING")
        self._send(f"🔎 {self.name} {side} SETUP IDENTIFIED\n"
                   f"Signal candle: {bar_time:%H:%M}–{(bar_time + timedelta(minutes=5)):%H:%M} IST\n"
                   f"Spot marked high: {bar['high']:.2f} | low: {bar['low']:.2f}\n"
                   f"Option: {contract['tradingsymbol']} | Expiry: {contract['expiry']}\n"
                   f"Option signal candle high: ₹{option_high:.2f} | low: ₹{option_low:.2f}\n"
                   f"Premium target range R: ₹{target_range:.2f}\n"
                   f"Waiting for live spot to cross {'above marked high' if side == 'CE' else 'below marked low'}.\nPAPER ONLY.", "SIGNAL")

    def _cancel_setup(self, bar_time, reason):
        setup = self.setup
        if not setup:
            return
        self._save_signal(setup, "CANCELLED", reason=reason)
        self._send(f"❌ {self.name} {setup['side']} SETUP CANCELLED\n{reason}\nTime: {bar_time:%H:%M} IST", "CANCELLED")
        self.setup = None
        self.latest_option_quote = None

    def _enter(self, setup, trigger_time):
        quote = self.latest_option_quote
        max_age = int(self.strategy.get("max_quote_age_seconds", 15))
        if not quote or quote.get("token") != int(setup["option"]["instrument_token"]) or not quote.get("ask") or float(quote.get("ask") or 0) <= 0 or not quote.get("time"):
            return
        age = (now_ist() - quote["time"]).total_seconds()
        cutoff = time.fromisoformat(self.strategy["entry_cutoff_time_ist"])
        if quote["time"] < trigger_time or quote["time"].time() >= cutoff or age < -2 or age > max_age:
            if quote["time"].time() >= cutoff:
                self._cancel_setup(quote["time"], "Entry cutoff time reached before a valid option ask arrived")
            return

        entry = float(quote["ask"])
        lots = int(self.strategy.get("lots_per_trade", 2))
        lot_size = int(setup["option"]["lot_size"])
        target_range = float(setup["target_range"])
        if lots != 2 or lot_size < 1 or target_range <= 0:
            self._cancel_setup(trigger_time, "Invalid configuration: this strategy requires exactly 2 lots and a positive option signal-candle range")
            return
        qty = lots * lot_size
        target1, target2, target3 = (entry + 2 * target_range,
                                     entry + 4 * target_range,
                                     entry + 6 * target_range)
        spot_sl = float(setup["marked_low"] if setup["side"] == "CE" else setup["marked_high"])
        trade_id = f"{self.name}-{trigger_time:%Y%m%d-%H%M%S}-{uuid.uuid4().hex[:5]}"
        self.position = {
            "trade_id": trade_id, "signal_id": setup["signal_id"], "side": setup["side"],
            "symbol": setup["option"]["tradingsymbol"], "exchange": setup["option"]["exchange"],
            "token": int(setup["option"]["instrument_token"]), "expiry": str(setup["option"]["expiry"]),
            "strike": float(setup["option"]["strike"]), "quantity": qty,
            "original_quantity": qty, "remaining_quantity": qty, "lot_size": lot_size,
            "remaining_lots": lots, "signal_time": setup["signal_time"],
            "trigger_time": iso(trigger_time), "trigger_spot": float(setup["trigger_spot"]),
            "entry_time": iso(quote["time"]), "entry": entry,
            "spot_sl": spot_sl, "target_range": target_range,
            "target1": target1, "target2": target2, "target3": target3,
            "target_stage": 0, "premium_trailing_sl": None,
            "highest": entry, "last_quote_time": iso(quote["time"]),
            "pending_exit_reason": None, "partial_exits": [], "realized_pnl": 0.0,
        }
        self._save_signal(setup, "ENTERED", confirmation_time=iso(trigger_time))
        self._save_trade()
        self._send(f"🟢 PAPER ENTRY\nIndex: {self.name} | BUY {setup['side']}\n"
                   f"Contract: {self.position['symbol']} | Expiry: {self.position['expiry']}\n"
                   f"Strike: {self.position['strike']} | Quantity: {qty} (2 lots)\n"
                   f"Spot breakout: {self.position['trigger_spot']:.2f} at {trigger_time:%H:%M:%S} IST\n"
                   f"Entry quote time: {quote['time']:%H:%M:%S} IST | Buy at ask: ₹{entry:.2f}\n"
                   f"Spot SL: {spot_sl:.2f}\nPremium R: ₹{target_range:.2f} | T1 ₹{target1:.2f} | T2 ₹{target2:.2f} | T3 ₹{target3:.2f}\n"
                   f"Initial protection is spot-only; no emergency premium stop.\n"
                   f"Trade ID: {trade_id}\nPAPER ONLY — no order placed.", "ENTRY", trade_id)
        self.setup = None

    def _manage_spot_bar(self, bar, bar_time):
        if not self.position:
            return
        direction = int(bar["direction"])
        if (self.position["side"] == "CE" and direction == -1) or (self.position["side"] == "PE" and direction == 1):
            self._request_exit("SUPERTREND_REVERSAL", bar_time)

    def manage_option_quote(self, bid, quote_time=None, ltp=None):
        """Use executable best bid for target triggers and simulated exits."""
        pos = self.position
        if not pos or bid is None or float(bid) <= 0 or quote_time is None:
            return
        quote_time = _dt(quote_time)
        age = (now_ist() - quote_time).total_seconds()
        if age < -2 or age > int(self.strategy.get("max_quote_age_seconds", 15)):
            return
        bid = float(bid)
        pos["last_quote_time"] = iso(quote_time)
        if pos.get("pending_exit_reason"):
            requested_at = _dt(pos.get("exit_requested_at"))
            if requested_at is not None and quote_time < requested_at:
                return
            self._close_position(pos["pending_exit_reason"], bid, quote_time)
            return

        pos["highest"] = max(float(pos.get("highest", pos["entry"])), bid)

        # Process milestones in order, even if one quote gaps across multiple targets.
        if int(pos["target_stage"]) < 1 and bid >= float(pos["target1"]):
            # Persist the new stage and stop together with the partial fill so a
            # restart cannot mistakenly book T1 a second time.
            pos["target_stage"] = 1
            pos["premium_trailing_sl"] = float(pos["entry"])
            self._partial_exit("TARGET_1", bid, quote_time, int(pos["lot_size"]))
            if not self.position:
                return
            pos = self.position
            self._save_trade()
            self._send(f"🎯 T1 HIT — {self.name} {pos['symbol']}\nExited 1 lot at bid ₹{bid:.2f}. Remaining lot stop moved to cost ₹{pos['entry']:.2f}.", "TARGET_1", pos["trade_id"])

        if int(pos["target_stage"]) < 2 and bid >= float(pos["target2"]):
            pos["target_stage"] = 2
            pos["premium_trailing_sl"] = float(pos["target1"])
            self._save_trade()
            self._send(f"🎯 T2 HIT — {self.name} {pos['symbol']}\nRemaining lot stop moved to lock T1 premium ₹{pos['target1']:.2f}.", "TARGET_2", pos["trade_id"])

        if int(pos["target_stage"]) < 3 and bid >= float(pos["target3"]):
            pos["target_stage"] = 3
            self._close_position("TARGET_3", bid, quote_time)
            return

        # Premium stop exists only after T1. Before T1, the initial stop is spot-only.
        premium_sl = pos.get("premium_trailing_sl")
        if premium_sl is not None and bid <= float(premium_sl):
            self._close_position("LOCK_TRAILING_SL", bid, quote_time)
            return

        self._save_trade()

    def _request_exit(self, reason, requested_at):
        if not self.position:
            return
        if not self.position.get("pending_exit_reason"):
            self.position["pending_exit_reason"] = reason
            self.position["exit_requested_at"] = iso(requested_at)
            self._save_trade()
            self._send(f"⏳ {self.name}: {reason} triggered. Waiting for a fresh bid before recording the simulated exit.", "EXIT_PENDING", self.position["trade_id"])

    def _save_trade(self):
        p = self.position
        if not p:
            return
        self.store.trade({
            "trade_id": p["trade_id"], "signal_id": p["signal_id"], "index_name": self.name,
            "side": p["side"], "option_symbol": p["symbol"], "expiry": p["expiry"],
            "strike": p["strike"], "quantity": p["original_quantity"], "remaining_quantity": p["remaining_quantity"],
            "signal_time": p["signal_time"], "entry_time": p["entry_time"], "entry_price": p["entry"],
            "initial_sl": None, "spot_sl": p["spot_sl"], "premium_trailing_sl": p.get("premium_trailing_sl"),
            "target_range": p["target_range"], "target1": p["target1"], "target2": p["target2"],
            "target3": p["target3"], "target_stage": p["target_stage"],
            "original_quantity": p["original_quantity"], "remaining_lots": p["remaining_lots"],
            "lot_size": p["lot_size"], "realized_pnl": p["realized_pnl"],
            "partial_exits_json": json.dumps(_safe(p["partial_exits"]), default=_json_default),
            "trailing_active": int(p["premium_trailing_sl"] is not None),
            "highest_premium": p["highest"], "active_sl": p.get("premium_trailing_sl"),
            "exit_time": None, "exit_price": None, "exit_reason": None,
            "gross_pnl": None, "return_pct": None, "status": "OPEN",
            "instrument_token": p["token"], "exchange": p["exchange"],
            "position_json": json.dumps(_safe(p), default=_json_default),
        })

    def _partial_exit(self, reason, price, when, quantity):
        p = self.position
        if not p or quantity <= 0 or quantity > int(p["remaining_quantity"]):
            return
        pnl = (float(price) - float(p["entry"])) * int(quantity)
        p["realized_pnl"] = float(p.get("realized_pnl", 0.0)) + pnl
        p["remaining_quantity"] = int(p["remaining_quantity"]) - int(quantity)
        p["remaining_lots"] = max(0, int(p["remaining_quantity"]) // int(p["lot_size"]))
        p["partial_exits"].append({"reason": reason, "time": iso(when), "price": float(price),
                                   "quantity": int(quantity), "gross_pnl": pnl})
        self._save_trade()
        self._send(f"🟡 PARTIAL PAPER EXIT\n{self.name} {p['symbol']} | {reason}\n"
                   f"Exit bid ₹{float(price):.2f} | Quantity {quantity}\n"
                   f"Realised on this exit ₹{pnl:.2f} | Remaining quantity {p['remaining_quantity']}",
                   "PARTIAL_EXIT", p["trade_id"])

    def _close_position(self, reason, price, when):
        p = self.position
        if not p or price is None or float(price) <= 0:
            return
        price = float(price)
        remaining = int(p["remaining_quantity"])
        final_pnl = (price - float(p["entry"])) * remaining
        total_pnl = float(p.get("realized_pnl", 0.0)) + final_pnl
        denominator = float(p["entry"]) * int(p["original_quantity"])
        ret = total_pnl / denominator * 100 if denominator else 0.0
        p["partial_exits"].append({"reason": reason, "time": iso(when), "price": price,
                                   "quantity": remaining, "gross_pnl": final_pnl})
        p["remaining_quantity"] = 0
        p["remaining_lots"] = 0
        self.store.trade({
            "trade_id": p["trade_id"], "signal_id": p["signal_id"], "index_name": self.name,
            "side": p["side"], "option_symbol": p["symbol"], "expiry": p["expiry"],
            "strike": p["strike"], "quantity": p["original_quantity"], "remaining_quantity": 0,
            "signal_time": p["signal_time"], "entry_time": p["entry_time"], "entry_price": p["entry"],
            "initial_sl": None, "spot_sl": p["spot_sl"], "premium_trailing_sl": p.get("premium_trailing_sl"),
            "target_range": p["target_range"], "target1": p["target1"], "target2": p["target2"],
            "target3": p["target3"], "target_stage": p["target_stage"],
            "original_quantity": p["original_quantity"], "remaining_lots": 0,
            "lot_size": p["lot_size"], "realized_pnl": total_pnl,
            "partial_exits_json": json.dumps(_safe(p["partial_exits"]), default=_json_default),
            "trailing_active": int(p["premium_trailing_sl"] is not None),
            "highest_premium": p["highest"], "active_sl": p.get("premium_trailing_sl"),
            "exit_time": iso(when), "exit_price": price, "exit_reason": reason,
            "gross_pnl": total_pnl, "return_pct": ret, "status": "CLOSED",
            "instrument_token": p["token"], "exchange": p["exchange"],
            "position_json": json.dumps(_safe(p), default=_json_default),
        })
        event_type = "TARGET_3" if reason == "TARGET_3" else "TRADE_CLOSED"
        self._send(f"🔴 PAPER TRADE CLOSED\n{self.name} BUY {p['side']} | {p['symbol']}\n"
                   f"Entry ₹{p['entry']:.2f} | Final exit bid ₹{price:.2f}\n"
                   f"Original quantity {p['original_quantity']} | Final quantity {remaining}\n"
                   f"Reason: {reason}\nTotal gross P&L ₹{total_pnl:.2f} | Return on total premium value {ret:.2f}%\n"
                   f"Exit quote time: {when:%H:%M:%S} IST\nPAPER ONLY.", event_type, p["trade_id"])
        self.position = None
        self.latest_option_quote = None

    def forced_exit_check(self):
        if self.position and now_ist().time() >= time.fromisoformat(self.strategy["forced_exit_time_ist"]):
            self._request_exit("FORCED_TIME_EXIT", now_ist())
