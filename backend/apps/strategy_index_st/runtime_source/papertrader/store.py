"""SQLite persistence with additive migrations and non-destructive partial updates."""
import json
import logging
import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock

from .telemetry import TelemetryExporter

SCHEMA = """
CREATE TABLE IF NOT EXISTS signals (
 signal_id TEXT PRIMARY KEY, index_name TEXT, side TEXT, signal_time TEXT,
 marked_high REAL, marked_low REAL, status TEXT, confirmation_time TEXT,
 cancel_reason TEXT, option_symbol TEXT, option_token INTEGER, option_sl REAL,
 setup_json TEXT, option_signal_high REAL, option_signal_low REAL, target_range REAL, trigger_time TEXT
);
CREATE TABLE IF NOT EXISTS trades (
 trade_id TEXT PRIMARY KEY, signal_id TEXT, index_name TEXT, side TEXT,
 option_symbol TEXT, expiry TEXT, strike REAL, quantity INTEGER,
 signal_time TEXT, entry_time TEXT, entry_price REAL, initial_sl REAL,
 trailing_active INTEGER DEFAULT 0, highest_premium REAL, active_sl REAL,
 exit_time TEXT, exit_price REAL, exit_reason TEXT, gross_pnl REAL,
 return_pct REAL, status TEXT, instrument_token INTEGER, exchange TEXT,
 position_json TEXT, remaining_quantity INTEGER, original_quantity INTEGER, spot_sl REAL,
 premium_trailing_sl REAL, target_range REAL, target1 REAL, target2 REAL, target3 REAL,
 target_stage INTEGER DEFAULT 0, remaining_lots INTEGER, lot_size INTEGER, realized_pnl REAL,
 partial_exits_json TEXT
);
CREATE TABLE IF NOT EXISTS events (
 id INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT, event_time TEXT, index_name TEXT,
 trade_id TEXT, event_type TEXT, message TEXT, exported INTEGER DEFAULT 0
);
"""

# Add any expected column missing from older installations. Never drop/recreate tables.
EXPECTED = {
 "signals": {
  "signal_id":"TEXT", "index_name":"TEXT", "side":"TEXT", "signal_time":"TEXT",
  "marked_high":"REAL", "marked_low":"REAL", "status":"TEXT", "confirmation_time":"TEXT",
  "cancel_reason":"TEXT", "option_symbol":"TEXT", "option_token":"INTEGER", "option_sl":"REAL",
  "setup_json":"TEXT", "option_signal_high":"REAL", "option_signal_low":"REAL",
  "target_range":"REAL", "trigger_time":"TEXT",
 },
 "trades": {
  "trade_id":"TEXT", "signal_id":"TEXT", "index_name":"TEXT", "side":"TEXT",
  "option_symbol":"TEXT", "expiry":"TEXT", "strike":"REAL", "quantity":"INTEGER",
  "signal_time":"TEXT", "entry_time":"TEXT", "entry_price":"REAL", "initial_sl":"REAL",
  "trailing_active":"INTEGER DEFAULT 0", "highest_premium":"REAL", "active_sl":"REAL",
  "exit_time":"TEXT", "exit_price":"REAL", "exit_reason":"TEXT", "gross_pnl":"REAL",
  "return_pct":"REAL", "status":"TEXT", "instrument_token":"INTEGER", "exchange":"TEXT",
  "position_json":"TEXT", "remaining_quantity":"INTEGER", "original_quantity":"INTEGER",
  "spot_sl":"REAL", "premium_trailing_sl":"REAL", "target_range":"REAL",
  "target1":"REAL", "target2":"REAL", "target3":"REAL", "target_stage":"INTEGER DEFAULT 0",
  "remaining_lots":"INTEGER", "lot_size":"INTEGER", "realized_pnl":"REAL", "partial_exits_json":"TEXT",
 },
 "events": {"event_id":"TEXT", "event_time":"TEXT", "index_name":"TEXT", "trade_id":"TEXT", "event_type":"TEXT", "message":"TEXT", "exported":"INTEGER DEFAULT 0"}
}

class Store:
 def __init__(self, path, telemetry_path=None):
  Path(path).parent.mkdir(parents=True, exist_ok=True)
  self.db=sqlite3.connect(path, check_same_thread=False)
  self.db.row_factory=sqlite3.Row
  self.lock=RLock()
  self.telemetry=TelemetryExporter(telemetry_path)
  with self.lock:
   self.db.execute("PRAGMA journal_mode=WAL")
   self.db.execute("PRAGMA busy_timeout=5000")
   self.db.executescript(SCHEMA)
   self._migrate()
   self.db.commit()
  self.export_pending()

 def _columns(self, table):
  return {r["name"] for r in self.db.execute(f"PRAGMA table_info({table})").fetchall()}

 def _migrate(self):
  for table, columns in EXPECTED.items():
   existing=self._columns(table)
   for name, declaration in columns.items():
    if name not in existing:
     self.db.execute(f"ALTER TABLE {table} ADD COLUMN {name} {declaration}")
  rows=self.db.execute("SELECT id FROM events WHERE event_id IS NULL OR event_id=''").fetchall()
  for row in rows:
   # Historical events predate export. Mark them exported so migration does not
   # replay an old session into ShareMarket notifications.
   self.db.execute("UPDATE events SET event_id=?, exported=1 WHERE id=?",
                   (uuid.uuid4().hex, row["id"]))
  self.db.execute(
      "CREATE UNIQUE INDEX IF NOT EXISTS idx_events_event_id ON events(event_id)")

 def _upsert(self, table, row, key):
  allowed=self._columns(table)
  columns=[k for k in row if k in allowed]
  if key not in columns:
   raise ValueError(f"Missing primary key {key} for {table}")
  names=",".join(f'"{c}"' for c in columns)
  marks=",".join("?" for _ in columns)
  updates=[c for c in columns if c != key]
  sql=f'INSERT INTO "{table}" ({names}) VALUES ({marks})'
  if updates:
   sql += f' ON CONFLICT("{key}") DO UPDATE SET ' + ",".join(f'"{c}"=excluded."{c}"' for c in updates)
  with self.lock:
   self.db.execute(sql,[row[c] for c in columns])
   self.db.commit()

 def signal(self,row): self._upsert("signals",row,"signal_id")
 def trade(self,row): self._upsert("trades",row,"trade_id")

 def event(self,ts,index_name,trade_id,event_type,message):
  event_id=uuid.uuid4().hex
  with self.lock:
   self.db.execute(
       "INSERT INTO events(event_id,event_time,index_name,trade_id,event_type,message,exported) "
       "VALUES(?,?,?,?,?,?,0)",
       (event_id,ts,index_name,trade_id,event_type,message))
   self.db.commit()
  self.export_pending()
  return event_id

 def export_pending(self):
  """Export committed, unexported events without blocking strategy decisions."""
  if not self.telemetry.enabled:
   return 0
  exported=0
  with self.lock:
   rows=self.db.execute(
       "SELECT id,event_id,event_time,index_name,trade_id,event_type,message "
       "FROM events WHERE exported=0 ORDER BY id").fetchall()
  for row in rows:
   try:
    stamp=datetime.fromisoformat(str(row["event_time"]).replace("Z","+00:00"))
    if stamp.tzinfo is None:
     stamp=stamp.replace(tzinfo=timezone.utc)
    record={
        "event_id": row["event_id"],
        "timestamp_utc": stamp.astimezone(timezone.utc).isoformat(),
        "timestamp_ist": str(row["event_time"]),
        "strategy_id": "index-st",
        "source": "index-st-paper-runtime",
        "event_type": row["event_type"],
        "index_name": row["index_name"],
        "trade_id": row["trade_id"] or "",
        "message": row["message"],
        "payload": {"message": row["message"]},
    }
    self.telemetry.append(record)
   except Exception:
    logging.exception("Index-ST telemetry export failed; event retained for retry")
    break
   with self.lock:
    self.db.execute("UPDATE events SET exported=1 WHERE id=?", (row["id"],))
    self.db.commit()
   exported += 1
  return exported

 def load_pending_signals(self,index_name):
  with self.lock:
   rows=self.db.execute("SELECT * FROM signals WHERE index_name=? AND status='PENDING' ORDER BY signal_time",(index_name,)).fetchall()
  return [dict(r) for r in rows]

 def load_open_trades(self,index_name):
  with self.lock:
   rows=self.db.execute("SELECT * FROM trades WHERE index_name=? AND status='OPEN' ORDER BY entry_time",(index_name,)).fetchall()
  return [dict(r) for r in rows]

 def close(self):
  with self.lock:
   if self.db:
    self.db.commit(); self.db.close(); self.db=None
