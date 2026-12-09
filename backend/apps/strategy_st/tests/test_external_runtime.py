from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

from django.test import TestCase

from apps.integration.models import IntegrationEndpoint
from apps.integration.services import ingest_snapshot
from apps.integration.tests.test_adapter_bridge import adapter_payload, real_position
from apps.plugins.runtime import StrategyRuntimeError
from apps.strategy_st.dispatch import StDailyTouchRuntime

IST = ZoneInfo("Asia/Kolkata")


class StRuntimeDispatchTests(TestCase):
    def instance(self, mode):
        return SimpleNamespace(
            execution_mode=mode, plugin_id="st-daily-touch", pk="i1", status="RUNNING"
        )

    def test_live_mode_is_observation_only(self):
        IntegrationEndpoint.objects.create(name="st-local")
        result = StDailyTouchRuntime().run(self.instance("LIVE"), {"action": "status"})
        self.assertFalse(result["commands_enabled"])
        self.assertEqual(result["health"], "OK")

    def test_live_mode_rejects_step_command(self):
        with self.assertRaises(StrategyRuntimeError):
            StDailyTouchRuntime().run(
                self.instance("LIVE"),
                {"action": "step", "at": datetime(2026, 11, 28, 10, 0, tzinfo=IST)},
            )

    def test_live_status_reflects_ingested_positions(self):
        endpoint = IntegrationEndpoint.objects.create(name="st-local")
        ingest_snapshot(endpoint, adapter_payload(1, positions=[real_position()]))
        status = StDailyTouchRuntime().run(
            self.instance("LIVE"), {"action": "status"}
        )["status"]
        self.assertEqual(status["execution_mode"], "LIVE")
        self.assertEqual(status["positions"], 1)

    def test_unknown_mode_rejected(self):
        with self.assertRaises(StrategyRuntimeError):
            StDailyTouchRuntime().run(self.instance("SIMULATION"), {"action": "status"})
