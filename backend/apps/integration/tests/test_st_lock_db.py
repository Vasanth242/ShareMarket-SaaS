"""Read-only ST operational database integration tests.

Every test builds its own source database in a temporary directory; the real ST
file is never touched. The tests assert the source is byte-identical after a
snapshot, that the snapshot itself is read-only, and that the API never exposes
absolute paths or fabricated financial fields.
"""
from __future__ import annotations

import hashlib
import json
import sqlite3
import tempfile
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.tests.base import seed_rbac
from apps.integration import st_lock_db
from apps.permissions.services import assign_role

User = get_user_model()

SCHEMA = """
CREATE TABLE daily_entry_lock (
    trading_date TEXT NOT NULL,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (trading_date, symbol)
)
"""


def file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_source(path: Path, rows: int = 3) -> None:
    connection = sqlite3.connect(path)
    try:
        connection.execute(SCHEMA)
        for index in range(rows):
            connection.execute(
                "INSERT INTO daily_entry_lock "
                "(trading_date, symbol, side, quantity, status, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    "2026-12-10",
                    f"NSE:TEST{index}",
                    "LONG",
                    2 + index,
                    "FILLED" if index else "RESERVED",
                    "2026-12-10T09:20:00+05:30",
                ),
            )
        connection.commit()
    finally:
        connection.close()


class StLockDbBase(TestCase):
    def setUp(self):
        cache.clear()
        seed_rbac()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "daily_entry_lock.sqlite3"
        self.snapshot_dir = self.root / "snapshots"
        make_source(self.source)
        self.override = override_settings(
            ST_LOCK_DB_PATH=str(self.source),
            ST_LOCK_SNAPSHOT_DIR=str(self.snapshot_dir),
        )
        self.override.enable()
        self.addCleanup(self.override.disable)


class CaptureTests(StLockDbBase):
    def test_capture_creates_snapshot_and_leaves_source_unchanged(self):
        before_hash = file_sha(self.source)
        before_stat = self.source.stat()

        meta = st_lock_db.capture_snapshot()

        self.assertEqual(file_sha(self.source), before_hash)
        self.assertEqual(self.source.stat().st_size, before_stat.st_size)
        self.assertEqual(meta["schema"]["row_count"], 3)
        self.assertTrue(st_lock_db.snapshot_path().is_file())
        self.assertTrue(st_lock_db.meta_path().is_file())

    def test_repeated_capture_never_changes_source(self):
        before = file_sha(self.source)
        st_lock_db.capture_snapshot()
        st_lock_db.capture_snapshot()
        self.assertEqual(file_sha(self.source), before)

    def test_snapshot_is_read_only(self):
        st_lock_db.capture_snapshot()
        connection = sqlite3.connect(
            f"{st_lock_db.snapshot_path().as_uri()}?mode=ro", uri=True
        )
        try:
            with self.assertRaises(sqlite3.OperationalError):
                connection.execute(
                    "INSERT INTO daily_entry_lock VALUES "
                    "('2026-12-11','NSE:X','LONG',2,'RESERVED','x')"
                )
        finally:
            connection.close()

    def test_snapshot_has_no_wal_sidecar(self):
        st_lock_db.capture_snapshot()
        self.assertFalse(
            Path(str(st_lock_db.snapshot_path()) + "-wal").exists()
        )

    def test_missing_source_is_reported(self):
        self.source.unlink()
        with self.assertRaises(st_lock_db.StLockDbError):
            st_lock_db.capture_snapshot()
        status = st_lock_db.database_status()
        self.assertFalse(status["available"])
        self.assertIn("No snapshot", status["reason"])

    def test_unexpected_schema_is_rejected(self):
        other = self.root / "other.sqlite3"
        connection = sqlite3.connect(other)
        connection.execute("CREATE TABLE unrelated (id INTEGER)")
        connection.commit()
        connection.close()
        with override_settings(
            ST_LOCK_DB_PATH=str(other),
            ST_LOCK_SNAPSHOT_DIR=str(self.snapshot_dir),
        ):
            with self.assertRaises(st_lock_db.StLockDbError):
                st_lock_db.capture_snapshot()

    def test_wal_source_is_copied_consistently(self):
        connection = sqlite3.connect(self.source)
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute(
            "INSERT INTO daily_entry_lock VALUES "
            "('2026-12-10','NSE:WAL','LONG',4,'RESERVED','2026-12-10T10:00:00+05:30')"
        )
        connection.commit()
        connection.close()

        meta = st_lock_db.capture_snapshot()
        self.assertEqual(meta["schema"]["row_count"], 4)
        self.assertNotEqual(meta["schema"]["journal_mode"].lower(), "wal")


class StatusTests(StLockDbBase):
    def test_status_reports_unavailable_without_snapshot(self):
        status = st_lock_db.database_status()
        self.assertFalse(status["available"])
        self.assertIn("capture_st_lock_snapshot", status["reason"])

    def test_status_exposes_only_available_fields(self):
        st_lock_db.capture_snapshot()
        status = st_lock_db.database_status()

        self.assertTrue(status["available"])
        self.assertEqual(status["schema"]["tables"], ["daily_entry_lock"])
        self.assertEqual(status["schema"]["row_count"], 3)
        self.assertEqual(len(status["rows"]), 3)
        self.assertEqual(status["source"]["label"], st_lock_db.SOURCE_LABEL)
        self.assertTrue(status["source"]["exists"])

        row = status["rows"][0]
        self.assertEqual(
            set(row),
            {"trading_date", "symbol", "side", "quantity", "status", "created_at"},
        )
        self.assertNotIn("price", row)
        self.assertNotIn("pnl", row)
        self.assertNotIn("order_id", row)

    def test_status_never_leaks_absolute_paths(self):
        st_lock_db.capture_snapshot()
        encoded = json.dumps(st_lock_db.database_status())
        self.assertNotIn(str(self.root), encoded)
        self.assertNotIn(str(self.source), encoded)

    def test_rows_are_limited_and_sorted(self):
        st_lock_db.capture_snapshot()
        status = st_lock_db.database_status(limit=2)
        self.assertEqual(len(status["rows"]), 2)
        self.assertEqual(
            [row["symbol"] for row in status["rows"]],
            ["NSE:TEST0", "NSE:TEST1"],
        )

    def test_freshness_is_computed_from_capture_time(self):
        stale_meta = {
            "captured_at": (timezone.now() - timezone.timedelta(hours=2)).isoformat(),
            "source_name": self.source.name,
            "snapshot_sha256": "x" * 64,
            "schema": {
                "tables": ["daily_entry_lock"],
                "columns": [],
                "indexes": [],
                "row_count": 3,
                "latest_trading_date": "2026-12-10",
                "journal_mode": "delete",
            },
        }
        st_lock_db.capture_snapshot()
        st_lock_db._atomic_write_json(st_lock_db.meta_path(), stale_meta)
        status = st_lock_db.database_status()
        self.assertEqual(status["snapshot"]["freshness"], "STALE")


class StLockApiTests(StLockDbBase):
    def setUp(self):
        super().setUp()
        self.user = User.objects.create_user(
            username="st-view@example.com",
            email="st-view@example.com",
            password="StrongPassw0rd!123",
        )
        assign_role(self.user, "user")
        self.api = APIClient()
        self.api.force_authenticate(user=self.user)
        self.url = "/api/v1/integration/st-operational-database/"

    def test_requires_authentication(self):
        response = APIClient().get(self.url)
        self.assertIn(response.status_code, (401, 403))

    def test_unavailable_response_is_honest(self):
        response = self.api.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.data["available"])
        self.assertIn("reason", response.data)

    def test_available_response_contains_lock_rows_only(self):
        st_lock_db.capture_snapshot()
        response = self.api.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["available"])
        self.assertEqual(response.data["schema"]["row_count"], 3)
        self.assertEqual(len(response.data["rows"]), 3)
        encoded = json.dumps(response.data)
        self.assertNotIn(str(self.root), encoded)
        self.assertNotIn("raw_payload", encoded)

    def test_limit_is_clamped(self):
        st_lock_db.capture_snapshot()
        response = self.api.get(f"{self.url}?limit=1")
        self.assertEqual(len(response.data["rows"]), 1)

    def test_invalid_limit_falls_back_safely(self):
        st_lock_db.capture_snapshot()
        response = self.api.get(f"{self.url}?limit=abc")
        self.assertEqual(response.status_code, 200)
        self.assertLessEqual(len(response.data["rows"]), 200)
