"""Read-only access to the ST Daily Touch operational database.

The source file (`daily_entry_lock.sqlite3`) is owned and written by ST. This
module never opens it for request-time reads and never issues a write:

* `capture_snapshot()` runs only from an explicit management command. It opens
  the source with SQLite's read-only URI mode, copies it with the online backup
  API into a ShareMarket-owned directory, and atomically replaces the previous
  snapshot.
* All API reads open the **snapshot**, never the source, with `mode=ro` and
  `PRAGMA query_only=ON`.

The database contains daily entry-lock reservations only. It is not a trade
ledger; unknown or absent financial data is reported as unavailable.
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import uuid
from datetime import datetime, timezone as dt_timezone
from pathlib import Path

from django.conf import settings
from django.utils import timezone

SNAPSHOT_FILENAME = "daily-entry-lock.snapshot.sqlite3"
META_FILENAME = "daily-entry-lock.snapshot.json"
TABLE = "daily_entry_lock"
REQUIRED_COLUMNS = (
    "trading_date",
    "symbol",
    "side",
    "quantity",
    "status",
    "created_at",
)
MAX_ROWS = 500
FRESH_SECONDS = 120
DELAYED_SECONDS = 900

SOURCE_LABEL = "ST Daily Touch — operational database"

LIMITATIONS = (
    "This database contains daily entry-lock reservations only.",
    "It does not contain orders, positions, fills, prices, P&L or trade history.",
    "Rows are not broker-confirmed and must not be presented as such.",
)


class StLockDbError(RuntimeError):
    """Safe, user-facing error (no path or row content)."""


class StLockSchemaError(StLockDbError):
    pass


def source_path() -> Path:
    return Path(getattr(settings, "ST_LOCK_DB_PATH"))


def snapshot_dir() -> Path:
    return Path(getattr(settings, "ST_LOCK_SNAPSHOT_DIR"))


def snapshot_path() -> Path:
    return snapshot_dir() / SNAPSHOT_FILENAME


def meta_path() -> Path:
    return snapshot_dir() / META_FILENAME


def _connect_ro(path: Path) -> sqlite3.Connection:
    connection = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True, timeout=10)
    connection.execute("PRAGMA query_only=ON")
    connection.row_factory = sqlite3.Row
    return connection


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _atomic_write_json(path: Path, payload: dict) -> None:
    temporary = path.with_suffix(path.suffix + ".tmp")
    with open(temporary, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, indent=2, sort_keys=True)
        handle.flush()
        os.fsync(handle.fileno())
    os.replace(temporary, path)


def _restrict(path: Path) -> None:
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def inspect_snapshot(path: Path) -> dict:
    """Return schema metadata only. Never returns row values."""
    if not path.is_file():
        raise StLockDbError("Snapshot file is missing.")
    connection = _connect_ro(path)
    try:
        tables = [
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master "
                "WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
            )
        ]
        if TABLE not in tables:
            raise StLockSchemaError(
                f"Expected table '{TABLE}' is not present in the snapshot."
            )
        columns = [
            {
                "name": row["name"],
                "type": row["type"],
                "not_null": bool(row["notnull"]),
                "primary_key": bool(row["pk"]),
            }
            for row in connection.execute(f'PRAGMA table_info("{TABLE}")')
        ]
        indexes = [
            {"name": row["name"], "unique": bool(row["unique"])}
            for row in connection.execute(f'PRAGMA index_list("{TABLE}")')
        ]
        missing = [name for name in REQUIRED_COLUMNS if name not in {
            column["name"] for column in columns
        }]
        if missing:
            raise StLockSchemaError(
                "Snapshot schema is missing required columns: " + ", ".join(missing)
            )
        row_count = connection.execute(f'SELECT COUNT(*) AS n FROM "{TABLE}"').fetchone()["n"]
        latest = connection.execute(
            f'SELECT MAX(trading_date) AS d FROM "{TABLE}"'
        ).fetchone()["d"]
        journal_mode = connection.execute("PRAGMA journal_mode").fetchone()[0]
        return {
            "tables": tables,
            "columns": columns,
            "indexes": indexes,
            "row_count": row_count,
            "latest_trading_date": latest,
            "journal_mode": journal_mode,
        }
    finally:
        connection.close()


def capture_snapshot(*, now=None) -> dict:
    """Copy the source database via the online backup API.

    Runs only from the management command. The source is opened read-only and
    no SQL is executed against it beyond the backup operation itself.
    """
    source = source_path()
    if not source.exists():
        raise StLockDbError("Source database was not found at the configured path.")
    if not source.is_file():
        raise StLockDbError("Configured source path is not a regular file.")

    directory = snapshot_dir()
    directory.mkdir(parents=True, exist_ok=True)
    final = snapshot_path()
    temporary = directory / f".snapshot-{uuid.uuid4().hex}.tmp"

    source_stat = source.stat()
    try:
        source_connection = _connect_ro(source)
        try:
            destination = sqlite3.connect(temporary)
            try:
                source_connection.backup(destination)
                # The snapshot must never carry a WAL sidecar of its own.
                destination.execute("PRAGMA journal_mode=DELETE")
                destination.commit()
            finally:
                destination.close()
        finally:
            source_connection.close()

        check = sqlite3.connect(temporary)
        try:
            integrity = check.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            check.close()
        if integrity != "ok":
            raise StLockDbError("Snapshot failed SQLite integrity verification.")

        os.replace(temporary, final)
        _restrict(final)
    except Exception:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
        raise

    schema = inspect_snapshot(final)
    captured_at = now or timezone.now()
    meta = {
        "captured_at": captured_at.isoformat(),
        "source_name": source.name,
        "source_size": source_stat.st_size,
        "source_mtime_ns": source_stat.st_mtime_ns,
        "snapshot_sha256": _sha256(final),
        "schema": schema,
    }
    _atomic_write_json(meta_path(), meta)
    _restrict(meta_path())
    return meta


def _read_meta() -> dict | None:
    path = meta_path()
    if not path.is_file():
        return None
    try:
        with open(path, "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as exc:
        raise StLockDbError("Snapshot metadata is unreadable.") from exc
    return data if isinstance(data, dict) else None


def _freshness(captured_at: str, now=None) -> str:
    now = now or timezone.now()
    try:
        captured = datetime.fromisoformat(captured_at)
    except (TypeError, ValueError):
        return "UNKNOWN"
    if captured.tzinfo is None:
        captured = captured.replace(tzinfo=dt_timezone.utc)
    age = (now - captured).total_seconds()
    if age <= FRESH_SECONDS:
        return "LIVE"
    if age <= DELAYED_SECONDS:
        return "DELAYED"
    return "STALE"


def read_rows(path: Path, *, limit: int = MAX_ROWS) -> list[dict]:
    connection = _connect_ro(path)
    try:
        columns = {
            row["name"] for row in connection.execute(f'PRAGMA table_info("{TABLE}")')
        }
        missing = [name for name in REQUIRED_COLUMNS if name not in columns]
        if missing:
            raise StLockSchemaError(
                "Snapshot schema is missing required columns: " + ", ".join(missing)
            )
        safe_limit = max(1, min(int(limit), MAX_ROWS))
        rows = connection.execute(
            f'SELECT trading_date, symbol, side, quantity, status, created_at '
            f'FROM "{TABLE}" ORDER BY trading_date DESC, symbol ASC LIMIT ?',
            (safe_limit,),
        ).fetchall()
        return [
            {
                "trading_date": row["trading_date"],
                "symbol": row["symbol"],
                "side": row["side"],
                "quantity": row["quantity"],
                "status": str(row["status"]).upper(),
                "created_at": row["created_at"],
            }
            for row in rows
        ]
    finally:
        connection.close()


def database_status(*, include_rows: bool = True, limit: int = MAX_ROWS) -> dict:
    """Safe status payload for the API and UI. Never exposes absolute paths."""
    source = source_path()
    source_exists = source.is_file()
    source_modified = None
    if source_exists:
        try:
            source_modified = datetime.fromtimestamp(
                source.stat().st_mtime, tz=dt_timezone.utc
            ).isoformat()
        except OSError:
            source_exists = False

    base = {
        "source": {
            "label": SOURCE_LABEL,
            "file": source.name,
            "exists": source_exists,
            "last_modified": source_modified,
        },
        "limitations": list(LIMITATIONS),
    }

    meta = _read_meta()
    snapshot = snapshot_path()
    if meta is None or not snapshot.is_file():
        return {
            **base,
            "available": False,
            "reason": (
                "No snapshot has been captured yet. Run "
                "`python manage.py capture_st_lock_snapshot` on the host that can "
                "read the ST database."
            ),
            "snapshot": None,
            "schema": None,
            "rows": [],
        }

    try:
        schema = inspect_snapshot(snapshot)
    except StLockDbError as exc:
        return {
            **base,
            "available": False,
            "reason": str(exc),
            "snapshot": {
                "captured_at": meta.get("captured_at"),
                "freshness": _freshness(meta.get("captured_at", "")),
            },
            "schema": None,
            "rows": [],
        }

    captured_at = meta.get("captured_at", "")
    age_seconds = None
    try:
        captured = datetime.fromisoformat(captured_at)
        if captured.tzinfo is None:
            captured = captured.replace(tzinfo=dt_timezone.utc)
        age_seconds = max(0, int((timezone.now() - captured).total_seconds()))
    except (TypeError, ValueError):
        pass

    payload = {
        **base,
        "available": True,
        "snapshot": {
            "captured_at": captured_at or None,
            "age_seconds": age_seconds,
            "freshness": _freshness(captured_at),
            "journal_mode": schema["journal_mode"],
        },
        "schema": {
            "tables": schema["tables"],
            "columns": schema["columns"],
            "indexes": schema["indexes"],
            "row_count": schema["row_count"],
            "latest_trading_date": schema["latest_trading_date"],
        },
        "rows": [],
    }
    if include_rows:
        try:
            payload["rows"] = read_rows(snapshot, limit=limit)
        except StLockDbError as exc:
            payload["available"] = False
            payload["reason"] = str(exc)
    return payload
