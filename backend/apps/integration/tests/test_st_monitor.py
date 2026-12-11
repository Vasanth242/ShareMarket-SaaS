"""Telemetry ingestion, P&L and monitoring API tests."""
from __future__ import annotations

import json
import tempfile
import uuid
from datetime import timedelta
from io import StringIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.tests.base import seed_rbac
from apps.integration.models import (
    STEvent,
    STExecution,
    STIngestionState,
    STPositionSnapshot,
    STQuarantinedRecord,
)
from apps.integration.st_monitor import realized_pnl
from apps.integration.st_telemetry_ingest import apply_event, ingest_spool
from apps.permissions.services import assign_role

User = get_user_model()
BASE = "/api/v1/integration/st-monitor"


def event(
    event_type="ENTRY_FILLED",
    *,
    event_id=None,
    symbol="NIFTY24DEC",
    side="LONG",
    status="CONFIRMED",
    minutes_ago=0,
    filled_quantity="100",
    price="100",
    metadata=None,
):
    moment = timezone.now() - timedelta(minutes=minutes_ago)
    return {
        "schema_version": "1.0",
        "event_id": event_id or uuid.uuid4().hex,
        "event_type": event_type,
        "source": "st_order_manager",
        "strategy_id": "st-daily-touch",
        "symbol": symbol,
        "side": side,
        "status": status,
        "trading_date": moment.date().isoformat(),
        "timestamp_utc": moment.isoformat(),
        "timestamp_ist": moment.isoformat(),
        "correlation_id": "",
        "broker_order_id": "240101000001",
        "position_id": f"{symbol}:{side}",
        "requested_quantity": filled_quantity,
        "filled_quantity": filled_quantity,
        "remaining_quantity": "0",
        "price": price,
        "previous_state": "",
        "new_state": "",
        "reason": "",
        "metadata": metadata or {"provenance": "broker_confirmed"},
    }


class IngestionTests(TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.spool = Path(self.tmp.name)
        self.addCleanup(self.tmp.cleanup)

    def write(self, lines, name="st-telemetry-2026-12-11.jsonl"):
        path = self.spool / name
        path.write_text("".join(lines), encoding="utf-8")
        return path

    def test_ingests_event_and_advances_offset(self):
        payload = event()
        path = self.write([json.dumps(payload) + "\n"])
        result = ingest_spool(self.spool)
        self.assertEqual(result["files"][0]["processed"], 1)
        self.assertTrue(STEvent.objects.filter(event_id=payload["event_id"]).exists())
        state = STIngestionState.objects.get(file_name=path.name)
        self.assertEqual(state.offset, path.stat().st_size)

    def test_duplicate_event_is_idempotent(self):
        payload = event(event_id="fixed-id")
        self.write([json.dumps(payload) + "\n", json.dumps(payload) + "\n"])
        result = ingest_spool(self.spool)
        self.assertEqual(result["files"][0]["duplicates"], 1)
        self.assertEqual(STEvent.objects.count(), 1)

    def test_malformed_record_is_quarantined_and_valid_record_continues(self):
        good = event(event_id="good")
        self.write(['{"not": "an event"}\n', json.dumps(good) + "\n"])
        result = ingest_spool(self.spool)
        self.assertEqual(result["files"][0]["quarantined"], 1)
        self.assertEqual(result["files"][0]["processed"], 1)
        self.assertTrue(STEvent.objects.filter(event_id="good").exists())
        self.assertEqual(STQuarantinedRecord.objects.count(), 1)
        quarantine = self.spool / "quarantine"
        self.assertTrue(any(quarantine.iterdir()))

    def test_incomplete_tail_is_not_consumed(self):
        first = event(event_id="first")
        second = event(event_id="second")
        encoded = json.dumps(second)
        path = self.write([json.dumps(first) + "\n", encoded[:-5]])
        ingest_spool(self.spool)
        state = STIngestionState.objects.get(file_name=path.name)
        consumed = path.read_bytes().index(b"\n") + 1
        self.assertEqual(state.offset, consumed)
        self.assertFalse(STEvent.objects.filter(event_id="second").exists())

        with path.open("a", encoding="utf-8") as handle:
            handle.write(encoded[-5:] + "\n")
        ingest_spool(self.spool)
        self.assertTrue(STEvent.objects.filter(event_id="second").exists())

    def test_position_snapshot_keeps_strategy_and_broker_fields_separate(self):
        payload = event(
            "POSITION_OPENED",
            status="OPEN",
            metadata={
                "provenance": "broker_confirmed",
                "strategy_entry_price": "99",
                "broker_average_entry_price": "100.5",
                "strategy_sl": "95",
                "target1": "105",
                "target2": "110",
                "protection_verified": True,
            },
        )
        apply_event(payload)
        snapshot = STPositionSnapshot.objects.get(snapshot_id=payload["event_id"])
        self.assertEqual(str(snapshot.strategy_entry_price), "99.0000")
        self.assertEqual(str(snapshot.broker_entry_price), "100.5000")
        self.assertEqual(snapshot.protection_status, "VERIFIED")

    def test_broker_claim_without_confirmation_creates_no_execution(self):
        payload = event(metadata={"provenance": "strategy_reported"})
        apply_event(payload)
        self.assertEqual(STExecution.objects.count(), 0)


class PnlTests(TestCase):
    def execution(self, kind, side, qty, price, when):
        return STExecution(
            execution_id=uuid.uuid4().hex,
            position_key="P1",
            symbol="NIFTY",
            side=side,
            execution_type=kind,
            quantity=qty,
            average_price=price,
            executed_at=when,
            provenance="broker_confirmed",
        )

    def test_long_multiple_partial_exits(self):
        now = timezone.now()
        rows = [
            self.execution(STExecution.ExecutionType.ENTRY, "LONG", 100, 100, now),
            self.execution(
                STExecution.ExecutionType.EXIT, "LONG", 40, 110, now + timedelta(minutes=1)
            ),
            self.execution(
                STExecution.ExecutionType.EXIT, "LONG", 60, 90, now + timedelta(minutes=2)
            ),
        ]
        result = realized_pnl(rows)
        self.assertEqual(str(result["total_realized"]), "-200")
        self.assertEqual(str(result["positions"][0]["open_quantity"]), "0")

    def test_short_realized_pnl(self):
        now = timezone.now()
        rows = [
            self.execution(STExecution.ExecutionType.ENTRY, "SHORT", 50, 200, now),
            self.execution(
                STExecution.ExecutionType.EXIT, "SHORT", 50, 180, now + timedelta(minutes=1)
            ),
        ]
        result = realized_pnl(rows)
        self.assertEqual(str(result["total_realized"]), "1000")

    def test_exit_without_entry_is_unmatched_not_invented(self):
        rows = [
            self.execution(
                STExecution.ExecutionType.EXIT,
                "LONG",
                10,
                100,
                timezone.now(),
            )
        ]
        result = realized_pnl(rows)
        self.assertEqual(str(result["total_realized"]), "0")
        self.assertEqual(str(result["positions"][0]["unmatched_exit_quantity"]), "10")


class HistoricalCsvTests(TestCase):
    def test_import_is_strategy_reported_and_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "today_scanner_final_live_log.csv"
            path.write_text(
                "Time IST,Symbol,State,Side,Event,Price,SL,Entry_Price,Entry_Time,"
                "Target1_50pct,Target2_Final,Exit_Price,Exit_Reason,Day_PnL,Note\n"
                "2026-12-10 09:30:00,NIFTY24DEC,WAITING_RECLAIM,LONG,RECLAIM,100,95,,,,,,,,\n"
                "2026-12-10 10:00:00,NIFTY24DEC,EXIT,LONG,FINAL_TARGET_2PCT,110,100,100,09:45,105,110,110,FINAL,1250,\n",
                encoding="utf-8",
            )
            out = StringIO()
            call_command("import_st_history_csv", file=str(path), stdout=out)
            self.assertEqual(STEvent.objects.count(), 2)
            self.assertEqual(STExecution.objects.count(), 0)
            self.assertFalse(
                STEvent.objects.exclude(
                    provenance=STEvent.Provenance.HISTORICAL_STRATEGY
                ).exists()
            )
            exit_event = STEvent.objects.get(event_type="EXIT")
            self.assertEqual(exit_event.payload["reported_day_pnl"], "1250")
            self.assertEqual(exit_event.payload["pnl_provenance"], "strategy_reported")

            out = StringIO()
            call_command("import_st_history_csv", file=str(path), stdout=out)
            self.assertEqual(STEvent.objects.count(), 2)
            self.assertIn("imported=0 skipped=2", out.getvalue())


@override_settings()
class MonitorApiTests(TestCase):
    def setUp(self):
        cache.clear()
        seed_rbac()
        self.user = User.objects.create_user(
            username="monitor@example.com",
            email="monitor@example.com",
            password="StrongPassw0rd!123",
        )
        assign_role(self.user, "user")
        self.client = APIClient()

    def test_requires_authentication(self):
        response = self.client.get(f"{BASE}/overview/")
        self.assertIn(response.status_code, (401, 403))

    def test_requires_integration_view(self):
        plain = User.objects.create_user(
            username="plain@example.com",
            email="plain@example.com",
            password="StrongPassw0rd!123",
        )
        self.client.force_authenticate(plain)
        self.assertEqual(self.client.get(f"{BASE}/overview/").status_code, 403)

    def test_overview_shape_and_no_broker_secrets(self):
        apply_event(event(event_id="hb", event_type="HEARTBEAT", status="SCANNING"))
        apply_event(event(event_id="fill"))
        self.client.force_authenticate(self.user)
        response = self.client.get(f"{BASE}/overview/")
        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertEqual(body["realized_pnl_provenance"], "broker_confirmed")
        self.assertNotIn("access_token", json.dumps(body))

    def test_events_filters_and_pagination(self):
        apply_event(event(event_id="e1", event_type="WATCHLIST"))
        apply_event(event(event_id="e2", event_type="RECLAIM", symbol="BANKNIFTY"))
        self.client.force_authenticate(self.user)
        response = self.client.get(f"{BASE}/events/?event_type=WATCHLIST")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["pagination"]["total"], 1)
        response = self.client.get(f"{BASE}/events/?date=not-a-date")
        self.assertEqual(response.status_code, 400)

    def test_stale_heartbeat_is_reported(self):
        apply_event(
            event(
                event_id="old-hb",
                event_type="HEARTBEAT",
                status="SCANNING",
                minutes_ago=30,
            )
        )
        self.client.force_authenticate(self.user)
        body = self.client.get(f"{BASE}/health/").json()
        self.assertEqual(body["freshness"]["label"], "STALE")
