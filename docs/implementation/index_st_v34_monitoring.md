# Index-ST V3.4 Monitoring Integration

Status: **LOCAL IMPLEMENTATION / NOT DEPLOYED**
Date: 2026-12-31

## Runtime boundary

- **V3.4 is an independent Python PAPER application** under
  `Index-ST/V34_Server/`. Its M11 strategy logic, execution rules and SQLite
  journal remain owned by that application.
- The V3.4 source was not modified by this integration.
- ShareMarket does **not** run V3.4 as a Django management process, does not
  write to `v34.sqlite3`, and does not expose broker execution.
- ShareMarket reads the V3.4 journal through SQLite URI `mode=ro` with
  `PRAGMA query_only=ON`. It never executes schema or data writes.
- The runtime DB default is `/var/lib/st-v34/v34.sqlite3`, configured by
  `INDEX_ST_RUNTIME_DB`. The V3.4 journal remains WAL-compatible.

## V3.4 journal tables read

- `paper_events(seq, day, name, model, t, kind, payload)`
- `paper_state(day, state)` — authoritative current open/pending books
- `health(day, t, token, status)` — feed/runtime health rows
- `events(seq, payload)` and `outbox(seq, body, sent)` — optional journal
  metadata; outbox message bodies are not exposed by the API

Only `model='M11'` events are primary monitoring events. Other models can be
read explicitly through `V34Reader.read_events(include_other_models=True)`.

### M11 event mapping

| V3.4 kind | ShareMarket event type | Meaning |
|---|---|---|
| `MARK`, `SETUP`, `REPLACED`, `EXTEND`, `READY` | `SIGNAL` | setup lifecycle |
| `BUY`, `ENTRY` | `ENTRY` | paper entry |
| `TRAIL` | `TRAIL` | target/trailing event; not a closed trade |
| `WAIT` | `EXIT_PENDING` | pending exit/fill |
| `GAP` | `GAP` | feed/candle gap warning |
| `RESTORED` | `RESTORED` | feed restored |
| `CLOSE` | `TRADE_CLOSED` | completed trade |
| `CANCEL` | `SETUP_CANCELLED` | setup cancelled |
| `RETRY_ELIGIBLE` | `RETRY_ELIGIBLE` | retry candidate |

`paper_state` is authoritative for current positions and pending setups. A
position is open only when its M11 book contains `entry`; pending M11 books
are exposed separately.

## Ingestion

Command:

```bash
cd /home/trader/sharemarket-staging/app/backend
/home/trader/sharemarket-staging/.venv/bin/python manage.py \
  ingest_index_st_v34 --database /var/lib/st-v34/v34.sqlite3
```

Options:

- `--database` — override `INDEX_ST_RUNTIME_DB`
- `--limit` — maximum new M11 events per run (default 500)

Identifiers are deterministic: `v34:<day>:<seq>`. Ingestion is idempotent via
the existing `IndexSTEvent.event_id` uniqueness constraint. Original V3.4
payloads are retained. Malformed payloads are recorded in
`IndexSTQuarantine`; the byte/sequence offset is tracked in
`IndexSTIngestionState` under `v34:<database-name>`.

Notifications remain disabled unless both `INDEX_ST_NOTIFICATIONS_ENABLED=true`
and a valid `INDEX_ST_OWNER_EMAIL` are configured. No Telegram message is sent
by this integration.

## API endpoints

All endpoints require authentication and the existing `strategies.view`
permission:

- `GET /api/v1/index-st/status/` — V3.4 version, PAPER mode, runtime DB
  availability, runtime health, last event, open positions, pending setups,
  today's closed trades, today's estimated net P&L and ingestion status.
- `GET /api/v1/index-st/events/` — ingested event history from
  `IndexSTEvent`.
- `GET /api/v1/index-st/positions/` — current V3.4 open positions and pending
  setups from `paper_state`.
- `GET /api/v1/index-st/trades/` — V3.4 M11 `CLOSE` trade history.
- `GET /api/v1/index-st/performance/?day=YYYY-MM-DD` — daily M11 performance.

The status response does not expose broker tokens, secrets or environment
values. V3.4 premium fields remain in the V3.4 journal's documented units
(paise); daily performance uses V3.4 `net` estimates in rupees.

## Plugin metadata

Plugin ID remains `index-st-paper`. Metadata now identifies the strategy as
**Index-ST V3.4**, strategy version `3.4.0`, plugin version `1.1.0`, with
PAPER-only configuration enforcement. No LIVE configuration or adapter is
addressed.

## Known limitations

- No production VPS deployment or migration is part of this change.
- The V3.4 runtime is not started by ShareMarket.
- Notifications are off by default.
- A live V3.4 market session still requires separate Linux/operator validation.
