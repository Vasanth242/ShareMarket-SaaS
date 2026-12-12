"""Separate PAPER ingestion/API tests."""
from __future__ import annotations

import json
import tempfile
import uuid
from io import StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.tests.base import seed_rbac
from apps.index_paper.ingest import (
    IndexPaperOwnerMissing,
    apply_event,
    ingest_spool,
)
from apps.index_paper.models import (
    IndexPaperEvent,
    IndexPaperIngestionState,
    IndexPaperOrder,
    IndexPaperPosition,
    IndexPaperTrade,
)
from apps.integration.models import STEvent, STExecution
from apps.permissions.services import assign_role
from apps.plugins.registry import get_registry

User = get_user_model()


def event(event_type="POSITION_SNAPSHOT", **overrides):
    now = timezone.now()
    data = {
        "event_id": uuid.uuid4().hex,
        "event_type": event_type,
        "symbol": "NIFTY24DEC24050CE",
        "side": "LONG",
        "status": "OPEN",
        "timestamp_utc": now.isoformat(),
        "trading_date": now.date().isoformat(),
        "order_id": "",
        "position_id": "paper:2026-12-12:NIFTY24DEC24050CE",
        "provenance": "paper_simulated",
        "payload": {
            "quantity": "50",
            "remaining_quantity": "50",
            "entry_price": "175",
            "current_price": "180",
            "stop_price": "150",
        },
    }
    data.update(overrides)
    return data


class PaperIngestTests(TestCase):
    def setUp(self):
        email = f"spool-{self._testMethodName}@example.com"
        self.owner = User.objects.create_user(
            username=email, email=email, password="StrongPassw0rd!123"
        )
        self.owner_override = override_settings(INDEX_PAPER_OWNER_EMAIL=email)
        self.owner_override.enable()
        self.addCleanup(self.owner_override.disable)

    def test_plugin_is_registered_and_independent(self):
        record = get_registry().get("index-avg-paper")
        self.assertEqual(record.metadata.name, "Index-avg — PAPER Trading")
        self.assertNotEqual(record.metadata.strategy_slug, "index-avg")

    def test_position_is_distinct_from_live_tables(self):
        apply_event(event())
        self.assertEqual(IndexPaperPosition.objects.count(), 1)
        self.assertEqual(STEvent.objects.count(), 0)
        self.assertEqual(STExecution.objects.count(), 0)

    def test_duplicate_event_and_order_are_idempotent(self):
        payload = event("ORDER", order_id="paper-order-1")
        self.assertTrue(apply_event(payload))
        self.assertFalse(apply_event(payload))
        self.assertEqual(IndexPaperEvent.objects.count(), 1)
        self.assertEqual(IndexPaperOrder.objects.count(), 1)

    def test_trade_is_paper_only(self):
        apply_event(
            event(
                "TRADE_CLOSED",
                payload={
                    "trade_id": "paper-trade-1",
                    "quantity": "50",
                    "entry_price": "175",
                    "exit_price": "185",
                    "realized_pnl": "500",
                    "exit_reason": "TRAILING_STOP",
                    "closed_at": timezone.now().isoformat(),
                },
            )
        )
        trade = IndexPaperTrade.objects.get()
        self.assertEqual(str(trade.realized_pnl), "500.0000")
        self.assertEqual(trade.provenance, "paper_simulated")
        self.assertEqual(STExecution.objects.count(), 0)

    def test_partial_reconciliation_status_is_preserved(self):
        apply_event(
            event(
                "PARTIAL_FILL",
                status="RECONCILIATION_REQUIRED",
                payload={
                    "position_status": "RECONCILIATION_REQUIRED",
                    "quantity": "100",
                    "remaining_quantity": "60",
                    "filled_quantity": "40",
                    "entry_price": "175",
                },
            )
        )
        pos = IndexPaperPosition.objects.get()
        self.assertEqual(pos.status, "RECONCILIATION_REQUIRED")
        self.assertEqual(str(pos.remaining_quantity), "60.0000")

    def test_spool_offset_and_malformed_quarantine(self):
        with tempfile.TemporaryDirectory() as tmp:
            spool = Path(tmp)
            good = event()
            (spool / "index-paper-2026-12-12.jsonl").write_text(
                "{bad json}\n" + json.dumps(good) + "\n", encoding="utf-8"
            )
            result = ingest_spool(spool)
            self.assertEqual(result["files"][0]["quarantined"], 1)
            self.assertEqual(result["files"][0]["processed"], 1)
            self.assertEqual(IndexPaperIngestionState.objects.count(), 1)

    def test_incomplete_tail_not_consumed(self):
        with tempfile.TemporaryDirectory() as tmp:
            spool = Path(tmp)
            payload = event()
            encoded = json.dumps(payload)
            path = spool / "index-paper-2026-12-12.jsonl"
            path.write_text(encoded[:-4], encoding="utf-8")
            ingest_spool(spool)
            self.assertEqual(IndexPaperEvent.objects.count(), 0)
            with path.open("a", encoding="utf-8") as handle:
                handle.write(encoded[-4:] + "\n")
            ingest_spool(spool)
            self.assertEqual(IndexPaperEvent.objects.count(), 1)

    def test_management_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            spool = Path(tmp)
            (spool / "index-paper-2026-12-12.jsonl").write_text(
                json.dumps(event()) + "\n", encoding="utf-8"
            )
            out = StringIO()
            call_command("ingest_index_paper_telemetry", spool=str(spool), stdout=out)
            self.assertIn("processed", out.getvalue())

    @override_settings(INDEX_PAPER_OWNER_EMAIL="")
    def test_ingestion_fails_closed_without_owner(self):
        with tempfile.TemporaryDirectory() as tmp:
            spool = Path(tmp)
            (spool / "index-paper-2026-12-12.jsonl").write_text(
                json.dumps(event()) + "\n", encoding="utf-8"
            )
            with self.assertRaises(IndexPaperOwnerMissing):
                ingest_spool(spool)
            self.assertEqual(IndexPaperEvent.objects.count(), 0)


class PaperApiTests(TestCase):
    def setUp(self):
        cache.clear()
        seed_rbac()
        self.user = User.objects.create_user(
            username="paper@example.com",
            email="paper@example.com",
            password="StrongPassw0rd!123",
        )
        assign_role(self.user, "user")
        self.client = APIClient()
        apply_event(event(), owner=self.user)
        apply_event(
            event(
                "TRADE_CLOSED",
                payload={
                    "trade_id": "paper-trade-api",
                    "quantity": "50",
                    "entry_price": "175",
                    "exit_price": "185",
                    "realized_pnl": "500",
                    "closed_at": timezone.now().isoformat(),
                },
            ),
            owner=self.user,
        )
        apply_event(event(position_id="paper-open-2", symbol="NIFTY24DEC24050PE"), owner=self.user)

    def test_requires_authentication(self):
        self.assertIn(
            self.client.get("/api/v1/index-paper/overview/").status_code,
            (401, 403),
        )

    def test_overview_and_positions(self):
        self.client.force_authenticate(self.user)
        overview = self.client.get("/api/v1/index-paper/overview/")
        self.assertEqual(overview.status_code, 200)
        body = overview.json()
        self.assertEqual(body["provenance"], "paper_simulated")
        self.assertEqual(body["realized_pnl"], "500.0000")
        positions = self.client.get("/api/v1/index-paper/positions/").json()
        self.assertEqual(len(positions["results"]), 1)

    def test_ingest_endpoint_requires_manager(self):
        self.client.force_authenticate(self.user)
        # The normal user role lacks integration.manage; the endpoint must not
        # be a hidden-button-only control.
        self.assertEqual(self.client.post("/api/v1/index-paper/ingest/").status_code, 403)
