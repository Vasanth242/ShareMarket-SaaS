from __future__ import annotations

from decimal import Decimal

from apps.strategy_index.engine import IndexAvgEngine, _new_state
from apps.strategy_index.provider import PE_ID, IndexFixtureMarketDataProvider
from apps.strategy_index.tests.base import IndexTestCase
from apps.strategy_index.tests.golden_datasets import (
    GOLDEN_DATASETS,
    missing_option_day_scenario,
    opening_entry_scenario,
    simultaneous_skip_scenario,
    trailing_exit_scenario,
)


class GoldenDatasetTests(IndexTestCase):
    def test_datasets_are_versioned_and_sourced(self):
        for factory in GOLDEN_DATASETS.values():
            dataset = factory()
            self.assertTrue(dataset.dataset_id)
            self.assertTrue(dataset.version)
            self.assertTrue(dataset.source)
            self.assertTrue(dataset.events)

    def test_opening_entry_golden(self):
        dataset = opening_entry_scenario()
        instance = self.make_instance()
        engine = IndexAvgEngine(
            instance=instance,
            provider=IndexFixtureMarketDataProvider(),
            state=_new_state(),
            config=instance.config,
        )
        result = engine.run(list(dataset.events), clock=dataset.clock)
        self.assertIn(dataset.expected["action"], [a["type"] for a in result["actions"]])
        position = engine.state["active_position"]
        self.assertEqual(position["side"], dataset.expected["side"])
        self.assertEqual(Decimal(position["entry_price"]), Decimal(dataset.expected["price"]))

    def test_simultaneous_skip_golden(self):
        dataset = simultaneous_skip_scenario()
        instance = self.make_instance()
        engine = IndexAvgEngine(
            instance=instance,
            provider=IndexFixtureMarketDataProvider(),
            state=_new_state(),
            config=instance.config,
        )
        result = engine.run(list(dataset.events), clock=dataset.clock)
        self.assertIn(dataset.expected["action"], [a["type"] for a in result["actions"]])
        self.assertEqual(engine.state["simultaneous_skip"], dataset.expected["skip"])
        self.assertIsNone(engine.state["active_position"])

    def test_trailing_exit_golden(self):
        dataset = trailing_exit_scenario()
        instance = self.make_instance()
        engine = IndexAvgEngine(
            instance=instance,
            provider=IndexFixtureMarketDataProvider(),
            state=_new_state(),
            config=instance.config,
        )
        result = engine.run(list(dataset.events), clock=dataset.clock)
        self.assertIn(dataset.expected["action"], [a["type"] for a in result["actions"]])
        completed = engine.state["completed"][-1]
        self.assertEqual(completed["reason"], dataset.expected["reason"])
        self.assertEqual(Decimal(completed["exit_price"]), Decimal(dataset.expected["price"]))
        self.assertEqual(engine.state["t1_hit_today"], dataset.expected["t1"])

    def test_missing_option_day_golden(self):
        dataset = missing_option_day_scenario()
        provider = IndexFixtureMarketDataProvider()
        provider.set_daily_candles(
            [c for c in provider._daily if c.instrument_id != PE_ID]
        )
        instance = self.make_instance()
        engine = IndexAvgEngine(
            instance=instance, provider=provider, state=_new_state(), config=instance.config
        )
        result = engine.run(list(dataset.events), clock=dataset.clock)
        self.assertIn(dataset.expected["action"], [a["type"] for a in result["actions"]])
        self.assertEqual(engine.state["prepared"], dataset.expected["prepared"])
