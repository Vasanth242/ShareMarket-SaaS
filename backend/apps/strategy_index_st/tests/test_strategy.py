from __future__ import annotations

from datetime import datetime, timedelta

import pandas as pd
from django.test import SimpleTestCase

from apps.strategy_index_st.runtime_source.papertrader.engine import IndexEngine, now_ist
from apps.strategy_index_st.runtime_source.papertrader.indicators import add_supertrend
from apps.strategy_index_st.runtime_source.safety import validate_paper_safety


class _Store:
    def __init__(self):
        self.events = []
        self.trades = []

    def event(self, ts, index_name, trade_id, event_type, message):
        self.events.append((index_name, trade_id, event_type, message))
        return "evt"

    def trade(self, row):
        self.trades.append(row)

    def signal(self, row):
        pass


class _Telegram:
    def send(self, message):
        return True


def _engine():
    cfg = {"enabled": True}
    strategy = {
        "max_quote_age_seconds": 15,
        "entry_cutoff_time_ist": "23:59",
        "lots_per_trade": 2,
        "supertrend_period": 10,
        "supertrend_multiplier": 3,
    }
    return IndexEngine(
        "NIFTY",
        cfg,
        kite=object(),
        instruments=pd.DataFrame(),
        store=_Store(),
        telegram=_Telegram(),
        strategy=strategy,
    )


def _position():
    return {
        "trade_id": "NIFTY-1",
        "signal_id": "NIFTY-signal",
        "side": "CE",
        "symbol": "NIFTYCE",
        "exchange": "NFO",
        "token": 1,
        "expiry": "2026-12-24",
        "strike": 24000.0,
        "quantity": 100,
        "original_quantity": 100,
        "remaining_quantity": 100,
        "lot_size": 50,
        "remaining_lots": 2,
        "signal_time": "2026-12-21T09:30:00+05:30",
        "trigger_time": "2026-12-21T09:31:00+05:30",
        "trigger_spot": 24010.0,
        "entry_time": "2026-12-21T09:31:01+05:30",
        "entry": 100.0,
        "spot_sl": 23950.0,
        "target_range": 10.0,
        "target1": 120.0,
        "target2": 140.0,
        "target3": 160.0,
        "target_stage": 0,
        "premium_trailing_sl": None,
        "highest": 100.0,
        "last_quote_time": "2026-12-21T09:31:01+05:30",
        "pending_exit_reason": None,
        "partial_exits": [],
        "realized_pnl": 0.0,
    }


class StrategyBehaviourTests(SimpleTestCase):
    def test_paper_safety_rejects_unsafe_modes(self):
        with self.assertRaises(SystemExit):
            validate_paper_safety({"trading_mode": "LIVE", "allow_live_orders": False})
        with self.assertRaises(SystemExit):
            validate_paper_safety({"trading_mode": "PAPER", "allow_live_orders": True})
        self.assertTrue(
            validate_paper_safety({"trading_mode": "PAPER", "allow_live_orders": False})
        )

    def test_supertrend_returns_nullable_direction_then_values(self):
        frame = pd.DataFrame(
            {
                "high": [101, 102, 103, 104, 105, 106],
                "low": [99, 98, 100, 101, 102, 103],
                "close": [100, 100.5, 102, 103, 104, 105],
            }
        )
        result = add_supertrend(frame, period=3, multiplier=1.0)
        self.assertIn("supertrend", result)
        self.assertIn("direction", result)
        self.assertFalse(result["supertrend"].iloc[-1] != result["supertrend"].iloc[-1])

    def test_breakout_entry_requires_two_lots_and_stale_ticks_are_rejected(self):
        engine = _engine()
        engine.feed_healthy = True
        setup = {
            "signal_id": "signal-1",
            "side": "CE",
            "signal_time": "2026-12-21T09:30:00+05:30",
            "marked_high": 24000.0,
            "marked_low": 23950.0,
            "option": {
                "tradingsymbol": "NIFTYCE",
                "exchange": "NFO",
                "instrument_token": 1,
                "lot_size": 50,
                "expiry": "2026-12-24",
                "strike": 24000.0,
            },
            "option_signal_high": 110.0,
            "option_signal_low": 100.0,
            "target_range": 10.0,
            "trigger_time": None,
            "trigger_spot": 24010.0,
        }
        engine.setup = setup
        stale = now_ist() - timedelta(seconds=30)
        engine.process_spot_tick(24010.0, stale, 23999.0)
        self.assertIsNone(engine.setup["trigger_time"])

        now = now_ist()
        engine.latest_option_quote = {"token": 1, "ask": 100.0, "ltp": 100.0, "time": now}
        engine.setup["trigger_time"] = now.isoformat()
        engine._enter(engine.setup, now)
        self.assertEqual(engine.position["quantity"], 100)
        self.assertEqual(engine.position["target1"], 120.0)
        self.assertEqual(engine.position["target3"], 160.0)

    def test_two_lots_targets_partial_exit_stop_and_final_close(self):
        engine = _engine()
        engine.position = _position()
        now = now_ist()

        engine.manage_option_quote(120.0, quote_time=now, ltp=120.0)
        self.assertEqual(engine.position["target_stage"], 1)
        self.assertEqual(engine.position["remaining_quantity"], 50)
        self.assertEqual(engine.position["premium_trailing_sl"], 100.0)
        self.assertIn("TARGET_1", [event[2] for event in engine.store.events])

        engine.manage_option_quote(140.0, quote_time=now, ltp=140.0)
        self.assertEqual(engine.position["target_stage"], 2)
        self.assertEqual(engine.position["premium_trailing_sl"], 120.0)
        self.assertIn("TARGET_2", [event[2] for event in engine.store.events])

        engine.manage_option_quote(160.0, quote_time=now, ltp=160.0)
        self.assertIsNone(engine.position)
        event_types = [event[2] for event in engine.store.events]
        self.assertIn("TARGET_3", event_types)
        closed = engine.store.trades[-1]
        self.assertEqual(closed["status"], "CLOSED")
        self.assertEqual(float(closed["realized_pnl"]), 1000.0 + 3000.0)
