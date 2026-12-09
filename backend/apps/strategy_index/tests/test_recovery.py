from __future__ import annotations

from decimal import Decimal

from apps.execution.models import PaperOrder
from apps.audit.models import AuditRecord
from apps.instances import services as instance_services
from apps.strategy_index.engine import IndexAvgEngine, _new_state, run_batch
from apps.strategy_index.provider import IndexFixtureMarketDataProvider
from apps.strategy_index.tests.base import IndexTestCase
from apps.strategy_index.tests.factories import at, ce

from datetime import date


class RecoveryTests(IndexTestCase):
    def running(self):
        instance = self.make_instance()
        instance_services.start_instance(instance)
        return instance

    def entry_event(self):
        return ce(at(9, 16, 5), "171", ask="175", sequence=1)

    def test_repeated_replay_is_idempotent(self):
        instance = self.running()
        run_batch(instance, [self.entry_event()], clock=at(9, 16, 10))
        run_batch(instance, [self.entry_event()], clock=at(9, 16, 10))
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 1)
        state = instance_services.get_state(instance, "index", "engine").value
        self.assertIsNotNone(state["active_position"])
        self.assertEqual(state["attempts"]["CE"], 1)

    def test_crash_before_state_save_is_idempotent(self):
        instance = self.running()
        engine = IndexAvgEngine(
            instance=instance,
            provider=IndexFixtureMarketDataProvider(),
            state=_new_state(),
            config=instance.config,
        )
        engine.run([self.entry_event()], clock=at(9, 16, 10))
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 1)
        # No state was persisted; recover from the existing order via the stable key.
        run_batch(instance, [self.entry_event()], clock=at(9, 16, 10))
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 1)
        state = instance_services.get_state(instance, "index", "engine").value
        self.assertIsNotNone(state["active_position"])

    def test_restart_preserves_trailing_stop(self):
        instance = self.running()
        run_batch(
            instance,
            [
                self.entry_event(),
                ce(at(9, 20, 0), "200", sequence=2),
                ce(at(9, 30, 0), "220", sequence=3),
            ],
            clock=at(9, 30, 1),
        )
        state = instance_services.get_state(instance, "index", "engine").value
        self.assertEqual(Decimal(state["active_position"]["stop_price"]), Decimal("195"))
        run_batch(
            instance,
            [ce(at(9, 40, 0), "190", sequence=4)],
            clock=at(9, 40, 1),
        )
        state = instance_services.get_state(instance, "index", "engine").value
        self.assertIsNone(state["active_position"])
        self.assertEqual(state["completed"][-1]["reason"], "TRAILING_STOP")
        self.assertEqual(Decimal(state["completed"][-1]["exit_price"]), Decimal("195"))

    def test_date_rollover_flattens_position(self):
        instance = self.running()
        run_batch(instance, [self.entry_event()], clock=at(9, 16, 10))
        next_day = date(2026, 12, 1)
        run_batch(
            instance,
            [ce(at(9, 16, 5, day=next_day), "230", ask="230.05", sequence=1)],
            clock=at(9, 16, 10, day=next_day),
        )
        state = instance_services.get_state(instance, "index", "engine").value
        self.assertEqual(state["trade_date"], "2026-12-01")
        self.assertIsNone(state["active_position"])
        self.assertTrue(state["prepared"])
        rollover = AuditRecord.objects.filter(event="index.exit").last()
        self.assertIsNotNone(rollover)
        self.assertEqual(rollover.metadata.get("reason"), "DATE_ROLLOVER")
