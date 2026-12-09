from __future__ import annotations

import time

from apps.execution.models import PaperOrder
from apps.strategy_runtime.paper_session import run_paper_session
from apps.strategy_runtime.tests.base import CoexistenceBase
from apps.strategy_index.tests.factories import at as index_at, ce as index_ce


class PerformanceTests(CoexistenceBase):
    def test_four_instance_sequential_session(self):
        st1 = self.ready_st()
        st2 = self.ready_st()
        index1 = self.ready_index()
        index2 = self.ready_index()
        ticks = [index_ce(index_at(9, 45, 5), "171", ask="175", sequence=1)]
        ticks += [
            index_ce(index_at(9, 46, second), "176", sequence=second + 2)
            for second in range(20)
        ]
        tasks = [
            self.st_task(st1),
            self.index_task(index1, events=ticks, clock=index_at(10, 0)),
            self.st_task(st2),
            self.index_task(index2, events=ticks, clock=index_at(10, 0)),
        ]
        start = time.perf_counter()
        results = run_paper_session(tasks)
        elapsed = time.perf_counter() - start
        self.assertTrue(all(r["ok"] for r in results), results)
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 4)
        # Generous bound; actual duration is reported in the Phase 12 report.
        self.assertLess(elapsed, 30.0, f"4-instance session took {elapsed:.3f}s")
