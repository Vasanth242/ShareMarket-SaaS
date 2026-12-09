from __future__ import annotations

from apps.execution.models import PaperOrder
from apps.instances import services as instance_services
from apps.strategy_runtime.paper_session import PaperTask, run_paper_session
from apps.strategy_runtime.tests.base import CoexistenceBase, ST_DAY
from apps.strategy_index.tests.factories import at as index_at, ce as index_ce


class RecoveryTests(CoexistenceBase):
    def test_both_active_trades_recover_without_duplicates(self):
        st = self.ready_st()
        index = self.ready_index()
        tasks = [self.st_task(st), self.index_task(index)]
        run_paper_session(tasks)
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 2)

        # New session (simulated restart) with later, non-entry events.
        st_later = PaperTask(kind="st", instance=st, at=index_at(10, 0, 0, day=ST_DAY))
        index_later = PaperTask(
            kind="index",
            instance=index,
            events=[index_ce(index_at(9, 50, 0), "180", sequence=2)],
            clock=index_at(9, 50, 1),
        )
        results = run_paper_session([st_later, index_later])
        self.assertTrue(all(r["ok"] for r in results), results)
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 2)

        st_state = instance_services.get_state(st, "st", "engine").value
        index_state = instance_services.get_state(index, "index", "engine").value
        self.assertIn("NSE:DEMO-EQ", st_state["live_trades"])
        self.assertIsNotNone(index_state["active_position"])
        self.assertEqual(index_state["attempts"]["CE"], 1)

    def test_completed_state_is_not_reopened_by_replay(self):
        st = self.ready_st()
        run_paper_session([self.st_task(st)])
        # A later step is enough to prove replay does not reopen an entry.
        run_paper_session(
            [PaperTask(kind="st", instance=st, at=index_at(10, 0, 0, day=ST_DAY))]
        )
        run_paper_session([self.st_task(st)])
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 1)
