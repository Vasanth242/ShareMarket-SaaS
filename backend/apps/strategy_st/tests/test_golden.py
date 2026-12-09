from __future__ import annotations

from apps.execution.models import PaperOrder
from apps.strategy_st.engine import StDailyTouchEngine, _new_state
from apps.strategy_st.tests.base import StStrategyTestCase
from apps.strategy_st.tests.factories import ScenarioMarketDataProvider
from apps.strategy_st.tests.golden_datasets import (
    GOLDEN_DATASETS,
    entry_immediate_scenario,
    exit_t1_t2_scenario,
)


class GoldenDatasetTests(StStrategyTestCase):
    def test_datasets_are_versioned_and_sourced(self):
        for factory in GOLDEN_DATASETS.values():
            dataset = factory()
            self.assertTrue(dataset.version)
            self.assertTrue(dataset.source)
            self.assertTrue(dataset.candles)

    def test_entry_immediate_golden(self):
        dataset = entry_immediate_scenario()
        instance = self.make_instance(dict(dataset.config_overrides))
        provider = ScenarioMarketDataProvider(list(dataset.candles))
        state = _new_state(dataset.day)
        state["daily_st"] = dict(dataset.daily_st)
        engine = StDailyTouchEngine(
            instance=instance, provider=provider, at=dataset.at, state=state, config=instance.config
        )
        result = engine.run()
        self.assertIn(dataset.expected["entry_action"], [a["type"] for a in result["actions"]])
        self.assertIn("NSE:DEMO-EQ", engine.state["live_trades"])
        self.assertEqual(engine.state["live_trades"]["NSE:DEMO-EQ"]["side"], dataset.expected["side"])
        order = PaperOrder.objects.get(user=self.user)
        self.assertEqual(order.status, dataset.expected["order_status"])

    def test_exit_t1_t2_golden(self):
        dataset = exit_t1_t2_scenario()
        instance = self.make_instance(dict(dataset.config_overrides))
        provider = ScenarioMarketDataProvider(list(dataset.candles))
        state = _new_state(dataset.day)
        state["live_trades"]["NSE:DEMO-EQ"] = dict(dataset.trade_state)
        engine = StDailyTouchEngine(
            instance=instance, provider=provider, at=dataset.at, state=state, config=instance.config
        )
        result = engine.run()
        reasons = [a.get("reason") for a in result["actions"] if a["type"] == "EXIT"]
        for expected_reason in dataset.expected["exit_reasons"]:
            self.assertIn(expected_reason, reasons)
        self.assertEqual(dataset.expected["closed"], "NSE:DEMO-EQ" not in engine.state["live_trades"])
        self.assertIn("NSE:DEMO-EQ", engine.state["completed"])
