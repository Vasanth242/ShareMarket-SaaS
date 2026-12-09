from __future__ import annotations

from apps.execution.models import PaperOrder
from apps.instances import services as instance_services
from apps.strategy_runtime.paper_session import run_paper_session
from apps.strategy_runtime.tests.base import CoexistenceBase


class FailureIsolationTests(CoexistenceBase):
    def test_st_failure_does_not_block_index(self):
        st = self.make_st_instance({"marketdata_provider": "missing-provider"})
        instance_services.start_instance(st)
        index = self.ready_index()
        results = run_paper_session([self.st_task(st), self.index_task(index)])
        self.assertFalse(results[0]["ok"])
        self.assertTrue(results[1]["ok"])
        st.refresh_from_db()
        index.refresh_from_db()
        self.assertEqual(st.health, "FAIL")
        self.assertEqual(index.health, "OK")
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 1)
        self.assertEqual(
            PaperOrder.objects.get(user=self.user).instance_id, index.pk
        )

    def test_index_day_skip_does_not_block_st(self):
        provider = self.missing_pe_provider()
        index = self.ready_index(provider=provider)
        st = self.ready_st()
        results = run_paper_session([self.index_task(index), self.st_task(st)])
        self.assertTrue(results[0]["ok"])
        self.assertEqual(results[0]["health"], "DEGRADED")
        self.assertTrue(results[1]["ok"])
        index.refresh_from_db()
        self.assertEqual(index.health, "DEGRADED")
        self.assertEqual(PaperOrder.objects.filter(user=self.user).count(), 1)
        self.assertEqual(
            PaperOrder.objects.get(user=self.user).instance_id, st.pk
        )

    def test_failure_audit_is_recorded(self):
        from apps.audit.models import AuditRecord

        st = self.make_st_instance({"marketdata_provider": "missing-provider"})
        instance_services.start_instance(st)
        run_paper_session([self.st_task(st)])
        self.assertTrue(
            AuditRecord.objects.filter(event="paper.session_error").exists()
        )
