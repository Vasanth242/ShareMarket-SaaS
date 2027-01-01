"""Read-only adapter for the standalone Index-ST V3.4 PAPER journal.

The V3.4 runtime owns its SQLite database. This module opens it with
``mode=ro`` and ``PRAGMA query_only=ON``; it never creates tables or executes
writes. It is intentionally tolerant of a missing database, an in-progress
session, and missing optional journal tables.
"""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

RUNTIME_VERSION = "V3.4"
PRIMARY_MODEL = "M11"

V34_EVENT_TYPE_MAP = {
    "MARK": "SIGNAL",
    "SETUP": "SIGNAL",
    "REPLACED": "SIGNAL",
    "EXTEND": "SIGNAL",
    "READY": "SIGNAL",
    "BUY": "ENTRY",
    "ENTRY": "ENTRY",
    "TRAIL": "TRAIL",
    "WAIT": "EXIT_PENDING",
    "GAP": "GAP",
    "RESTORED": "RESTORED",
    "CLOSE": "TRADE_CLOSED",
    "CANCEL": "SETUP_CANCELLED",
    "RETRY_ELIGIBLE": "RETRY_ELIGIBLE",
}

_REQUIRED_TABLES = ("paper_events", "paper_state")
_OPTIONAL_TABLES = ("health", "events", "outbox")


def map_event_type(kind: str) -> str:
    value = str(kind or "").strip().upper()
    return V34_EVENT_TYPE_MAP.get(value, value[:64])


def _now_ist_date() -> date:
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Asia/Kolkata")).date()


def _parse_timestamp(value: Any) -> Optional[datetime]:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        from zoneinfo import ZoneInfo

        parsed = parsed.replace(tzinfo=ZoneInfo("Asia/Kolkata"))
    return parsed


def _utc_iso(value: Optional[datetime]) -> Optional[str]:
    if value is None:
        return None
    from datetime import timezone as dt_timezone

    return value.astimezone(dt_timezone.utc).isoformat()


def _json_object(value: Any) -> Tuple[Optional[dict], Optional[str]]:
    if isinstance(value, dict):
        return value, None
    if not isinstance(value, str) or not value.strip():
        return None, "empty payload"
    try:
        parsed = json.loads(value)
    except (TypeError, ValueError) as exc:
        return None, f"{type(exc).__name__}: {exc}"
    if not isinstance(parsed, dict):
        return None, "payload is not a JSON object"
    return parsed, None


def _number(value: Any) -> float:
    if isinstance(value, bool) or value is None:
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _db_uri(path: Path) -> str:
    # Path.as_uri() percent-encodes spaces and is accepted by SQLite URI mode.
    return f"{path.resolve().as_uri()}?mode=ro"


class V34Reader:
    """One-shot read-only access to a V3.4 journal."""

    def __init__(self, database: str | Path):
        self.database = Path(database)

    def _connect(self) -> Tuple[Optional[sqlite3.Connection], Dict[str, Any]]:
        info: Dict[str, Any] = {
            "available": False,
            "read_only": True,
            "wal_mode": None,
            "error": None,
            "tables": [],
            "missing_tables": [],
        }
        if not self.database.is_file():
            info["error"] = "database_not_found"
            info["missing_tables"] = list(_REQUIRED_TABLES)
            return None, info
        try:
            conn = sqlite3.connect(
                _db_uri(self.database),
                uri=True,
                timeout=5.0,
                check_same_thread=False,
            )
            conn.row_factory = sqlite3.Row
            # Connection-level guard: even accidental SQL writes are rejected.
            conn.execute("PRAGMA query_only=ON")
            conn.execute("PRAGMA busy_timeout=5000")
            journal = conn.execute("PRAGMA journal_mode").fetchone()
            info["wal_mode"] = str(journal[0]).lower() if journal else None
            tables = {
                str(row[0])
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            info["tables"] = sorted(tables)
            info["missing_tables"] = [
                name
                for name in (*_REQUIRED_TABLES, *_OPTIONAL_TABLES)
                if name not in tables
            ]
            info["available"] = True
            return conn, info
        except sqlite3.Error as exc:
            info["error"] = f"{type(exc).__name__}: {exc}"
            return None, info

    def _table_exists(self, conn: sqlite3.Connection, name: str) -> bool:
        row = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
            (name,),
        ).fetchone()
        return row is not None

    def latest_seq(self) -> int:
        conn, _info = self._connect()
        if conn is None:
            return 0
        try:
            if not self._table_exists(conn, "paper_events"):
                return 0
            row = conn.execute(
                "SELECT COALESCE(MAX(seq), 0) FROM paper_events WHERE model=?",
                (PRIMARY_MODEL,),
            ).fetchone()
            return int(row[0] or 0) if row else 0
        except sqlite3.Error:
            return 0
        finally:
            conn.close()

    def read_events(
        self,
        *,
        after_seq: int = 0,
        limit: Optional[int] = None,
        model: str = PRIMARY_MODEL,
        include_other_models: bool = False,
    ) -> Dict[str, Any]:
        conn, info = self._connect()
        if conn is None:
            return {
                "database": info,
                "events": [],
                "malformed": [],
                "processed": 0,
            }
        try:
            if not self._table_exists(conn, "paper_events"):
                return {
                    "database": info,
                    "events": [],
                    "malformed": [],
                    "processed": 0,
                }
            sql = (
                "SELECT seq, day, name, model, t, kind, payload "
                "FROM paper_events WHERE seq > ?"
            )
            params: List[Any] = [int(after_seq)]
            if not include_other_models:
                sql += " AND model = ?"
                params.append(model)
            sql += " ORDER BY seq"
            if limit is not None:
                sql += " LIMIT ?"
                params.append(max(int(limit), 0))
            rows = conn.execute(sql, params).fetchall()
            events: List[Dict[str, Any]] = []
            malformed: List[Dict[str, Any]] = []
            for row in rows:
                payload, error = _json_object(row["payload"])
                if payload is None:
                    malformed.append(
                        {
                            "seq": row["seq"],
                            "day": row["day"],
                            "name": row["name"],
                            "model": row["model"],
                            "t": row["t"],
                            "kind": row["kind"],
                            "error": error,
                            "raw_payload": row["payload"],
                        }
                    )
                    continue
                events.append(self._event_dict(row, payload))
            return {
                "database": info,
                "events": events,
                "malformed": malformed,
                "processed": len(rows),
            }
        except sqlite3.Error as exc:
            info["error"] = f"{type(exc).__name__}: {exc}"
            return {
                "database": info,
                "events": [],
                "malformed": [],
                "processed": 0,
            }
        finally:
            conn.close()

    def _event_dict(self, row: sqlite3.Row, payload: dict) -> Dict[str, Any]:
        timestamp = _parse_timestamp(row["t"])
        kind = str(row["kind"] or "").strip().upper()
        return {
            "seq": row["seq"],
            "day": str(row["day"] or ""),
            "name": str(row["name"] or ""),
            "model": str(row["model"] or ""),
            "timestamp": row["t"],
            "timestamp_utc": _utc_iso(timestamp),
            "kind": kind,
            "event_type": map_event_type(kind),
            "payload": payload,
            "payload_error": None,
        }

    def read_state(self) -> Dict[str, Any]:
        conn, info = self._connect()
        if conn is None:
            return {
                "database": info,
                "day": None,
                "books": {},
                "error": None,
                "open_positions": [],
                "pending_setups": [],
            }
        try:
            if not self._table_exists(conn, "paper_state"):
                return {
                    "database": info,
                    "day": None,
                    "books": {},
                    "error": None,
                    "open_positions": [],
                    "pending_setups": [],
                }
            row = conn.execute(
                "SELECT day, state FROM paper_state ORDER BY day DESC LIMIT 1"
            ).fetchone()
            if row is None:
                return {
                    "database": info,
                    "day": None,
                    "books": {},
                    "error": None,
                    "open_positions": [],
                    "pending_setups": [],
                }
            books, error = _json_object(row["state"])
            open_positions: List[Dict[str, Any]] = []
            pending_setups: List[Dict[str, Any]] = []
            if isinstance(books, dict):
                for key, book in books.items():
                    if not isinstance(book, dict) or book.get("model") != PRIMARY_MODEL:
                        continue
                    item = self._book_summary(str(key), book)
                    if "entry" in book:
                        open_positions.append({"status": "OPEN", **item})
                    else:
                        pending_setups.append({"status": "PENDING", **item})
            return {
                "database": info,
                "day": str(row["day"]) if row["day"] else None,
                "books": books if isinstance(books, dict) else {},
                "error": error,
                "open_positions": open_positions,
                "pending_setups": pending_setups,
            }
        except sqlite3.Error as exc:
            info["error"] = f"{type(exc).__name__}: {exc}"
            return {
                "database": info,
                "day": None,
                "books": {},
                "error": info["error"],
                "open_positions": [],
                "pending_setups": [],
            }
        finally:
            conn.close()

    def _book_summary(self, key: str, book: Dict[str, Any]) -> Dict[str, Any]:
        side = "CE" if book.get("d") == 1 else "PE"
        return {
            "key": key,
            "index_name": book.get("name"),
            "model": book.get("model"),
            "symbol": book.get("symbol"),
            "token": book.get("token"),
            "side": side,
            "strike": book.get("strike"),
            "expiry": book.get("expiry"),
            "lot_size": book.get("size"),
            "left_lots": book.get("left"),
            "entry_paise": book.get("entry"),
            "stop_paise": book.get("stop"),
            "trail_paise": book.get("trail"),
            "stage": book.get("stage"),
            "peak_r": book.get("peak"),
            "pending": book.get("pending"),
            "mark": book.get("mark"),
            "at": book.get("at"),
            "gap": book.get("gap"),
            "level": book.get("level"),
            "option_high_paise": book.get("oh"),
            "option_low_paise": book.get("ol"),
            "reentry": bool(book.get("reentry")),
        }

    def read_health(self, *, limit: int = 50) -> Dict[str, Any]:
        conn, info = self._connect()
        if conn is None:
            return {"database": info, "latest": None, "recent": []}
        try:
            if not self._table_exists(conn, "health"):
                return {"database": info, "latest": None, "recent": []}
            rows = conn.execute(
                "SELECT day, t, token, status FROM health ORDER BY t DESC LIMIT ?",
                (max(int(limit), 0),),
            ).fetchall()
            recent = [
                {
                    "day": str(row["day"] or ""),
                    "timestamp": row["t"],
                    "timestamp_utc": _utc_iso(_parse_timestamp(row["t"])),
                    "token": row["token"],
                    "status": str(row["status"] or ""),
                }
                for row in rows
            ]
            return {"database": info, "latest": recent[0] if recent else None, "recent": recent}
        except sqlite3.Error as exc:
            info["error"] = f"{type(exc).__name__}: {exc}"
            return {"database": info, "latest": None, "recent": []}
        finally:
            conn.close()

    def read_closed_trades(self, *, limit: int = 100) -> List[Dict[str, Any]]:
        conn, info = self._connect()
        if conn is None:
            return []
        try:
            if not self._table_exists(conn, "paper_events"):
                return []
            rows = conn.execute(
                "SELECT seq, day, name, model, t, kind, payload "
                "FROM paper_events WHERE model=? AND kind='CLOSE' "
                "ORDER BY seq DESC LIMIT ?",
                (PRIMARY_MODEL, max(int(limit), 0)),
            ).fetchall()
            result = []
            for row in rows:
                payload, error = _json_object(row["payload"])
                if payload is None:
                    continue
                result.append(
                    {
                        "event_id": f"v34:{row['day']}:{row['seq']}",
                        "seq": row["seq"],
                        "day": str(row["day"] or ""),
                        "timestamp": row["t"],
                        "timestamp_utc": _utc_iso(_parse_timestamp(row["t"])),
                        "index_name": row["name"],
                        "model": row["model"],
                        "kind": row["kind"],
                        "payload": payload,
                        "net": payload.get("net"),
                        "gross": payload.get("gross"),
                        "fees": payload.get("fees"),
                        "slip": payload.get("slip"),
                    }
                )
            return result
        except sqlite3.Error:
            return []
        finally:
            conn.close()

    def daily_performance(self, day: Optional[str] = None) -> Dict[str, Any]:
        target = day or str(_now_ist_date())
        conn, info = self._connect()
        result: Dict[str, Any] = {
            "day": target,
            "closed_trades": 0,
            "wins": 0,
            "losses": 0,
            "gross_pnl": 0.0,
            "estimated_fees": 0.0,
            "slippage": 0.0,
            "estimated_net_pnl": 0.0,
            "by_index": {},
            "available": bool(info.get("available")),
            "error": info.get("error"),
        }
        if conn is None:
            return result
        try:
            if not self._table_exists(conn, "paper_events"):
                return result
            rows = conn.execute(
                "SELECT day, name, payload FROM paper_events "
                "WHERE day=? AND model=? AND kind='CLOSE'",
                (target, PRIMARY_MODEL),
            ).fetchall()
            by_index: Dict[str, Dict[str, Any]] = {}
            for row in rows:
                payload, error = _json_object(row["payload"])
                if payload is None:
                    continue
                net = _number(payload.get("net"))
                gross = _number(payload.get("gross"))
                fees = _number(payload.get("fees"))
                slip = _number(payload.get("slip"))
                result["closed_trades"] += 1
                result["wins"] += int(net > 0)
                result["losses"] += int(net < 0)
                result["gross_pnl"] += gross
                result["estimated_fees"] += fees
                result["slippage"] += slip
                result["estimated_net_pnl"] += net
                name = str(row["name"] or "")
                bucket = by_index.setdefault(
                    name,
                    {
                        "closed_trades": 0,
                        "wins": 0,
                        "gross_pnl": 0.0,
                        "estimated_fees": 0.0,
                        "slippage": 0.0,
                        "estimated_net_pnl": 0.0,
                    },
                )
                bucket["closed_trades"] += 1
                bucket["wins"] += int(net > 0)
                bucket["gross_pnl"] += gross
                bucket["estimated_fees"] += fees
                bucket["slippage"] += slip
                bucket["estimated_net_pnl"] += net
            for bucket in by_index.values():
                bucket["losses"] = bucket["closed_trades"] - bucket["wins"]
            result["by_index"] = by_index
            return result
        except sqlite3.Error as exc:
            result["error"] = f"{type(exc).__name__}: {exc}"
            return result
        finally:
            conn.close()

    def read_journal_metadata(self) -> Dict[str, Any]:
        conn, info = self._connect()
        if conn is None:
            return {
                "database": info,
                "journal_events": [],
                "outbox": None,
            }
        try:
            journal_events: List[Dict[str, Any]] = []
            if self._table_exists(conn, "events"):
                rows = conn.execute(
                    "SELECT seq, payload FROM events ORDER BY seq DESC LIMIT 50"
                ).fetchall()
                for row in rows:
                    payload, error = _json_object(row["payload"])
                    if payload is None:
                        continue
                    journal_events.append({"seq": row["seq"], "payload": payload})
            outbox = None
            if self._table_exists(conn, "outbox"):
                row = conn.execute(
                    "SELECT COUNT(*), COALESCE(SUM(CASE WHEN sent=0 THEN 1 ELSE 0 END), 0) "
                    "FROM outbox"
                ).fetchone()
                outbox = {"total": row[0], "pending": row[1]}
            return {
                "database": info,
                "journal_events": journal_events,
                "outbox": outbox,
            }
        except sqlite3.Error as exc:
            info["error"] = f"{type(exc).__name__}: {exc}"
            return {"database": info, "journal_events": [], "outbox": None}
        finally:
            conn.close()

    def read_snapshot(
        self,
        *,
        day: Optional[str] = None,
        event_limit: int = 100,
        health_limit: int = 50,
    ) -> Dict[str, Any]:
        state = self.read_state()
        events = self.read_events(limit=event_limit)
        health = self.read_health(limit=health_limit)
        trades = self.read_closed_trades(limit=event_limit)
        performance = self.daily_performance(day)
        metadata = self.read_journal_metadata()
        latest_times = [
            _parse_timestamp(item.get("timestamp"))
            for item in events.get("events", [])
            if item.get("timestamp")
        ]
        if health.get("latest"):
            latest_times.append(_parse_timestamp(health["latest"].get("timestamp")))
        latest_times = [item for item in latest_times if item is not None]
        last_activity = max(latest_times) if latest_times else None
        database = events.get("database") or state.get("database") or {}
        return {
            "version": RUNTIME_VERSION,
            "database": {
                "available": bool(database.get("available")),
                "read_only": True,
                "wal_mode": database.get("wal_mode"),
                "error": database.get("error"),
                "missing_tables": database.get("missing_tables", []),
            },
            "events": events.get("events", []),
            "malformed_events": events.get("malformed", []),
            "open_positions": state.get("open_positions", []),
            "pending_setups": state.get("pending_setups", []),
            "closed_trades": trades,
            "feed_health": health,
            "last_activity_at": _utc_iso(last_activity),
            "daily_performance": performance,
            "state_day": state.get("day"),
            "journal": {
                "events": metadata.get("journal_events", []),
                "outbox": metadata.get("outbox"),
            },
        }


def read_v34_snapshot(
    database: str | Path,
    *,
    day: Optional[str] = None,
    event_limit: int = 100,
    health_limit: int = 50,
) -> Dict[str, Any]:
    return V34Reader(database).read_snapshot(
        day=day, event_limit=event_limit, health_limit=health_limit
    )


def read_v34_events(
    database: str | Path,
    *,
    after_seq: int = 0,
    limit: Optional[int] = None,
) -> Dict[str, Any]:
    return V34Reader(database).read_events(
        after_seq=after_seq, limit=limit, model=PRIMARY_MODEL
    )
