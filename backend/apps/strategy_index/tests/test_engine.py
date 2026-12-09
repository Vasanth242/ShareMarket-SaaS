from __future__ import annotations

from decimal import Decimal

from apps.execution.models import PaperOrder
from apps.strategy_index.engine import IndexAvgEngine, _new_state
from apps.strategy_index.provider import IndexFixtureMarketDataProvider
from apps.strategy_index.tests.base import IndexTestCase
from apps.strategy_index.tests.factories import CE_ID, at, ce

from apps.audit.models import AuditRecord
from apps.notifications.models import NotificationEvent
from apps.risk.models import RiskConfiguration


class IndexEngineTests(IndexTestCase):
    def run_engine(self, events, *, clock, config=None, provider=None):
        instance = self.make_instance(config)
        engine = IndexAvgEngine(
            instance=instance,
            provider=provider or IndexFixtureMarketDataProvider(),
            state=_new_state(),
            config=instance.config,
        )
        result = engine.run(events, clock=clock)
        return engine, result

    def test_opening_tick_enters_paper_position(self):
        instance = self.make_instance()
        provider = IndexFixtureMarketDataProvider()
        engine = IndexAvgEngine(
            instance=instance,
            provider=provider,
            state=_new_state(),
            config=instance.config,
        )
        result = engine.run(
            [ce(at(9, 16, 5), "171", ask="175")], clock=at(9, 16, 10)
        )
        types = [a["type"] for a in result["actions"]]
        self.assertIn("READY", types)
        self.assertIn("SIGNAL", types)
        self.assertIn("ENTRY", types)
        position = engine.state["active_position"]
        self.assertIsNotNone(position)
        self.assertEqual(position["instrument_id"], CE_ID)
        self.assertEqual(position["quantity"], 50)
        self.assertEqual(Decimal(position["entry_price"]), Decimal("175"))
        self.assertEqual(Decimal(position["stop_price"]), Decimal("150"))
        self.assertEqual(engine.state["attempts"]["CE"], 1)
        order = PaperOrder.objects.get(user=self.user)
        self.assertEqual(order.status, PaperOrder.Status.FILLED)
        self.assertEqual(order.order_type, "LIMIT")
        self.assertTrue(AuditRecord.objects.filter(event="index.entry").exists())
        self.assertTrue(NotificationEvent.objects.filter(event_type="index.entry").exists())

    def test_ask_above_cap_rejects_entry(self):
        engine, result = self.run_engine(
            [ce(at(9, 16, 5), "171", ask="180")], clock=at(9, 16, 10)
        )
        self.assertIn("ENTRY_REJECTED", [a["type"] for a in result["actions"]])
        self.assertIsNone(engine.state["active_position"])
        self.assertFalse(PaperOrder.objects.filter(user=self.user).exists())

    def test_risk_rejection_creates_no_order(self):
        RiskConfiguration.objects.create(user=self.user, max_order_value=Decimal("1"))
        engine, result = self.run_engine(
            [ce(at(9, 16, 5), "171", ask="175")], clock=at(9, 16, 10)
        )
        self.assertIn("REJECTED", [a["type"] for a in result["actions"]])
        self.assertIsNone(engine.state["active_position"])
        self.assertFalse(PaperOrder.objects.filter(user=self.user).exists())

    def test_t1_trailing_and_stop_exit(self):
        engine, result = self.run_engine(
            [
                ce(at(9, 16, 5), "171", ask="175", sequence=1),
                ce(at(9, 20, 0), "200", ask="200.05", sequence=2),
                ce(at(9, 30, 0), "220", ask="220.05", sequence=3),
                ce(at(9, 40, 0), "240", ask="240.05", sequence=4),
                ce(at(9, 50, 0), "210", ask="210.05", sequence=5),
            ],
            clock=at(9, 50, 1),
        )
        types = [a["type"] for a in result["actions"]]
        self.assertIn("T1", types)
        self.assertIn("TRAILING", types)
        self.assertIn("EXIT", types)
        self.assertIsNone(engine.state["active_position"])
        self.assertTrue(engine.state["t1_hit_today"])
        self.assertEqual(engine.state["completed"][-1]["reason"], "TRAILING_STOP")
        self.assertEqual(Decimal(engine.state["completed"][-1]["exit_price"]), Decimal("215"))
        orders = PaperOrder.objects.filter(user=self.user).order_by("created_at")
        self.assertEqual(orders.count(), 2)
        self.assertEqual(orders.last().order_type, "SL")
        self.assertEqual(orders.last().price, Decimal("215"))

    def test_initial_stop_loss_exit(self):
        engine, result = self.run_engine(
            [
                ce(at(9, 16, 5), "171", ask="175", sequence=1),
                ce(at(9, 20, 0), "149", sequence=2),
            ],
            clock=at(9, 20, 1),
        )
        self.assertIn("EXIT", [a["type"] for a in result["actions"]])
        self.assertEqual(engine.state["completed"][-1]["reason"], "TRAILING_STOP")
        self.assertEqual(Decimal(engine.state["completed"][-1]["exit_price"]), Decimal("150"))

    def test_forced_exit_at_1535(self):
        engine, result = self.run_engine(
            [
                ce(at(9, 16, 5), "171", ask="175", sequence=1),
                ce(at(15, 35, 0), "230", ask="230.05", sequence=2),
            ],
            clock=at(15, 35, 1),
        )
        self.assertIn("EXIT", [a["type"] for a in result["actions"]])
        self.assertIsNone(engine.state["active_position"])
        self.assertEqual(
            engine.state["completed"][-1]["reason"], "FORCED_EXIT_15:35_IST"
        )
        self.assertEqual(Decimal(engine.state["completed"][-1]["exit_price"]), Decimal("230"))

    def test_t1_blocks_further_entries(self):
        engine, result = self.run_engine(
            [
                ce(at(9, 16, 5), "171", ask="175", sequence=1),
                ce(at(9, 20, 0), "200", ask="200.05", sequence=2),
                ce(at(9, 30, 0), "149", sequence=3),
                ce(at(9, 40, 0), "169", sequence=4),
                ce(at(9, 41, 0), "171", ask="175", sequence=5),
            ],
            clock=at(9, 41, 1),
        )
        self.assertTrue(engine.state["t1_hit_today"])
        self.assertIsNone(engine.state["active_position"])
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 2)

    def test_attempts_limit_after_non_t1_exits(self):
        engine, result = self.run_engine(
            [
                ce(at(9, 16, 5), "171", ask="175", sequence=1),
                ce(at(9, 20, 0), "149", sequence=2),
                ce(at(9, 30, 0), "169", sequence=3),
                ce(at(9, 31, 0), "171", ask="175", sequence=4),
                ce(at(9, 40, 0), "149", sequence=5),
                ce(at(9, 50, 0), "169", sequence=6),
                ce(at(9, 51, 0), "171", ask="175", sequence=7),
            ],
            clock=at(9, 51, 1),
        )
        self.assertEqual(engine.state["attempts"]["CE"], 2)
        self.assertIsNone(engine.state["active_position"])
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 4)

