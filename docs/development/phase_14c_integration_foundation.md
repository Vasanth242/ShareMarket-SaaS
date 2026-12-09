# Phase 14C — Integration Foundation (Implemented)

Scope: database foundation and append-only ledger for the read-only ST integration, plus
notification-delivery dedupe records. No adapter, no APIs, no broker calls, no ST changes.

## What was added

### `apps/integration` (new app)

| Model | Purpose |
|---|---|
| `IntegrationEndpoint` | Registered external publisher (pull/push), schema version, last seen |
| `IntegrationHeartbeat` | Per-sequence liveness; unique `(endpoint, sequence)` |
| `IntegrationSnapshot` | Immutable snapshot; unique `(endpoint, snapshot_id)` and `(endpoint, sequence)` |
| `ExternalPosition` | ST-reported position projection; LIVE `mode`; strategy vs broker SL separate |
| `ExternalOrder` | External order; `filled_quantity` nullable (never defaulted to requested) |
| `ExecutionEvent` | Append-only ledger; unique `event_key` |
| `ReconciliationRun` / `ReconciliationIssue` | Read-only reconciliation records and statuses |
| `RiskEvent` | Protection/risk signals |
| `ServiceHealth` | Per-service health snapshots |

### `apps/notifications`
- `NotificationDelivery` — per-channel dedupe record (`dedupe_key` unique), attempt count, status,
  provider message id, scrubbed error.
- `notifications/delivery.py` — `record_delivery`, `already_sent`, `delivery_key`.

## Ingest service (`apps/integration/services.py`)

`ingest_snapshot(endpoint, payload)` validates and persists idempotently:

- Schema version pin (`1.0`), required `snapshot_id`/`sequence`/`captured_at_utc`.
- Size cap 1 MB; canonical SHA-256 of the payload.
- Duplicate `(snapshot_id)` + same hash → `duplicate` no-op; different hash → rejected.
- Sequence reuse with different payload → rejected (tamper/replay).
- Out-of-order sequence → rejected.
- Future timestamp (> 5 min skew) → rejected.
- Decimal parsing only; negative values rejected; unknown fields preserved as `None`.
- Heartbeat created with `OK`/`STALE` derived from capture age.
- Positions upserted; missing `remaining_qty` stays `NULL`.

`record_event(...)` appends ledger rows; supports an explicit `idempotency_key` (e.g. snapshot
sequence) so re-reported events with drifted timestamps still dedupe. Duplicate insert returns the
existing row. No update/delete service exists.

`freshness(snapshot)` → `LIVE` / `DELAYED` / `STALE` / `UNKNOWN` (30 s thresholds).

## Design guarantees encoded

1. Requested quantity is never substituted for a confirmed fill (`filled_quantity` nullable).
2. Strategy SL and broker-verified SL are separate nullable columns.
3. LIVE/PAPER separated by `mode`; no mixed P&L aggregation is possible from these tables alone.
4. Historical snapshots and events are append-only by service design.
5. Nothing in this app can submit, modify, cancel, or recover an order; there is no broker client.
6. Money is `DecimalField(max_digits=20, decimal_places=4)` throughout.

## Commands / actual results (Windows, SQLite)

```text
backend> python manage.py makemigrations integration notifications
          → integration.0001_initial, notifications.0002_notificationdelivery
backend> python manage.py migrate --settings=config.settings.development
          → integration.0001_initial OK; notifications.0002_notificationdelivery OK
backend> python manage.py test apps.integration --settings=config.settings.testing
          → Ran 16 tests OK
backend> python manage.py test apps.notifications apps.integration --settings=config.settings.testing
          → Ran 23 tests OK
backend> python manage.py test --settings=config.settings.testing
          → Ran 474 tests in 9.595s OK
backend> python manage.py check --settings=config.settings.development
          → no issues
backend> python manage.py makemigrations --check --dry-run
          → No changes detected
```

## Single-writer / concurrency notes

SQLite with WAL is used for development. Ingest is a single-writer operation inside a transaction;
there is no parallel ingest design and no claim of concurrent-write safety. The 14B documents'
PostgreSQL plan remains unexecuted.

## Not done in 14C

Adapter process, read APIs, reconciliation execution, Telegram channel, dashboard, deployment,
Git commit/init. No broker access, no ST changes, no live activation.
