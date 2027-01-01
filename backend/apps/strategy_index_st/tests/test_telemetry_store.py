from __future__ import annotations

import json
import tempfile
from pathlib import Path

from django.test import SimpleTestCase

from apps.strategy_index_st.runtime_source.papertrader.store import Store


class TelemetryStoreTests(SimpleTestCase):
    def test_event_is_persisted_then_exported_once(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "trading.db"
            spool = Path(tmp) / "telemetry.jsonl"
            store = Store(str(db), telemetry_path=str(spool))
            event_id = store.event(
                "2026-12-21T09:15:00+05:30",
                "NIFTY",
                "trade-1",
                "ENTRY",
                "paper entry",
            )
            self.assertTrue(event_id)
            lines = spool.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 1)
            record = json.loads(lines[0])
            self.assertEqual(record["event_id"], event_id)
            self.assertEqual(record["event_type"], "ENTRY")
            self.assertEqual(record["strategy_id"], "index-st")
            self.assertEqual(record["index_name"], "NIFTY")
            self.assertEqual(store.export_pending(), 0)
            store.close()

            reopened = Store(str(db), telemetry_path=str(spool))
            self.assertEqual(reopened.export_pending(), 0)
            self.assertEqual(len(spool.read_text(encoding="utf-8").splitlines()), 1)
            reopened.close()

    def test_export_failure_keeps_event_pending_for_retry(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "trading.db"
            spool = Path(tmp) / "telemetry.jsonl"
            store = Store(str(db), telemetry_path=str(spool))
            store.telemetry.path = None
            event_id = store.event(
                "2026-12-21T09:15:00+05:30", "NIFTY", None, "SIGNAL", "setup"
            )
            self.assertTrue(event_id)
            self.assertFalse(spool.exists())
            store.telemetry.path = spool
            self.assertEqual(store.export_pending(), 1)
            self.assertTrue(spool.exists())
            store.close()
