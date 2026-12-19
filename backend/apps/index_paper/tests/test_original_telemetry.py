"""Original-adapter telemetry schema -> Django ingestion integration."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from rest_framework.test import APIClient

from apps.accounts.tests.base import seed_rbac
from apps.index_paper.ingest import apply_event
from apps.index_paper.models import IndexPaperPosition, IndexPaperTrade
from apps.permissions.services import assign_role

sys.path.insert(0, str(Path(__file__).parents[4] / "Index-avg"))
try:
    from original_plugin.telemetry import TelemetryWriter  # noqa: E402
    EXTERNAL_ORIGINAL_PLUGIN = True
except ImportError:  # clean CI checkout does not contain the nested Index-avg repo
    TelemetryWriter = None  # type: ignore[assignment]
    EXTERNAL_ORIGINAL_PLUGIN = False


@unittest.skipUnless(
    EXTERNAL_ORIGINAL_PLUGIN,
    "external Index-avg source is not present in this checkout",
)
class OriginalTelemetryIngestTests(TestCase):
    def test_position_and_trade_events_ingest(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "telemetry.jsonl"
            writer = TelemetryWriter(path)
            writer.emit(
                event_type="POSITION_SNAPSHOT",
                engine="NIFTY",
                symbol="NIFTY24DEC24050CE",
                side="CE",
                status="OPEN",
                trade_id="trade-1",
                position_id="indexavg:NIFTY:trade-1",
                payload={
                    "quantity": 50,
                    "remaining_quantity": 50,
                    "entry_price": 175,
                    "stop_price": 150,
                    "position_status": "OPEN",
                },
            )
            writer.emit(
                event_type="TRADE_CLOSED",
                engine="NIFTY",
                symbol="NIFTY24DEC24050CE",
                side="CE",
                status="CLOSED",
                trade_id="trade-1",
                position_id="indexavg:NIFTY:trade-1",
                payload={
                    "trade_id": "trade-1",
                    "quantity": 50,
                    "entry_price": 175,
                    "exit_price": 185,
                    "realized_pnl": 500,
                    "exit_reason": "TRAILING_SL",
                },
            )
            for line in path.read_text(encoding="utf-8").splitlines():
                apply_event(json.loads(line))
        position = IndexPaperPosition.objects.get(position_id="indexavg:NIFTY:trade-1")
        self.assertEqual(position.status, "CLOSED")
        self.assertEqual(IndexPaperTrade.objects.count(), 1)

    def test_api_serves_mirrored_position(self):
        cache.clear()
        seed_rbac()
        user = get_user_model().objects.create_user(
            username="index-original@example.com",
            email="index-original@example.com",
            password="StrongPassw0rd!123",
        )
        assign_role(user, "user")
        apply_event(
            {
                "event_id": "api-original-1",
                "event_type": "POSITION_SNAPSHOT",
                "symbol": "NIFTY24DEC24050CE",
                "side": "CE",
                "status": "OPEN",
                "timestamp_utc": "2026-12-12T09:31:00+05:30",
                "trading_date": "2026-12-12",
                "position_id": "indexavg:NIFTY:api-1",
                "provenance": "paper_simulated",
                "payload": {
                    "quantity": 50,
                    "remaining_quantity": 50,
                    "entry_price": 175,
                    "stop_price": 150,
                },
            },
            owner=user,
        )
        client = APIClient()
        client.force_authenticate(user)
        response = client.get("/api/v1/index-paper/positions/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["results"]), 1)
