"""Read-only export/snapshot tests with a fake broker."""
from __future__ import annotations

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from reconcile.export_state import export_state
from reconcile.snapshot import ReconcileError, build_snapshot, verify_snapshot


class FakeBroker:
    def __init__(self):
        self.calls = []

    def positions(self):
        self.calls.append("positions")
        return [{"tradingsymbol": "NIFTY", "quantity": 50}]

    def orders(self):
        self.calls.append("orders")
        return [{"order_id": "SL1", "status": "TRIGGER PENDING"}]

    def place_order(self, **kwargs):
        raise AssertionError("order call must not happen")


class ReconcileTests(unittest.TestCase):
    def test_export_and_signed_snapshot(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "source"
            export = root / "export"
            source.mkdir()
            (source / "tool_positions_today.json").write_text(
                json.dumps({"positions": {}}), encoding="utf-8"
            )
            (source / "daily_entry_lock.sqlite3").write_bytes(b"sqlite")
            (source / "auth_scanner.lock").write_text("123", encoding="utf-8")
            manifest = export_state(source, export)
            self.assertTrue(manifest["complete"])
            self.assertTrue((export / "export-manifest.json").is_file())

            broker = FakeBroker()
            snapshot = build_snapshot(
                export_dir=export,
                broker=broker,
                account_ref="ST-1",
                key=b"key",
                key_id="k1",
                output=root / "snapshot.json",
                now=datetime(2026, 12, 12, tzinfo=timezone.utc),
            )
            self.assertEqual(snapshot["account_ref"], "ST-1")
            self.assertEqual(broker.calls, ["positions", "orders"])
            self.assertTrue(snapshot["signature"])
            seen = set()
            verify_snapshot(
                snapshot,
                key=b"key",
                key_id="k1",
                approved_account="ST-1",
                seen=seen,
                now=datetime(2026, 12, 12, tzinfo=timezone.utc),
            )
            with self.assertRaises(ReconcileError):
                verify_snapshot(
                    snapshot,
                    key=b"key",
                    key_id="k1",
                    approved_account="OTHER",
                    seen=seen,
                    now=datetime(2026, 12, 12, tzinfo=timezone.utc),
                )
            with self.assertRaises(ReconcileError):
                verify_snapshot(
                    snapshot,
                    key=b"key",
                    key_id="k1",
                    approved_account="ST-1",
                    seen=seen,
                    now=datetime(2026, 12, 12, tzinfo=timezone.utc),
                )

    def test_incomplete_export_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            export = root / "export"
            export.mkdir()
            with self.assertRaises(Exception):
                build_snapshot(
                    export_dir=export,
                    broker=FakeBroker(),
                    account_ref="ST-1",
                    key=b"key",
                    key_id="k1",
                    output=root / "snapshot.json",
                )
