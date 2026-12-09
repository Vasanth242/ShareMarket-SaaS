from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from apps.execution.models import PaperOrder
from apps.marketdata.contracts import Quote, StreamEvent
from apps.marketdata.ticks import normalize_tick_events, validate_tick_event
from apps.strategy_index.engine import IndexAvgEngine, _new_state
from apps.strategy_index.provider import (
    CE_ID,
    FIXED_QUOTE_TS,
    PE_ID,
    IndexFixtureMarketDataProvider,
)
from apps.strategy_index.tests.base import IndexTestCase
from apps.strategy_index.tests.factories import at, ce, make_event, pe


class TickProcessingTests(IndexTestCase):
    def run_engine(self, events, *, clock=None, config=None, provider=None):
        instance = self.make_instance(config)
        engine = IndexAvgEngine(
            instance=instance,
            provider=provider or IndexFixtureMarketDataProvider(),
            state=_new_state(),
            config=instance.config,
        )
        result = engine.run(events, clock=clock or at(9, 30), flush=True)
        return engine, result, instance

    def test_normalization_sorts_and_deduplicates(self):
        first = ce(at(9, 16, 2), "171", ask="175", sequence=2)
        second = ce(at(9, 16, 1), "170", ask="175", sequence=1)
        duplicate = ce(at(9, 16, 1), "170", ask="175", sequence=1)
        normalized = normalize_tick_events([first, second, duplicate])
        self.assertEqual(len(normalized), 2)
        self.assertEqual(normalized[0].timestamp, at(9, 16, 1))
        self.assertEqual(normalized[1].timestamp, at(9, 16, 2))

    def test_invalid_tick_validation(self):
        bad = StreamEvent(
            instrument_id=CE_ID,
            timestamp=at(9, 16),
            last_price=Decimal("0"),
            best_bid=Decimal("10"),
            best_ask=Decimal("9"),
        )
        errors = validate_tick_event(bad)
        self.assertTrue(any("last_price" in e for e in errors))
        self.assertTrue(any("best_ask" in e for e in errors))

    def test_simultaneous_signals_skip_day(self):
        engine, result, _ = self.run_engine(
            [
                ce(at(9, 16, 0), "171", ask="175", sequence=1),
                pe(at(9, 16, 0, ), "171", ask="166", sequence=2),
            ],
            clock=at(9, 16, 1),
        )
        self.assertIn("SIMULTANEOUS_SKIP", [a["type"] for a in result["actions"]])
        self.assertTrue(engine.state["simultaneous_skip"])
        self.assertIsNone(engine.state["active_position"])
        self.assertFalse(PaperOrder.objects.filter(user=self.user).exists())

    def test_second_leg_after_window_enters_first(self):
        engine, result, _ = self.run_engine(
            [
                ce(at(9, 16, 0), "171", ask="175", sequence=1),
                pe(at(9, 16, 1), "171", ask="166", sequence=2),
            ],
            clock=at(9, 16, 2),
        )
        self.assertIn("ENTRY", [a["type"] for a in result["actions"]])
        self.assertFalse(engine.state["simultaneous_skip"])
        self.assertEqual(engine.state["active_position"]["side"], "CE")
        self.assertEqual(engine.state["attempts"]["PE"], 0)

    def test_cross_signal_after_below_reference(self):
        engine, result, _ = self.run_engine(
            [
                ce(at(9, 16, 0), "169", ask="173", sequence=1),
                ce(at(9, 16, 1), "171", ask="175", sequence=2),
            ],
            clock=at(9, 16, 2),
        )
        signals = [a for a in result["actions"] if a["type"] == "SIGNAL"]
        self.assertEqual(signals[-1]["kind"], "CROSS")
        self.assertIsNotNone(engine.state["active_position"])

    def test_duplicate_replay_is_idempotent(self):
        instance = self.make_instance()
        provider = IndexFixtureMarketDataProvider()
        state = _new_state()
        event = ce(at(9, 16, 5), "171", ask="175")
        engine = IndexAvgEngine(
            instance=instance, provider=provider, state=state, config=instance.config
        )
        engine.run([event], clock=at(9, 16, 10))
        engine.run([event], clock=at(9, 16, 10))
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 1)
        self.assertEqual(engine.state["attempts"]["CE"], 1)

    def test_out_of_order_tick_ignored(self):
        instance = self.make_instance()
        engine = IndexAvgEngine(
            instance=instance,
            provider=IndexFixtureMarketDataProvider(),
            state=_new_state(),
            config=instance.config,
        )
        engine.run([ce(at(9, 16, 5), "171", ask="175")], clock=at(9, 16, 10))
        result = engine.run(
            [ce(at(9, 15, 0), "169", ask="173")], clock=at(9, 16, 11)
        )
        self.assertIn(
            "OUT_OF_ORDER_IGNORED", [a["type"] for a in result["actions"]]
        )
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 1)

    def test_unknown_instrument_ignored(self):
        engine, result, _ = self.run_engine(
            [make_event("NFO:UNKNOWN", at(9, 16, 5), "100", ask="101")],
            clock=at(9, 16, 10),
        )
        self.assertIn("IGNORED_UNKNOWN", [a["type"] for a in result["actions"]])

    def test_outside_entry_window_no_signal(self):
        engine, result, _ = self.run_engine(
            [ce(at(15, 16, 0), "171", ask="175")], clock=at(15, 16, 1)
        )
        self.assertNotIn("SIGNAL", [a["type"] for a in result["actions"]])
        self.assertIsNone(engine.state["active_position"])

    def test_missing_ask_falls_back_to_quote(self):
        engine, result, _ = self.run_engine(
            [ce(at(9, 16, 5), "171")], clock=at(9, 16, 10)
        )
        self.assertIn("ENTRY", [a["type"] for a in result["actions"]])
        self.assertEqual(
            Decimal(engine.state["active_position"]["entry_price"]), Decimal("175.05")
        )

    def test_no_valid_ask_skips_entry_without_order(self):
        provider = IndexFixtureMarketDataProvider()
        provider.set_quotes(
            {
                CE_ID: Quote(
                    instrument_id=CE_ID,
                    timestamp=FIXED_QUOTE_TS,
                    last_price=Decimal("175"),
                    best_bid=Decimal("174"),
                    best_ask=Decimal("0"),
                    is_synthetic=True,
                )
            }
        )
        engine, result, _ = self.run_engine(
            [ce(at(9, 16, 5), "171")], clock=at(9, 16, 10), provider=provider
        )
        self.assertIn("ENTRY_SKIPPED", [a["type"] for a in result["actions"]])
        self.assertFalse(PaperOrder.objects.filter(user=self.user).exists())
