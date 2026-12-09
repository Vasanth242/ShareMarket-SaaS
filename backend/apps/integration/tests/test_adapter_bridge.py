"""Ingest tests using the real adapter snapshot shape."""
from __future__ import annotations

import json
import tempfile
from pathlib import Path

from django.test import TestCase

from apps.integration.adapter_bridge import SnapshotLoadError, ingest_latest, load_latest
from apps.integration.models import ExternalPosition, IntegrationEndpoint
from apps.integration.services import SnapshotValidationError


def adapter_payload(sequence=1, positions=None, **overrides):
    payload = {
        "schema_version": "1.0",
        "snapshot_id": f"00000000-0000-0000-0000-{sequence:012d}",
        "source_system": "st_dailytouchzerodha",
        "source_instance": "st-primary",
        "sequence": sequence,
        "captured_at_utc": "2026-11-28T04:15:03.000000Z",
        "trading_date": "2026-11-28",
        "strategy_id": "st-daily-touch",
        "execution_mode": "LIVE",
        "service_status": {"state_present": True, "observed_service_hint": "UNKNOWN"},
        "positions": positions if positions is not None else [],
        "orders": [],
        "events": [],
        "degraded": [],
        "provenance": {"broker_verified_sl": "unavailable"},
    }
    payload.update(overrides)
    return payload


def real_position(**overrides):
    row = {
        "symbol": "NSE:AAA",
        "side": "LONG",
        "original_qty": "100.0",
        "filled_entry_qty": None,
        "remaining_qty": "50.0",
        "avg_entry_price": "101.25",
        "strategy_sl": "101.25",
        "broker_verified_sl": None,
        "target1": "103.0",
        "target2": "106.0",
        "t1_status": "DONE",
        "t2_status": "",
        "protection_state": "UNKNOWN",
        "position_status": "OPEN",
        "broker_order_id": "240101000001",
        "broker_sl_order_id": "240101000002",
        "provenance": "strategy_reported",
        "entry_time": "2026-11-28T09:31:00+05:30",
    }
    row.update(overrides)
    return row


class AdapterBridgeTests(TestCase):
    def setUp(self):
        self.endpoint = IntegrationEndpoint.objects.create(name="st-local")
        self._tmp = tempfile.TemporaryDirectory()
        self.spool = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def publish(self, payload):
        name = f"snapshot-{payload['sequence']:012d}.json"
        (self.spool / name).write_text(json.dumps(payload), encoding="utf-8")
        (self.spool / "latest.json").write_text(
            json.dumps(
                {
                    "sequence": payload["sequence"],
                    "snapshot_id": payload["snapshot_id"],
                    "payload_sha256": "unused-by-ingest",
                    "file": name,
                }
            ),
            encoding="utf-8",
        )

    def test_load_latest_reads_pointer_and_payload(self):
        payload = adapter_payload(3)
        self.publish(payload)
        pointer, loaded = load_latest(self.spool)
        self.assertEqual(pointer["sequence"], 3)
        self.assertEqual(loaded["snapshot_id"], payload["snapshot_id"])

    def test_missing_latest_is_a_load_error(self):
        with self.assertRaises(SnapshotLoadError):
            load_latest(self.spool)

    def test_pointer_mismatch_is_rejected(self):
        payload = adapter_payload(4)
        self.publish(payload)
        pointer = json.loads((self.spool / "latest.json").read_text())
        pointer["snapshot_id"] = "99999999-9999-9999-9999-999999999999"
        (self.spool / "latest.json").write_text(json.dumps(pointer))
        with self.assertRaises(SnapshotLoadError):
            load_latest(self.spool)

    def test_ingest_latest_persists_position_with_nulls_preserved(self):
        self.publish(adapter_payload(1, positions=[real_position()]))
        result = ingest_latest(self.endpoint, self.spool)
        self.assertEqual(result["status"], "accepted")
        position = ExternalPosition.objects.get()
        self.assertEqual(str(position.remaining_qty), "50.0000")
        self.assertIsNone(position.filled_entry_qty)
        self.assertIsNone(position.broker_verified_sl)
        self.assertEqual(str(position.strategy_sl), "101.2500")
        self.assertEqual(position.mode, "LIVE")
        self.assertEqual(position.t1_status, "DONE")

    def test_duplicate_publish_is_idempotent(self):
        self.publish(adapter_payload(1, positions=[real_position()]))
        ingest_latest(self.endpoint, self.spool)
        again = ingest_latest(self.endpoint, self.spool)
        self.assertEqual(again["status"], "duplicate")
        self.assertEqual(ExternalPosition.objects.count(), 1)

    def test_paper_mode_payload_rejected(self):
        self.publish(adapter_payload(1, execution_mode="PAPER"))
        with self.assertRaises(SnapshotValidationError):
            ingest_latest(self.endpoint, self.spool)

    def test_unexpected_strategy_rejected(self):
        self.publish(adapter_payload(1, strategy_id="index-avg"))
        with self.assertRaises(SnapshotValidationError):
            ingest_latest(self.endpoint, self.spool)

    def test_corrupt_hash_still_validates_content(self):
        payload = adapter_payload(1, positions=[real_position(remaining_qty="not-a-number")])
        self.publish(payload)
        with self.assertRaises(Exception):
            ingest_latest(self.endpoint, self.spool)
        self.assertEqual(ExternalPosition.objects.count(), 0)
