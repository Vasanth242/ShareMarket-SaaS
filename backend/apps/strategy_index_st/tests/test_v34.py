from __future__ import annotations

import hashlib
import io
import json
import sqlite3
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from apps.notifications.models import NotificationOutbox
from apps.strategy_index_st.ingest import ingest_v34_event
from apps.strategy_index_st.models import (
    IndexSTEvent,
    IndexSTIngestionState,
    IndexSTQuarantine,
)
from apps.strategy_index_st.v34_reader import V34Reader, read_v34_snapshot

DAY = "2026-12-28"
T = "2026-12-28T09:30:00+05:30"


def make_db(path: Path, *, wal: bool = False) -> None:
    conn = sqlite3.connect(path)
    if wal:
        conn.execute("PRAGMA journal_mode=WAL")
    conn.executescript(
        """
        CREATE TABLE paper_events(
            seq INTEGER PRIMARY KEY, day TEXT, name TEXT, model TEXT,
            t TEXT, kind TEXT, payload TEXT
        );
        CREATE TABLE paper_state(day TEXT PRIMARY KEY, state TEXT);
        CREATE TABLE health(day TEXT, t TEXT, token INTEGER, status TEXT);
        CREATE TABLE events(seq INTEGER PRIMARY KEY, payload TEXT);
        CREATE TABLE outbox(seq INTEGER PRIMARY KEY, body TEXT, sent INTEGER DEFAULT 0);
        """
    )
    state = {
        "NIFTY-M11": {
            "name": "NIFTY",
            "model": "M11",
            "symbol": "NIFTYCE",
            "token": 25000,
            "d": 1,
            "strike": 25000,
            "expiry": "2026-12-31",
            "size": 75,
            "left": 2,
            "entry": 15400,
            "stop": 14000,
            "trail": 15400,
            "stage": 1,
            "peak": 1.5,
            "pending": "EOD",
            "mark": "2026-12-28T09:20:00+05:30",
            "at": "2026-12-28T09:30:00+05:30",
        },
        "BANKNIFTY-M11": {
            "name": "BANKNIFTY",
            "model": "M11",
            "symbol": "BANKNIFTYCE",
            "token": 35000,
            "d": 1,
            "strike": 55000,
            "expiry": "2026-12-31",
            "size": 35,
            "mark": "2026-12-28T09:20:00+05:30",
            "level": 55010,
            "oh": 12000,
            "ol": 9000,
            "stop": 8800,
            "gap": 1.2,
            "ready": "2026-12-28T09:25:00+05:30",
        },
        "SENSEX-M10D": {"name": "SENSEX", "model": "M10D", "symbol": "SENSEXCE"},
    }
    conn.execute("INSERT INTO paper_state VALUES (?,?)", (DAY, json.dumps(state)))
    rows = [
        (1, DAY, "NIFTY", "M11", T, "SETUP", {"name": "NIFTY", "symbol": "NIFTYCE", "entry": 15400}),
        (2, DAY, "NIFTY", "M11", T, "BUY", {"name": "NIFTY", "symbol": "NIFTYCE", "entry": 15400}),
        (3, DAY, "NIFTY", "M11", T, "TRAIL", {"name": "NIFTY", "symbol": "NIFTYCE", "stage": 1}),
        (4, DAY, "NIFTY", "M11", T, "GAP", {"name": "NIFTY", "symbol": "NIFTYCE"}),
        (5, DAY, "NIFTY", "M11", T, "RESTORED", {"name": "NIFTY", "symbol": "NIFTYCE"}),
        (6, DAY, "NIFTY", "M11", T, "CLOSE", {"name": "NIFTY", "symbol": "NIFTYCE", "net": 500.0, "gross": 520.0, "fees": 15.0, "slip": 5.0}),
        (7, DAY, "BANKNIFTY", "M10D", T, "CLOSE", {"name": "BANKNIFTY", "symbol": "OTHER", "net": 999.0}),
        (8, DAY, "NIFTY", "M11", T, "SETUP", "not-json"),
    ]
    rows = [
        tuple(json.dumps(value) if isinstance(value, dict) else value for value in row)
        for row in rows
    ]
    conn.executemany("INSERT INTO paper_events VALUES (?,?,?,?,?,?,?)", rows)
    conn.execute("INSERT INTO health VALUES (?,?,?,?)", (DAY, T, 1, "connected"))
    conn.execute("INSERT INTO health VALUES (?,?,?,?)", (DAY, "2026-12-28T09:25:00+05:30", 25000, "stale_or_wrong_date"))
    conn.execute(
        "INSERT INTO events(seq,payload) VALUES (?,?)",
        (1, json.dumps({"kind": "ENTRY", "index": "NIFTY"})),
    )
    conn.execute("INSERT INTO outbox(body,sent) VALUES (?,?)", ("PAPER message", 0))
    conn.commit()
    conn.close()


class V34ReaderTests(TestCase):
    def test_missing_database_and_missing_tables_are_graceful(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "missing.sqlite3"
            snapshot = read_v34_snapshot(missing, day=DAY)
            self.assertFalse(snapshot["database"]["available"])
            self.assertEqual(snapshot["database"]["error"], "database_not_found")
            self.assertEqual(snapshot["events"], [])

            empty = Path(tmp) / "empty.sqlite3"
            sqlite3.connect(empty).close()
            snapshot = read_v34_snapshot(empty, day=DAY)
            self.assertTrue(snapshot["database"]["available"])
            self.assertIn("paper_events", snapshot["database"]["missing_tables"])
            self.assertEqual(snapshot["open_positions"], [])

    def test_read_only_snapshot_parses_m11_events_state_health_and_performance(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "v34.sqlite3"
            make_db(path)
            before = hashlib.sha256(path.read_bytes()).hexdigest()
            snapshot = read_v34_snapshot(path, day=DAY)
            after = hashlib.sha256(path.read_bytes()).hexdigest()

            self.assertTrue(snapshot["database"]["available"])
            self.assertTrue(snapshot["database"]["read_only"])
            self.assertEqual(before, after)
            self.assertEqual(len(snapshot["open_positions"]), 1)
            self.assertEqual(len(snapshot["pending_setups"]), 1)
            self.assertEqual(snapshot["open_positions"][0]["symbol"], "NIFTYCE")
            self.assertEqual(snapshot["pending_setups"][0]["symbol"], "BANKNIFTYCE")
            self.assertEqual(snapshot["daily_performance"]["closed_trades"], 1)
            self.assertEqual(snapshot["daily_performance"]["estimated_net_pnl"], 500.0)
            self.assertEqual(snapshot["feed_health"]["latest"]["status"], "connected")
            self.assertEqual(snapshot["journal"]["outbox"]["pending"], 1)
            by_kind = {e["kind"]: e for e in snapshot["events"]}
            self.assertEqual(by_kind["SETUP"]["event_type"], "SIGNAL")
            self.assertEqual(by_kind["BUY"]["event_type"], "ENTRY")
            self.assertEqual(by_kind["TRAIL"]["event_type"], "TRAIL")
            self.assertEqual(by_kind["CLOSE"]["event_type"], "TRADE_CLOSED")
            self.assertEqual(by_kind["GAP"]["event_type"], "GAP")
            self.assertEqual(by_kind["RESTORED"]["event_type"], "RESTORED")
            self.assertEqual(by_kind["BUY"]["timestamp_utc"], "2026-12-28T04:00:00+00:00")
            self.assertNotIn("M10D", [e["model"] for e in snapshot["events"]])
            self.assertEqual(len(snapshot["malformed_events"]), 1)

    def test_wal_database_is_supported(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "wal.sqlite3"
            make_db(path, wal=True)
            snapshot = read_v34_snapshot(path, day=DAY)
            self.assertTrue(snapshot["database"]["available"])
            self.assertEqual(snapshot["database"]["wal_mode"], "wal")
            self.assertEqual(snapshot["daily_performance"]["estimated_net_pnl"], 500.0)


@override_settings(
    INDEX_ST_NOTIFICATIONS_ENABLED=False,
    INDEX_ST_RUNTIME_DB="/tmp/does-not-exist-v34.sqlite3",
)
class V34IngestionTests(TestCase):
    def test_command_is_idempotent_and_maps_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "v34.sqlite3"
            make_db(path)
            out = io.StringIO()
            call_command("ingest_index_st_v34", database=str(path), stdout=out)
            self.assertEqual(IndexSTEvent.objects.count(), 6)
            self.assertEqual(IndexSTEvent.objects.get(event_id=f"v34:{DAY}:6").event_type, "TRADE_CLOSED")
            self.assertEqual(IndexSTEvent.objects.get(event_id=f"v34:{DAY}:1").event_type, "SIGNAL")
            self.assertEqual(IndexSTEvent.objects.get(event_id=f"v34:{DAY}:3").event_type, "TRAIL")
            self.assertEqual(IndexSTQuarantine.objects.count(), 1)
            state = IndexSTIngestionState.objects.get(file_name="v34:v34.sqlite3")
            self.assertEqual(state.offset, 8)
            self.assertEqual(state.events_processed, 6)

            call_command("ingest_index_st_v34", database=str(path), stdout=io.StringIO())
            self.assertEqual(IndexSTEvent.objects.count(), 6)
            self.assertEqual(IndexSTQuarantine.objects.count(), 1)
            payload = IndexSTEvent.objects.get(event_id=f"v34:{DAY}:1").payload
            self.assertEqual(payload["symbol"], "NIFTYCE")

    def test_command_handles_missing_database(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "missing.sqlite3"
            out = io.StringIO()
            call_command("ingest_index_st_v34", database=str(path), stdout=out)
            self.assertEqual(IndexSTEvent.objects.count(), 0)
            self.assertIn('"available": false', out.getvalue())

    def test_owner_missing_fails_closed_when_notifications_enabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "v34.sqlite3"
            make_db(path)
            with override_settings(
                INDEX_ST_NOTIFICATIONS_ENABLED=True,
                INDEX_ST_OWNER_EMAIL="missing@example.com",
            ):
                with self.assertRaises(Exception):
                    call_command("ingest_index_st_v34", database=str(path), stdout=io.StringIO())

    def test_notification_owner_and_paper_metadata(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "v34.sqlite3"
            make_db(path)
            user = get_user_model().objects.create_user(
                username="v34-owner@example.com",
                email="v34-owner@example.com",
                password="StrongPassw0rd!123",
            )
            with override_settings(
                INDEX_ST_NOTIFICATIONS_ENABLED=True,
                INDEX_ST_OWNER_EMAIL=user.email,
            ), self.captureOnCommitCallbacks(execute=True):
                call_command("ingest_index_st_v34", database=str(path), stdout=io.StringIO())
            row = NotificationOutbox.objects.get(dedupe_key__contains="v34:2026-12-28:2")
            self.assertEqual(row.event.user_id, user.pk)
            self.assertEqual(row.event.strategy_slug, "index-st-paper")
            self.assertEqual(row.event.trading_mode, "PAPER")
            self.assertIn("Index-ST V3.4 PAPER", row.event.title)


@override_settings(INDEX_ST_RUNTIME_DB="/tmp/does-not-exist-api.sqlite3")
class V34ApiTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.admin = User.objects.create_superuser(
            username="v34-admin@example.com",
            email="v34-admin@example.com",
            password="StrongPassw0rd!123",
        )
        self.user = User.objects.create_user(
            username="v34-user@example.com",
            email="v34-user@example.com",
            password="StrongPassw0rd!123",
        )
        self.client = APIClient()

    def test_auth_and_strategies_permission(self):
        self.assertEqual(self.client.get("/api/v1/index-st/status/").status_code, 401)
        self.client.force_authenticate(self.user)
        self.assertEqual(self.client.get("/api/v1/index-st/status/").status_code, 403)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self.client.get("/api/v1/index-st/positions/").status_code, 200)

    def test_status_and_read_only_endpoints_with_runtime_db(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "v34.sqlite3"
            make_db(path)
            with override_settings(INDEX_ST_RUNTIME_DB=str(path)):
                self.client.force_authenticate(self.admin)
                status = self.client.get("/api/v1/index-st/status/")
                self.assertEqual(status.status_code, 200)
                body = status.json()
                self.assertEqual(body["version"], "V3.4")
                self.assertEqual(body["mode"], "PAPER")
                self.assertTrue(body["runtime_database"]["available"])
                self.assertEqual(body["open_position_count"], 1)
                self.assertEqual(body["pending_setup_count"], 1)
                self.assertEqual(body["today_closed_trades"], 0)
                positions = self.client.get("/api/v1/index-st/positions/").json()
                self.assertEqual(len(positions["open_positions"]), 1)
                trades = self.client.get("/api/v1/index-st/trades/").json()
                self.assertEqual(trades["trades"][0]["net"], 500.0)
                performance = self.client.get(
                    f"/api/v1/index-st/performance/?day={DAY}"
                ).json()
                self.assertEqual(performance["estimated_net_pnl"], 500.0)

    def test_paper_only_plugin_schema(self):
        from apps.strategy_index_st.plugin import IndexSTPaperPlugin

        plugin = IndexSTPaperPlugin()
        self.assertEqual(
            plugin.validate_config({"trading_mode": "PAPER", "allow_live_orders": False}),
            [],
        )
        self.assertTrue(
            plugin.validate_config({"trading_mode": "LIVE", "allow_live_orders": False})
        )
        self.assertTrue(
            plugin.validate_config({"trading_mode": "PAPER", "allow_live_orders": True})
        )
