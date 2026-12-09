from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from apps.execution.models import PaperOrder
from apps.marketdata.contracts import Timeframe
from apps.strategy_st.engine import StDailyTouchEngine, _new_state
from apps.strategy_st.tests.base import StStrategyTestCase
from apps.strategy_st.tests.factories import ScenarioMarketDataProvider, make_candle

IST = ZoneInfo("Asia/Kolkata")
DAY = date(2026, 1, 5)  # Monday


def at(hour, minute, day=DAY):
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST)


class EntryFlowTests(StStrategyTestCase):
    def _base_state(self):
        state = _new_state(DAY)
        state["daily_st"]["NSE:DEMO-EQ"] = {
            "st_val": "100",
            "st_dir": -1,
            "source_date": "2026-01-02",
        }
        return state

    def _touch_candles(self):
        # preceding candles above ST (no touch), then a touch at 09:35, then reclaim 09:40
        candles = [
            make_candle(at(9, h), open_="100.5", high="100.7", low="100.2", close="100.6")
            for h in range(15, 35, 5)  # 09:15..09:30
        ]
        candles.append(make_candle(at(9, 35), open_="100.4", high="100.6", low="99.9", close="100.5"))
        candles.append(make_candle(at(9, 40), open_="100.4", high="101.2", low="100.3", close="101.1", volume="2000"))
        return candles

    def test_immediate_reclaim_entry_creates_paper_order(self):
        instance = self.make_instance(
            {"marketdata_provider": "scenario", "enable_fast_recovery": False}
        )
        provider = ScenarioMarketDataProvider(self._touch_candles())
        engine = StDailyTouchEngine(
            instance=instance,
            provider=provider,
            at=at(9, 45),
            state=self._base_state(),
            config=instance.config,
        )
        result = engine.run()
        self.assertIn("ENTRY", [a["type"] for a in result["actions"]], msg=str(result["actions"]))
        self.assertIn("NSE:DEMO-EQ", engine.state["live_trades"])
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 1)
        order = PaperOrder.objects.get(user=self.user)
        self.assertEqual(order.status, PaperOrder.Status.FILLED)
        trade = engine.state["live_trades"]["NSE:DEMO-EQ"]
        self.assertEqual(trade["side"], "LONG")
        self.assertGreater(int(trade["qty"]), 1)

    def test_fast_recovery_entry(self):
        instance = self.make_instance(
            {
                "marketdata_provider": "scenario",
                "enable_fast_recovery": True,
                "enable_immediate_reclaim": False,
            }
        )
        candles = self._touch_candles()
        provider = ScenarioMarketDataProvider(candles)
        engine = StDailyTouchEngine(
            instance=instance,
            provider=provider,
            at=at(9, 45),
            state=self._base_state(),
            config=instance.config,
        )
        result = engine.run()
        self.assertIn("ENTRY", [a["type"] for a in result["actions"]], msg=str(result["actions"]))
        self.assertIn("NSE:DEMO-EQ", engine.state["live_trades"])

    def test_breakout_entry(self):
        instance = self.make_instance(
            {
                "marketdata_provider": "scenario",
                "enable_fast_recovery": False,
                "enable_immediate_reclaim": False,
            }
        )
        candles = self._touch_candles()
        # 1-min breakout candles after reclaim close (09:45); provide flat lead-ins,
        # then a close-confirmed breakout above reclaim_high 101.2.
        one_min = []
        for minute in range(46, 55):
            one_min.append(
                make_candle(
                    at(9, 0) + __import__("datetime").timedelta(minutes=minute),
                    open_="101.0", high="101.15", low="100.9", close="101.05",
                    timeframe=Timeframe.MINUTE_1,
                )
            )
        one_min.append(
            make_candle(
                at(9, 0) + __import__("datetime").timedelta(minutes=55),
                open_="101.3", high="102.0", low="101.2", close="101.9",
                volume="2000", timeframe=Timeframe.MINUTE_1,
            )
        )
        provider = ScenarioMarketDataProvider(candles + one_min)
        engine = StDailyTouchEngine(
            instance=instance,
            provider=provider,
            at=at(10, 0),
            state=self._base_state(),
            config=instance.config,
        )
        result = engine.run()
        self.assertIn("ENTRY", [a["type"] for a in result["actions"]], msg=str(result["actions"]))
        self.assertIn("NSE:DEMO-EQ", engine.state["live_trades"])
        self.assertEqual(engine.state["live_trades"]["NSE:DEMO-EQ"]["side"], "LONG")


class ExitFlowTests(StStrategyTestCase):
    def _state_with_trade(self, **over):
        state = _new_state(DAY)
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
            "entry_time": at(9, 40).isoformat(),
            "entry_order_id": "seed",
        }
        trade.update(over)
        state["live_trades"]["NSE:DEMO-EQ"] = trade
        return state

    def test_partial_then_target2(self):
        instance = self.make_instance({"marketdata_provider": "scenario"})
        candles = [
            make_candle(
                at(9, 0) + __import__("datetime").timedelta(minutes=55),
                open_="100.8", high="101.5", low="100.5", close="101.2",
                volume="1000", timeframe=Timeframe.MINUTE_1,
            ),
            make_candle(
                at(9, 0) + __import__("datetime").timedelta(minutes=59),
                open_="101.5", high="102.5", low="101.0", close="102.2",
                volume="1000", timeframe=Timeframe.MINUTE_1,
            ),
        ]
        provider = ScenarioMarketDataProvider(candles)
        engine = StDailyTouchEngine(
            instance=instance,
            provider=provider,
            at=at(10, 0),
            state=self._state_with_trade(),
            config=instance.config,
        )
        result = engine.run()
        types = [a["type"] for a in result["actions"]]
        self.assertIn("EXIT", types)
        orders = PaperOrder.objects.filter(user=self.user).order_by("created_at")
        self.assertGreaterEqual(orders.count(), 2)
        self.assertEqual(orders[0].status, PaperOrder.Status.FILLED)
        self.assertNotIn("NSE:DEMO-EQ", engine.state["live_trades"])
        self.assertIn("NSE:DEMO-EQ", engine.state["completed"])

    def test_stop_loss_exit(self):
        instance = self.make_instance({"marketdata_provider": "scenario"})
        candles = [
            make_candle(
                at(9, 0) + __import__("datetime").timedelta(minutes=55),
                open_="99.5", high="99.8", low="98.5", close="98.8",
                volume="1000", timeframe=Timeframe.MINUTE_1,
            )
        ]
        provider = ScenarioMarketDataProvider(candles)
        engine = StDailyTouchEngine(
            instance=instance,
            provider=provider,
            at=at(10, 0),
            state=self._state_with_trade(),
            config=instance.config,
        )
        result = engine.run()
        self.assertIn("EXIT", [a["type"] for a in result["actions"]])
        self.assertNotIn("NSE:DEMO-EQ", engine.state["live_trades"])

    def test_eod_exit(self):
        instance = self.make_instance({"marketdata_provider": "scenario"})
        candles = [
            make_candle(
                at(15, 10),
                open_="100", high="100.5", low="99.5", close="100.2",
                volume="1000", timeframe=Timeframe.MINUTE_1,
            )
        ]
        provider = ScenarioMarketDataProvider(candles)
        engine = StDailyTouchEngine(
            instance=instance,
            provider=provider,
            at=at(15, 15),
            state=self._state_with_trade(entry="100", current_sl="90", target1="110", target2="120"),
            config=instance.config,
        )
        result = engine.run()
        exit_actions = [a for a in result["actions"] if a["type"] == "EXIT"]
        self.assertTrue(exit_actions)
        self.assertEqual(exit_actions[0]["reason"], "EOD")
        self.assertNotIn("NSE:DEMO-EQ", engine.state["live_trades"])
