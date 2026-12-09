from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from apps.audit.models import AuditRecord
from apps.execution.models import PaperOrder
from apps.instances import services as instance_services
from apps.instances.services import InstanceError
from apps.marketdata.contracts import Timeframe
from apps.marketdata.registry import get_marketdata_registry
from apps.notifications.models import NotificationEvent
from apps.plugins.registry import get_registry
from apps.risk.models import RiskConfiguration
from apps.strategy_st.config import DEFAULT_CONFIG
from apps.strategy_st.engine import StDailyTouchEngine, StrategyError, _new_state, run_step
from apps.strategy_st.tests.base import StStrategyTestCase
from apps.strategy_st.tests.factories import ScenarioMarketDataProvider, make_candle

IST = ZoneInfo("Asia/Kolkata")
DAY = date(2026, 1, 5)


def at(hour, minute, day=DAY):
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=IST)


def entry_candles():
    candles = [
        make_candle(at(9, h), open_="100.5", high="100.7", low="100.2", close="100.6")
        for h in range(15, 35, 5)
    ]
    candles.append(make_candle(at(9, 35), open_="100.4", high="100.6", low="99.9", close="100.5"))
    candles.append(
        make_candle(at(9, 40), open_="100.4", high="101.2", low="100.3", close="101.1", volume="2000")
    )
    return candles


def daily_st():
    return {"NSE:DEMO-EQ": {"st_val": "100", "st_dir": -1, "source_date": "2026-01-02"}}


class ValidationTests(StStrategyTestCase):
    def _running_instance(self, config):
        instance = self.make_instance(config)
        instance_services.start_instance(instance)
        return instance

    def _seed_state(self, instance):
        state = _new_state(DAY)
        state["daily_st"] = daily_st()
        instance_services.set_state(instance, "st", "engine", state, expected_version=0)

    def test_risk_rejection_prevents_paper_order(self):
        RiskConfiguration.objects.create(user=self.user, max_order_value=Decimal("1"))
        provider = ScenarioMarketDataProvider(entry_candles())
        instance = self.make_instance({"enable_fast_recovery": False})
        state = _new_state(DAY)
        state["daily_st"] = daily_st()
        engine = StDailyTouchEngine(
            instance=instance, provider=provider, at=at(9, 45), state=state, config=instance.config
        )
        result = engine.run()
        self.assertIn("REJECTED", [a["type"] for a in result["actions"]])
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 0)
        self.assertNotIn("NSE:DEMO-EQ", engine.state["live_trades"])

    def test_repeated_step_is_idempotent(self):
        _provider, config = self.register_scenario(entry_candles(), {"enable_fast_recovery": False})
        instance = self._running_instance(config)
        self._seed_state(instance)
        first = run_step(instance, at(9, 45))
        self.assertIn("ENTRY", [a["type"] for a in first["actions"]])
        second = run_step(instance, at(9, 45))
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 1)
        self.assertNotIn("ENTRY", [a["type"] for a in second["actions"]])
        snapshot = instance_services.get_state(instance, "st", "engine")
        self.assertIn("NSE:DEMO-EQ", snapshot.value["live_trades"])

    def test_crash_before_state_save_is_idempotent(self):
        _provider, config = self.register_scenario(entry_candles(), {"enable_fast_recovery": False})
        instance = self._running_instance(config)
        self._seed_state(instance)
        provider = get_marketdata_registry().get(config["marketdata_provider"])
        stale = instance_services.get_state(instance, "st", "engine").value
        # Simulate an order created before the state write completed.
        engine = StDailyTouchEngine(
            instance=instance, provider=provider, at=at(9, 45), state=dict(stale), config=instance.config
        )
        engine.run()
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 1)
        # Recover from the stale (pre-entry) persisted state.
        run_step(instance, at(9, 45))
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 1)
        snapshot = instance_services.get_state(instance, "st", "engine")
        self.assertIn("NSE:DEMO-EQ", snapshot.value["live_trades"])

    def test_restart_preserves_active_trade(self):
        _provider, config = self.register_scenario(entry_candles(), {"enable_fast_recovery": False})
        instance = self._running_instance(config)
        self._seed_state(instance)
        run_step(instance, at(9, 45))
        run_step(instance, at(9, 50))
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 1)
        snapshot = instance_services.get_state(instance, "st", "engine")
        self.assertIn("NSE:DEMO-EQ", snapshot.value["live_trades"])

    def test_multi_instance_isolation(self):
        _p1, c1 = self.register_scenario(entry_candles(), {"enable_fast_recovery": False})
        _p2, c2 = self.register_scenario(entry_candles(), {"enable_fast_recovery": False})
        i1 = self._running_instance(c1)
        i2 = self._running_instance(c2)
        self._seed_state(i1)
        self._seed_state(i2)
        run_step(i1, at(9, 45))
        run_step(i2, at(9, 45))
        orders = PaperOrder.objects.filter(user=self.user)
        self.assertEqual(orders.count(), 2)
        self.assertEqual({o.instance_id for o in orders}, {i1.pk, i2.pk})
        s1 = instance_services.get_state(i1, "st", "engine")
        s2 = instance_services.get_state(i2, "st", "engine")
        self.assertIn("NSE:DEMO-EQ", s1.value["live_trades"])
        self.assertIn("NSE:DEMO-EQ", s2.value["live_trades"])

    def test_configuration_validation(self):
        plugin = get_registry().get("st-daily-touch").plugin
        self.assertEqual(plugin.validate_config(dict(DEFAULT_CONFIG)), [])
        self.assertTrue(plugin.validate_config({**DEFAULT_CONFIG, "st_period": 0}))
        self.assertTrue(plugin.validate_config({**DEFAULT_CONFIG, "unknown": 1}))
        self.assertTrue(plugin.validate_config({**DEFAULT_CONFIG, "st_multiplier": "x"}))
        with self.assertRaises(InstanceError):
            self.make_instance({"st_period": 0})

    def test_missing_provider_marks_unhealthy(self):
        instance = self._running_instance({"marketdata_provider": "does-not-exist"})
        with self.assertRaises(StrategyError):
            run_step(instance, at(9, 45))
        instance.refresh_from_db()
        self.assertEqual(instance.health, "FAIL")

    def test_immediate_cutoff_falls_back_to_breakout_without_order(self):
        candles = [
            make_candle(at(9, h), open_="100.5", high="100.7", low="100.2", close="100.6")
            for h in range(15, 35, 5)
        ]
        candles.append(make_candle(at(9, 35), open_="100.4", high="100.6", low="99.9", close="100.5"))
        # Weak 09:40 candle (does not qualify as a reclaim) so processing reaches 12:05.
        candles.append(make_candle(at(9, 40), open_="100.4", high="100.6", low="100.3", close="100.5"))
        candles.append(
            make_candle(at(12, 5), open_="100.4", high="101.2", low="100.3", close="101.1", volume="2000")
        )
        provider = ScenarioMarketDataProvider(candles)
        instance = self.make_instance({"enable_fast_recovery": False})
        state = _new_state(DAY)
        state["daily_st"] = daily_st()
        engine = StDailyTouchEngine(
            instance=instance, provider=provider, at=at(12, 10), state=state, config=instance.config
        )
        result = engine.run()
        self.assertNotIn("ENTRY", [a["type"] for a in result["actions"]])
        self.assertIn("WAITING_BREAKOUT", [a["type"] for a in result["actions"]])
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 0)

    def test_reconciliation_state_matches_orders(self):
        _provider, config = self.register_scenario(entry_candles(), {"enable_fast_recovery": False})
        instance = self._running_instance(config)
        self._seed_state(instance)
        run_step(instance, at(9, 45))
        provider = get_marketdata_registry().get(config["marketdata_provider"])

        snapshot = instance_services.get_state(instance, "st", "engine").value
        trade = snapshot["live_trades"]["NSE:DEMO-EQ"]
        target1 = Decimal(trade["target1"])
        target2 = Decimal(trade["target2"])
        entry = Decimal(trade["entry"])

        def candle(minute, high):
            base = entry + Decimal("0.1")
            return make_candle(
                at(9, minute), open_=str(base), high=str(high), low=str(base),
                close=str(high), timeframe=Timeframe.MINUTE_1,
            )

        provider.set_candles(
            entry_candles()
            + [candle(55, target1 + Decimal("0.5")), candle(59, target2 + Decimal("0.5"))]
        )
        run_step(instance, at(10, 0))
        snapshot = instance_services.get_state(instance, "st", "engine")
        self.assertNotIn("NSE:DEMO-EQ", snapshot.value.get("live_trades", {}))
        orders = PaperOrder.objects.filter(user=self.user)
        self.assertTrue(orders.exists())
        for order in orders:
            self.assertEqual(order.status, PaperOrder.Status.FILLED)
            self.assertEqual(order.mode, "PAPER")
        self.assertTrue(AuditRecord.objects.filter(event="st.entry").exists())
        self.assertTrue(NotificationEvent.objects.filter(event_type="st.entry").exists())

    def test_rejected_exit_is_retried_and_not_lost(self):
        _provider, config = self.register_scenario(entry_candles(), {"enable_fast_recovery": False})
        instance = self._running_instance(config)
        self._seed_state(instance)
        run_step(instance, at(9, 45))
        provider = get_marketdata_registry().get(config["marketdata_provider"])
        trade = instance_services.get_state(instance, "st", "engine").value["live_trades"]["NSE:DEMO-EQ"]
        target1 = Decimal(trade["target1"])
        base = Decimal(trade["entry"])

        provider.set_candles(
            entry_candles()
            + [
                make_candle(
                    at(9, 55), open_=str(base), high=str(target1 + Decimal("1")), low=str(base),
                    close=str(target1 + Decimal("1")), timeframe=Timeframe.MINUTE_1,
                )
            ]
        )
        risk = RiskConfiguration.objects.create(user=self.user, max_order_value=Decimal("1"))
        run_step(instance, at(10, 0))
        after_reject = instance_services.get_state(instance, "st", "engine").value
        self.assertIn("NSE:DEMO-EQ", after_reject["live_trades"])
        self.assertFalse(after_reject["live_trades"]["NSE:DEMO-EQ"]["partial_done"])
        self.assertNotIn("NSE:DEMO-EQ", after_reject["last_managed_1m"])

        risk.max_order_value = Decimal("100000000")
        risk.save(update_fields=["max_order_value"])
        run_step(instance, at(10, 0))
        after_retry = instance_services.get_state(instance, "st", "engine").value
        self.assertTrue(after_retry["live_trades"]["NSE:DEMO-EQ"]["partial_done"])
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 2)

    def test_no_entry_without_touch(self):
        candles = [
            make_candle(at(9, h), open_="100.5", high="100.7", low="100.2", close="100.6")
            for h in range(15, 60, 5)
        ]
        provider = ScenarioMarketDataProvider(candles)
        instance = self.make_instance({})
        state = _new_state(DAY)
        state["daily_st"] = daily_st()
        engine = StDailyTouchEngine(
            instance=instance, provider=provider, at=at(10, 5), state=state, config=instance.config
        )
        result = engine.run()
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 0)
        self.assertNotIn("ENTRY", [a["type"] for a in result["actions"]])
