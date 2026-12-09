from __future__ import annotations

from django.test import TestCase

from apps.integration.models import IntegrationEndpoint
from apps.integration.observability import integration_status, spool_status
from apps.integration.tests.test_adapter_bridge import adapter_payload, real_position
from apps.integration.services import ingest_snapshot


class ObservabilityTests(TestCase):
    def test_not_configured_when_no_endpoint(self):
        status = integration_status()
        self.assertEqual(status["integration"], "NOT_CONFIGURED")
        self.assertEqual(status["freshness"], "UNKNOWN")
        self.assertFalse(status["commands_enabled"])

    def test_reports_never_received_without_snapshot(self):
        endpoint = IntegrationEndpoint.objects.create(name="st-local")
        status = integration_status(endpoint)
        self.assertEqual(status["integration"], "NEVER_RECEIVED")
        self.assertEqual(status["positions"], 0)
        self.assertFalse(status["commands_enabled"])

    def test_reports_counts_and_freshness_after_ingest(self):
        endpoint = IntegrationEndpoint.objects.create(name="st-local")
        ingest_snapshot(
            endpoint,
            adapter_payload(
                1,
                positions=[
                    real_position(),
                    real_position(symbol="NSE:BBB", protection_state="UNPROTECTED"),
                ],
            ),
        )
        status = integration_status(endpoint)
        self.assertEqual(status["integration"], "OK")
        self.assertEqual(status["positions"], 2)
        self.assertEqual(status["open_positions"], 2)
        self.assertEqual(status["unprotected_positions"], 1)
        self.assertEqual(status["execution_mode"], "LIVE")
        self.assertFalse(status["commands_enabled"])

    def test_spool_status_unavailable_without_files(self):
        status = spool_status()
        self.assertFalse(status["available"])
        self.assertIn("reason", status)
