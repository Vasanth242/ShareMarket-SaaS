from __future__ import annotations

import ast
import json
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from apps.notifications.models import NotificationOutbox
from apps.strategy_index_st.ingest import (
    IndexSTOwnerMissing,
    apply_event,
    ingest_spool,
)
from apps.strategy_index_st.models import IndexSTEvent, IndexSTQuarantine


def event(event_id="evt-1", event_type="ENTRY"):
    return {
        "event_id": event_id,
        "timestamp_utc": "2026-12-21T04:00:00+00:00",
        "timestamp_ist": "2026-12-21T09:30:00+05:30",
        "strategy_id": "index-st",
        "event_type": event_type,
        "index_name": "NIFTY",
        "trade_id": "trade-1",
        "message": "PAPER ENTRY NIFTY CE",
        "payload": {"message": "PAPER ENTRY NIFTY CE"},
    }


@override_settings(
    INDEX_ST_NOTIFICATIONS_ENABLED=True,
    INDEX_ST_OWNER_EMAIL="index-st@example.com",
)
class IndexSTIngestTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(
            username="index-st@example.com",
            email="index-st@example.com",
            password="StrongPassw0rd!123",
        )

    def test_ingest_creates_owned_paper_notification_and_deduplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            spool = Path(tmp)
            (spool / "index-st-telemetry.jsonl").write_text(
                json.dumps(event()) + "\n", encoding="utf-8"
            )
            with self.captureOnCommitCallbacks(execute=True):
                result = ingest_spool(spool)
            self.assertEqual(result["files"][0]["processed"], 1)
            self.assertEqual(IndexSTEvent.objects.count(), 1)
            row = NotificationOutbox.objects.get()
            self.assertEqual(row.event.event_type, "index_st.entry")
            self.assertEqual(row.event.user_id, self.owner.pk)
            self.assertEqual(row.event.strategy_name, "Index-ST")
            self.assertEqual(row.event.trading_mode, "PAPER")
            with self.captureOnCommitCallbacks(execute=True):
                duplicate = ingest_spool(spool)
            self.assertEqual(duplicate["files"][0]["processed"], 0)
            self.assertEqual(NotificationOutbox.objects.count(), 1)

    def test_malformed_record_is_quarantined_and_offset_advances(self):
        with tempfile.TemporaryDirectory() as tmp:
            spool = Path(tmp)
            path = spool / "index-st-telemetry.jsonl"
            path.write_text("not-json\n" + json.dumps(event("evt-2")) + "\n", encoding="utf-8")
            with self.captureOnCommitCallbacks(execute=True):
                result = ingest_spool(spool)
            self.assertEqual(result["files"][0]["quarantined"], 1)
            self.assertEqual(result["files"][0]["processed"], 1)
            self.assertEqual(IndexSTQuarantine.objects.count(), 1)

    def test_owner_is_required_before_notification_enqueue(self):
        with override_settings(INDEX_ST_OWNER_EMAIL=""):
            with self.assertRaises(IndexSTOwnerMissing):
                apply_event(event("evt-3"))
        self.assertEqual(IndexSTEvent.objects.count(), 0)

    def test_market_and_recovery_events_have_correct_strategy_metadata(self):
        with self.captureOnCommitCallbacks(execute=True):
            apply_event(event("evt-4", "MARKET_DATA_ERROR"))
            apply_event(event("evt-5", "TARGET_3"))
        rows = {
            row.event.event_type: row.event
            for row in NotificationOutbox.objects.select_related("event")
        }
        self.assertEqual(rows["index_st.market_data_error"].severity, "ERROR")
        self.assertEqual(rows["index_st.target_3"].severity, "SUCCESS")
        self.assertEqual(rows["index_st.target_3"].strategy_slug, "index-st-paper")


class IndexSTOrderCapabilityTests(TestCase):
    def test_runtime_has_no_order_placement_calls(self):
        source = Path(__file__).resolve().parents[1] / "runtime_source"
        forbidden = {
            "place_order",
            "modify_order",
            "cancel_order",
            "place_market_order",
            "place_limit_order",
            "order_place",
        }
        offenders = []
        for path in source.rglob("*.py"):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    name = ""
                    if isinstance(node.func, ast.Name):
                        name = node.func.id
                    elif isinstance(node.func, ast.Attribute):
                        name = node.func.attr
                    if name in forbidden:
                        offenders.append(f"{path.name}:{name}")
        self.assertEqual(offenders, [])
