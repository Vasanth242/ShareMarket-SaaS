from __future__ import annotations

from apps.instances import services as instance_services
from apps.marketdata.registry import get_marketdata_registry
from apps.core.tests.phase8_base import Phase8TestCase
from apps.strategy_st.engine import StrategyError, run_step
from apps.strategy_st.tests.base import StStrategyTestCase
from datetime import datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")


class StRunStepTests(StStrategyTestCase):
    def test_step_requires_running_instance(self):
        instance = self.make_instance({"marketdata_provider": "fixture"})
        at = datetime(2026, 1, 5, 9, 45, tzinfo=IST)
        with self.assertRaises(StrategyError):
            run_step(instance, at)


class StApiTests(StStrategyTestCase):
    def _create_running(self):
        instance = self.make_instance({"marketdata_provider": "fixture"})
        instance_services.start_instance(instance)
        return instance

    def test_requires_auth(self):
        self.assertEqual(
            self.client.post("/api/v1/strategy-st/instances/00000000-0000-0000-0000-000000000000/step/").status_code,
            401,
        )

    def test_step_and_snapshot(self):
        instance = self._create_running()
        access = self.login_access("p8@example.com")
        resp = self.client.post(
            f"/api/v1/strategy-st/instances/{instance.pk}/step/",
            {"at": "2026-01-05T09:45:00+05:30"},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertIn("actions", resp.json())
        snap = self.client.get(
            f"/api/v1/strategy-st/instances/{instance.pk}/snapshot/",
            **self.auth(access),
        )
        self.assertEqual(snap.status_code, 200)
        self.assertEqual(snap.json()["instance_id"], str(instance.pk))
        self.assertGreaterEqual(snap.json()["state_version"], 1)

    def test_step_on_non_running_400(self):
        instance = self.make_instance({"marketdata_provider": "fixture"})
        access = self.login_access("p8@example.com")
        resp = self.client.post(
            f"/api/v1/strategy-st/instances/{instance.pk}/step/",
            {"at": "2026-01-05T09:45:00+05:30"},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 400)

    def test_idor_404(self):
        from apps.instances.models import StrategyInstance
        from apps.strategy_st.config import DEFAULT_CONFIG

        other = StrategyInstance.objects.create(
            user=self.other,
            strategy=self.st_strategy,
            plugin_id="st-daily-touch",
            name="other",
            config=dict(DEFAULT_CONFIG),
            status=StrategyInstance.Status.RUNNING,
        )
        access = self.login_access("p8@example.com")
        resp = self.client.post(
            f"/api/v1/strategy-st/instances/{other.pk}/step/",
            {"at": "2026-01-05T09:45:00+05:30"},
            content_type="application/json",
            **self.auth(access),
        )
        self.assertEqual(resp.status_code, 404)
