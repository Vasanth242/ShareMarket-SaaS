"""Adapter tests (no Django, no network, no ST process)."""
from __future__ import annotations

import json
import os
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from integration_adapter.config import AdapterConfig
from integration_adapter.publish import canonical_sha256, next_sequence, prune, publish
from integration_adapter.snapshot import build_snapshot
from integration_adapter.sources import read_source


def write_json(path: Path, payload: dict) -> None:
    path.write_text(json.dumps(payload), encoding="utf-8")


class TempDirCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        self.st_dir = self.root / "st"
        self.spool = self.root / "spool"
        self.st_dir.mkdir()
        self.spool.mkdir()

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def config(self, **overrides) -> AdapterConfig:
        defaults = dict(st_dir=self.st_dir, spool_dir=self.spool)
        defaults.update(overrides)
        return AdapterConfig(**defaults)


class SourceReaderTests(TempDirCase):
    def test_reads_valid_json(self):
        write_json(self.st_dir / "ip_state.json", {"ip_match": True})
        result = read_source(self.st_dir / "ip_state.json", max_bytes=1024)
        self.assertTrue(result.ok)
        self.assertEqual(result.payload, {"ip_match": True})
        self.assertEqual(len(result.sha256), 64)

    def test_missing_file_reported_not_invented(self):
        result = read_source(self.st_dir / "missing.json", max_bytes=1024)
        self.assertFalse(result.ok)
        self.assertIsNone(result.payload)
        self.assertEqual(result.error, "missing")

    def test_corrupt_json_rejected(self):
        (self.st_dir / "bad.json").write_text("{not json", encoding="utf-8")
        result = read_source(self.st_dir / "bad.json", max_bytes=1024)
        self.assertFalse(result.ok)
        self.assertIn("invalid json", result.error)

    def test_size_limit_enforced(self):
        write_json(self.st_dir / "big.json", {"a": "x" * 500})
        result = read_source(self.st_dir / "big.json", max_bytes=10)
        self.assertFalse(result.ok)
        self.assertIn("size limit", result.error)

    def test_non_object_json_rejected(self):
        (self.st_dir / "list.json").write_text("[1,2,3]", encoding="utf-8")
        result = read_source(self.st_dir / "list.json", max_bytes=1024)
        self.assertFalse(result.ok)
        self.assertEqual(result.error, "not an object")

    def test_token_path_is_denied(self):
        config = self.config(allowed_sources=("tool_positions_today.json", "access_token.json"))
        with self.assertRaises(PermissionError):
            config.source_path("access_token.json")

    def test_unlisted_source_denied(self):
        config = self.config()
        with self.assertRaises(PermissionError):
            config.source_path("scanner.py")


class SnapshotTests(TempDirCase):
    def read_all(self):
        from integration_adapter.config import ALLOWED_SOURCES

        return {
            name: read_source(self.st_dir / name, max_bytes=65536)
            for name in ALLOWED_SOURCES
        }

    def test_normalizes_positions_and_never_claims_broker_verification(self):
        write_json(
            self.st_dir / "tool_positions_today.json",
            {
                "trading_date": "2026-11-28",
                "positions": {
                    "NSE:AAA": {
                        "side": "LONG",
                        "qty": 100,
                        "remaining_qty": 50,
                        "entry": 101.25,
                        "current_sl": 101.25,
                        "initial_sl": 99.1,
                        "target1": 103.0,
                        "target2": 106.0,
                        "partial_done": True,
                        "broker_order_id": "240101000001",
                        "broker_sl_order_id": "240101000002",
                    }
                },
            },
        )
        snapshot = build_snapshot(
            snapshot_id="11111111-1111-1111-1111-111111111111",
            sequence=1,
            source_instance="st-primary",
            sources=self.read_all(),
        )
        position = snapshot["positions"][0]
        self.assertEqual(position["symbol"], "NSE:AAA")
        self.assertEqual(position["original_qty"], "100.0")
        self.assertEqual(position["remaining_qty"], "50.0")
        self.assertEqual(position["strategy_sl"], "101.25")
        self.assertIsNone(position["broker_verified_sl"])
        self.assertEqual(position["t1_status"], "DONE")
        self.assertEqual(position["protection_state"], "UNKNOWN")
        self.assertEqual(snapshot["execution_mode"], "LIVE")
        self.assertEqual(snapshot["trading_date"], "2026-11-28")

    def test_missing_remaining_quantity_stays_null(self):
        write_json(
            self.st_dir / "tool_positions_today.json",
            {"positions": {"NSE:BBB": {"side": "LONG", "qty": 40, "entry": 10}}},
        )
        snapshot = build_snapshot(
            snapshot_id="22222222-2222-2222-2222-222222222222",
            sequence=2,
            source_instance="st-primary",
            sources=self.read_all(),
        )
        position = snapshot["positions"][0]
        self.assertIsNone(position["remaining_qty"])
        self.assertEqual(position["position_status"], "UNKNOWN")
        self.assertIsNone(position["filled_entry_qty"])

    def test_missing_files_are_degraded_not_fatal(self):
        snapshot = build_snapshot(
            snapshot_id="33333333-3333-3333-3333-333333333333",
            sequence=3,
            source_instance="st-primary",
            sources=self.read_all(),
        )
        self.assertEqual(snapshot["positions"], [])
        self.assertTrue(snapshot["degraded"])
        self.assertFalse(snapshot["service_status"]["state_present"])
        self.assertEqual(snapshot["orders"], [])


class PublishTests(TempDirCase):
    def snapshot(self, sequence: int) -> dict:
        return {
            "schema_version": "1.0",
            "snapshot_id": f"00000000-0000-0000-0000-{sequence:012d}",
            "sequence": sequence,
            "captured_at_utc": datetime.now(tz=timezone.utc).isoformat(),
            "positions": [],
        }

    def test_sequence_is_monotonic(self):
        self.assertEqual(next_sequence(self.spool), 1)
        publish(self.spool, self.snapshot(1))
        self.assertEqual(next_sequence(self.spool), 2)
        publish(self.spool, self.snapshot(2))
        self.assertEqual(next_sequence(self.spool), 3)

    def test_atomic_publish_leaves_no_temp_files(self):
        publish(self.spool, self.snapshot(1))
        names = sorted(p.name for p in self.spool.iterdir())
        self.assertFalse(any(name.endswith(".tmp") for name in names))
        self.assertIn("latest.json", names)

    def test_latest_pointer_matches_hash(self):
        payload = self.snapshot(1)
        publish(self.spool, payload)
        pointer = json.loads((self.spool / "latest.json").read_text(encoding="utf-8"))
        self.assertEqual(pointer["payload_sha256"], canonical_sha256(payload))
        self.assertEqual(pointer["sequence"], 1)

    def test_prune_keeps_newest(self):
        for sequence in range(1, 6):
            publish(self.spool, self.snapshot(sequence))
        removed = prune(self.spool, retain=2)
        self.assertEqual(removed, 3)
        remaining = sorted(p.name for p in self.spool.iterdir() if p.name.startswith("snapshot-"))
        self.assertEqual(len(remaining), 2)
        self.assertTrue(remaining[-1].endswith("000000000005.json"))

    def test_no_write_outside_spool(self):
        publish(self.spool, self.snapshot(1))
        self.assertEqual(list(self.st_dir.iterdir()), [])


if __name__ == "__main__":
    unittest.main()
