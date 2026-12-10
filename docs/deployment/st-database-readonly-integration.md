# ST Daily Touch — Read-Only Database Integration

Source requested: `/home/trader/STdailytouchzerodha/daily_entry_lock.sqlite3`
Status: **implemented and locally validated; production file not accessed from this workspace.**

---

## 1. Discovery findings

### 1.1 Production file could not be inspected from this environment

This repository was worked on from a Windows development host. The requested path exists only on
the production Ubuntu host, which this session is not permitted to contact (no SSH, no server
access, no production operations). There is no copy of the file in the workspace:

- `glob **/*.sqlite3` returned only `backend/data/db.sqlite3` (ShareMarket's own database).
- No mounted staging copy or fixture was supplied.

Therefore the following **could not be confirmed against the real file** and must be verified on
the host with `inspect_st_lock_snapshot` after a capture:

- whether the file currently exists;
- its journal mode (WAL vs DELETE);
- whether it is being written at the moment of capture;
- its actual row contents and row count.

No claim is made that any of these were verified.

### 1.2 Schema derived from the ST source (authoritative for the writer)

`STdailytouchzerodha/order_manager.py` is the only code that creates the database. It executes:

```sql
CREATE TABLE IF NOT EXISTS daily_entry_lock (
    trading_date TEXT NOT NULL,
    symbol TEXT NOT NULL,
    side TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    PRIMARY KEY (trading_date, symbol)
)
```

- **Tables:** exactly one (`daily_entry_lock`).
- **Columns:** `trading_date`, `symbol`, `side`, `quantity`, `status`, `created_at`.
- **Primary key:** `(trading_date, symbol)` — one entry attempt per symbol per IST trading date.
- **Secondary indexes:** none are created.
- **Journal mode:** not configured by ST. `sqlite3.connect()` uses the default (normally DELETE);
  WAL is not enabled in code, but the production file's mode is unverified.

### 1.3 Write behaviour

Writes occur only on entry attempts and their outcomes:

- `INSERT OR IGNORE` on a new entry reservation (`status='RESERVED'`);
- `UPDATE status` after a confirmed fill (`FILLED`), uncertain submission (`ENTRY_UNCERTAIN`) or
  other caller-supplied statuses;
- `DELETE` only when a rejection/cancellation is confirmed with a verified zero fill.

It is not continuously written; activity is concentrated around entry attempts. Any row means “an
entry was attempted or its status recorded”, **not** that an order filled or a position exists.

### 1.4 What the database does NOT contain

It contains **no** broker order IDs, order statuses, fill quantities, prices, positions, P&L, trade
history, SL/target values, or broker verification. Therefore it cannot populate the requested
position/order UI, and ShareMarket does not derive any of those from it.

**Additional sources required for that information:**

1. The Phase 14D adapter snapshot (`tool_positions_today.json`, `closed_trades_today.json`,
   `broker_duplicate_today.json`) — strategy-reported, never broker-confirmed.
2. Broker order/position APIs for broker-confirmed fills and protection — not integrated, and
   requires a separately approved live adapter.
3. ST runtime state (`tool_positions_today.json`) for remaining quantity and SL — already in the
   adapter allowlist, but not yet exposed by the API.

Until those are surfaced, positions/orders remain `—` with an explicit reason.

### 1.5 Sensitive data

The table has no credentials, tokens, account numbers or prices. Reports and UI screenshots in this
document were produced from a **synthetic fixture** with the same schema, not from production rows.

---

## 2. Safe access method (implemented)

```
ST host file (owned by ST)
        │  sqlite3 read-only URI (mode=ro) + online backup API
        ▼
ShareMarket snapshot dir (0600, outside the ST directory)
        │  atomic replace + integrity_check
        ▼
Django API reads the SNAPSHOT only (mode=ro, PRAGMA query_only)
```

- **No request-time access to the original file.** Only `capture_st_lock_snapshot` opens it.
- **Read-only URI** (`file:...?mode=ro`) plus `PRAGMA query_only=ON` on the source connection.
- **Online backup API** (`Connection.backup`) for a consistent copy without stopping ST.
- Snapshot is written to a temporary file, integrity-checked, then atomically replaced.
- Snapshot journal mode is forced to DELETE; no `-wal`/`-shm` sidecars are retained.
- Snapshot and metadata are chmod 0600 where the platform supports it.
- The snapshot directory is ShareMarket-owned (`ST_LOCK_SNAPSHOT_DIR`, default
  `<DATA_DIR>/st_lock_snapshots`), never inside `/home/trader/STdailytouchzerodha`.
- **No Django ORM, migration, router or raw write touches this database.** `DATABASES` contains only
  ShareMarket's own database; migrations target it as before.

### Direct read-only access to the original

Not enabled. Even with `mode=ro`, a long-lived connection can interact with WAL checkpointing and
file locks on an actively written file. The backup API is the approved method. Direct access would
need explicit approval and a documented concurrency review.

---

## 3. ShareMarket integration

| Layer | Artefact |
|---|---|
| Data access | `backend/apps/integration/st_lock_db.py` |
| Capture command | `python manage.py capture_st_lock_snapshot` |
| Discovery command | `python manage.py inspect_st_lock_snapshot` |
| API | `GET /api/v1/integration/st-operational-database/?limit=200` (permission `integration.view`) |
| UI | ST Daily Touch page → “Operational database” panel |
| Frontend service | `frontend/src/services/stOperational.ts` |

API response exposes only:

- source label/file name/existence/last-modified;
- snapshot capture time, age, freshness (LIVE ≤120 s, DELAYED ≤900 s, else STALE) and journal mode;
- schema tables/columns/indexes/row count/latest trading date;
- the six lock columns per row;
- explicit limitations.

It does **not** expose absolute paths, snapshot hashes beyond the capture command output, raw
SQLite pages, or any financial values.

UI shows the source as **“ST Daily Touch — operational database (read-only snapshot)”**, a
“Not a trade ledger” warning, freshness, snapshot metadata, and the lock table. When no snapshot
exists it shows an honest empty state with the exact command to run.

---

## 4. Validation performed (local)

`backend/apps/integration/tests/test_st_lock_db.py` — **17 tests, all passing**:

- source SHA-256 and size unchanged after capture (and after repeated capture);
- snapshot opened read-only; `INSERT` raises `OperationalError`;
- no WAL sidecar created for the snapshot;
- WAL-mode source copied consistently;
- missing source and unexpected schema rejected;
- status never leaks the absolute source/snapshot path;
- rows limited/sorted; freshness computed from capture time;
- API requires authentication, returns honest unavailable state, exposes only lock columns.

Full regression:

```text
python manage.py test --settings=config.settings.testing   Ran 591 tests — OK
python manage.py check                                     No issues
python manage.py makemigrations --check --dry-run          No changes detected
npm run typecheck                                          exit 0
npm run build                                              90 modules — OK
```

Visual check (synthetic fixture, not production data):

- `docs/deployment/screenshots/st-operational-database-1440-light.png`
- `docs/deployment/screenshots/st-operational-database-1440-dark.png`
- `docs/deployment/screenshots/st-operational-database-390-light.png`

The fixture contained four rows; the panel displayed them with correct freshness, status chips and
the “not a trade ledger” warning.

---

## 5. Host runbook (approved deployment step, not executed here)

1. Confirm the file and its mode **without opening it for writes**:
   `ls -l /home/trader/STdailytouchzerodha/daily_entry_lock.sqlite3`
2. Configure ShareMarket (environment):
   - `ST_LOCK_DB_PATH=/home/trader/STdailytouchzerodha/daily_entry_lock.sqlite3`
   - `ST_LOCK_SNAPSHOT_DIR=/var/lib/sharemarket/st_lock_snapshots` (or another ShareMarket-owned
     directory, mode 0750, not under the ST app)
3. Ensure the ShareMarket service user has **read** access to the file and its directory, and write
   access only to the snapshot directory.
4. Capture: `python manage.py capture_st_lock_snapshot`.
5. Inspect schema (no rows printed): `python manage.py inspect_st_lock_snapshot`.
6. Schedule capture every 1–5 minutes via systemd timer/cron on the Django host. Each run reads
   the source through the backup API; it does not stop or restart ST.
7. Re-run the capture after any ST restart; stale snapshots are labelled STALE automatically.

No migrations, schema changes, service restarts or writes to the ST file occur in this procedure.

---

## 6. Limitations and required approvals

1. **Production discovery is unverified.** Existence, journal mode, active writes and contents must
   be confirmed on the host using the commands above.
2. **The database is insufficient for orders/positions.** Those require the adapter snapshot and,
   for broker-confirmed data, a separately approved broker integration.
3. **Freshness is snapshot age, not live service state.** A recent snapshot does not prove ST is
   running; service status remains separately derived (Phase 14E).
4. **No automatic capture yet.** The command must be scheduled; until then the panel will show the
   last capture or an empty state.
5. **Snapshot storage** must be backed up/retained according to the platform's data policy; it
   contains operational symbols and quantities.
6. **Approval required** to run the capture on the production host, to schedule it, and to grant the
   ShareMarket service user read access to the ST directory.

No production system was modified during this work.
