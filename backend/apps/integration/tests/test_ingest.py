from __future__ import annotations

import uuid
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from apps.integration.models import (
    ExecutionEvent,
    ExternalOrder,
    ExternalPosition,
    IntegrationEndpoint,
    IntegrationSnapshot,
    ReconciliationIssue,
    ReconciliationRun,
    RiskEvent,
)
from apps.integration.services import (
    SnapshotValidationError,
    freshness,
    ingest_snapshot,
    record_event,
)


def snapshot_payload(sequence=1, **overrides):
    payload = {
        "schema_version": "1.0",
        "snapshot_id": str(uuid.uuid4()),
        "sequence": sequence,
        "captured_at_utc": timezone.now().astimezone().isoformat(),
        "trading_date": "2026-11-28",
        "positions": [
            {
                "symbol": "NSE:XYZ",
                "side": "LONG",
                "original_qty": "100",
                "filled_entry_qty": "100",
                "remaining_qty": "50",
                "avg_entry_price": "101.25",
                "strategy_sl": "99.10",
                "broker_verified_sl": None,
                "target1": "103.00",
                "target2": "106.00",
                "t1_status": "DONE",
                "protection_state": "UNPROTECTED",
                "position_status": "OPEN",
            }
        ],
    }
    payload.update(overrides)
    return payload


class EndpointMixin:
    def setUp(self):
        super().setUp()
        self.endpoint = IntegrationEndpoint.objects.create(name="st-local")


class IngestTests(EndpointMixin, TestCase):
    def test_accepts_valid_snapshot_and_applies_positions(self):
        result = ingest_snapshot(self.endpoint, snapshot_payload())
        self.assertEqual(result["status"], "accepted")
        self.assertEqual(result["positions_applied"], 1)
        self.assertEqual(IntegrationSnapshot.objects.count(), 1)
        position = ExternalPosition.objects.get()
        self.assertEqual(str(position.remaining_qty), "50.0000")
        self.assertEqual(position.protection_state, "UNPROTECTED")
        self.assertEqual(position.broker_verified_sl, None)

    def test_duplicate_same_sequence_and_hash_is_noop(self):
        payload = snapshot_payload(sequence=1)
        ingest_snapshot(self.endpoint, payload)
        again = ingest_snapshot(self.endpoint, payload)
        self.assertEqual(again["status"], "duplicate")
        self.assertEqual(IntegrationSnapshot.objects.count(), 1)

    def test_reused_snapshot_id_with_different_payload_is_rejected(self):
        payload = snapshot_payload(sequence=1)
        ingest_snapshot(self.endpoint, payload)
        tampered = dict(payload, positions=[])
        with self.assertRaises(SnapshotValidationError):
            ingest_snapshot(self.endpoint, tampered)

    def test_sequence_reuse_with_different_payload_is_rejected(self):
        ingest_snapshot(self.endpoint, snapshot_payload(sequence=1))
        with self.assertRaises(SnapshotValidationError):
            ingest_snapshot(self.endpoint, snapshot_payload(sequence=1))

    def test_out_of_order_sequence_is_rejected(self):
        ingest_snapshot(self.endpoint, snapshot_payload(sequence=5))
        with self.assertRaises(SnapshotValidationError):
            ingest_snapshot(self.endpoint, snapshot_payload(sequence=3))

    def test_missing_remaining_quantity_stays_null(self):
        payload = snapshot_payload()
        payload["positions"][0].pop("remaining_qty")
        ingest_snapshot(self.endpoint, payload)
        position = ExternalPosition.objects.get()
        self.assertIsNone(position.remaining_qty)
        self.assertEqual(str(position.original_qty), "100.0000")

    def test_invalid_decimal_is_rejected(self):
        payload = snapshot_payload()
        payload["positions"][0]["remaining_qty"] = "abc"
        with self.assertRaises(SnapshotValidationError):
            ingest_snapshot(self.endpoint, payload)

    def test_negative_quantity_is_rejected(self):
        payload = snapshot_payload()
        payload["positions"][0]["remaining_qty"] = "-5"
        with self.assertRaises(SnapshotValidationError):
            ingest_snapshot(self.endpoint, payload)

    def test_wrong_schema_version_rejected(self):
        with self.assertRaises(SnapshotValidationError):
            ingest_snapshot(self.endpoint, snapshot_payload(schema_version="9.9"))

    def test_future_timestamp_rejected(self):
        future = (timezone.now() + timedelta(hours=1)).astimezone().isoformat()
        with self.assertRaises(SnapshotValidationError):
            ingest_snapshot(self.endpoint, snapshot_payload(captured_at_utc=future))

    def test_freshness_labels(self):
        self.assertEqual(freshness(None), "UNKNOWN")
        ingest_snapshot(self.endpoint, snapshot_payload())
        snapshot = IntegrationSnapshot.objects.get()
        self.assertEqual(freshness(snapshot), "LIVE")
        snapshot.captured_at = timezone.now() - timedelta(minutes=5)
        snapshot.save(update_fields=["captured_at"])
        self.assertEqual(freshness(snapshot), "STALE")

    def test_snapshot_materializes_orders_events_and_reconciliation(self):
        payload = snapshot_payload(sequence=7)
        payload["orders"] = [
            {
                "broker_order_id": "ORD-1",
                "symbol": "NSE:XYZ",
                "side": "BUY",
                "order_type": "MARKET",
                "status": "COMPLETE",
                "quantity": "100",
                "filled_quantity": "100",
                "price": "101.25",
                "event_at": timezone.now().isoformat(),
            }
        ]
        payload["events"] = [
            {
                "event_type": "ENTRY_FILLED",
                "event_at": timezone.now().isoformat(),
                "broker_order_id": "ORD-1",
                "quantity": "100",
                "price": "101.25",
                "source_authority": "broker_confirmed",
            }
        ]
        ingest_snapshot(self.endpoint, payload)
        self.assertEqual(ExternalOrder.objects.count(), 1)
        self.assertEqual(ExecutionEvent.objects.count(), 1)
        self.assertEqual(ReconciliationRun.objects.count(), 1)
        self.assertEqual(ReconciliationIssue.objects.count(), 1)
        self.assertEqual(RiskEvent.objects.count(), 1)


class LedgerTests(EndpointMixin, TestCase):
    def event(self, **overrides):
        params = dict(
            event_type="ENTRY_FILLED",
            strategy_slug="st-daily-touch",
            event_at=timezone.now(),
            endpoint=self.endpoint,
            idempotency_key="st:seq:1:ENTRY_FILLED:NSE:XYZ",
        )
        params.update(overrides)
        return record_event(**params)

    def test_append_and_duplicate_noop(self):
        first = self.event()
        second = self.event()
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(ExecutionEvent.objects.count(), 1)

    def test_duplicate_survives_timestamp_drift(self):
        self.event(event_at=timezone.now())
        self.event(event_at=timezone.now() + timedelta(seconds=3))
        self.assertEqual(ExecutionEvent.objects.count(), 1)

    def test_different_quantity_is_distinct_event(self):
        self.event(quantity=50)
        self.event(quantity=20, idempotency_key="st:seq:2:ENTRY_FILLED:NSE:XYZ")
        self.assertEqual(ExecutionEvent.objects.count(), 2)

    def test_authority_and_mode_recorded(self):
        event = self.event(
            source_authority=ExecutionEvent.Authority.BROKER_CONFIRMED, mode="LIVE"
        )
        self.assertEqual(event.source_authority, "broker_confirmed")
        self.assertEqual(event.mode, "LIVE")

    def test_no_update_service_exists(self):
        from apps.integration import services

        self.assertFalse(hasattr(services, "update_event"))
        self.assertFalse(hasattr(services, "delete_event"))
