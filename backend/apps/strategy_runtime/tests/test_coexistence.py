from __future__ import annotations

from decimal import Decimal

from apps.execution.models import OrderIntent, PaperOrder
from apps.instances import services as instance_services
from apps.portfolio import services as portfolio_services
from apps.strategy_runtime.paper_session import run_paper_session
from apps.strategy_runtime.tests.base import CoexistenceBase


class CoexistenceTests(CoexistenceBase):
    def test_st_and_index_run_in_same_session(self):
        st = self.ready_st()
        index = self.ready_index()
        results = run_paper_session([self.st_task(st), self.index_task(index)])
        self.assertTrue(all(r["ok"] for r in results), results)
        orders = PaperOrder.objects.filter(user=self.user)
        self.assertEqual(orders.count(), 2)
        self.assertEqual(
            {o.instance_id for o in orders}, {st.pk, index.pk}
        )
        self.assertEqual(
            {o.intent.strategy_slug for o in orders}, {"st-daily-touch", "index-avg"}
        )
        keys = set(
            OrderIntent.objects.filter(user=self.user).values_list(
                "idempotency_key", flat=True
            )
        )
        self.assertEqual(len(keys), 2)
        self.assertTrue(all(str(st.pk) in key or str(index.pk) in key for key in keys))
        st_state = instance_services.get_state(st, "st", "engine").value
        index_state = instance_services.get_state(index, "index", "engine").value
        self.assertIn("NSE:DEMO-EQ", st_state["live_trades"])
        self.assertIn("active_position", index_state)
        self.assertIsNotNone(index_state["active_position"])
        self.assertNotIn("active_position", st_state)

    def test_same_strategy_multiple_instances_are_independent(self):
        i1 = self.ready_index()
        i2 = self.ready_index()
        results = run_paper_session([self.index_task(i1), self.index_task(i2)])
        self.assertTrue(all(r["ok"] for r in results), results)
        orders = PaperOrder.objects.filter(user=self.user)
        self.assertEqual(orders.count(), 2)
        self.assertEqual({o.instance_id for o in orders}, {i1.pk, i2.pk})
        s1 = instance_services.get_state(i1, "index", "engine").value
        s2 = instance_services.get_state(i2, "index", "engine").value
        self.assertNotEqual(
            s1["active_position"]["entry_order_id"],
            s2["active_position"]["entry_order_id"],
        )

    def test_duplicate_session_replay_is_idempotent(self):
        st = self.ready_st()
        index = self.ready_index()
        tasks = [self.st_task(st), self.index_task(index)]
        run_paper_session(tasks)
        run_paper_session(tasks)
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 2)
        st_state = instance_services.get_state(st, "st", "engine").value
        index_state = instance_services.get_state(index, "index", "engine").value
        self.assertIn("NSE:DEMO-EQ", st_state["live_trades"])
        self.assertIsNotNone(index_state["active_position"])

    def test_portfolio_attribution_for_both_strategies(self):
        st = self.ready_st()
        index = self.ready_index()
        run_paper_session([self.st_task(st), self.index_task(index)])
        positions = portfolio_services.open_positions(self.user)
        self.assertEqual(len(positions), 2)
        self.assertEqual(
            {p["strategy_slug"] for p in positions}, {"st-daily-touch", "index-avg"}
        )
        self.assertEqual(
            {p["instance_name"] for p in positions}, {"ST instance", "Index instance"}
        )
        summary = portfolio_services.summary(self.user)
        self.assertEqual(summary["open_positions"], 2)
        self.assertGreater(Decimal(summary["gross_exposure"]), Decimal("0"))

    def test_index_and_st_namespace_state_isolated(self):
        st = self.ready_st()
        index = self.ready_index()
        run_paper_session([self.st_task(st), self.index_task(index)])
        st_state = instance_services.get_state(st, "st", "engine").value
        index_state = instance_services.get_state(index, "index", "engine").value
        self.assertIn("daily_st", st_state)
        self.assertNotIn("contracts", st_state)
        self.assertIn("contracts", index_state)
        self.assertNotIn("daily_st", index_state)
