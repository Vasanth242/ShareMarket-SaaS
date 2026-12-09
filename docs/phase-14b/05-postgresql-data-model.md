# 05 — PostgreSQL Data Model

## 1. Relationship to existing models

The platform already has `StrategyInstance`, `BrokerConnection`, `OrderIntent`, `PaperOrder`,
`AuditRecord`, `NotificationEvent`, `Strategy`, `Subscription`. This design **adds** live-integration
entities and references existing ones; it does not duplicate them.

Mapping:

| Existing | Reuse for live integration |
|---|---|
| `Strategy` | strategy identity (`slug`) |
| `StrategyInstance` | per-account strategy instance; add live authorization fields |
| `BrokerConnection` | broker account linkage (credentials stay encrypted) |
| `AuditRecord` | admin/security audit (extend, do not fork) |
| `NotificationEvent` | alerts |
| `OrderIntent`/`PaperOrder` | paper only; live uses new order/trade tables |

## 2. New models

All tables: UUID primary keys, `created_at`/`updated_at` UTC (`USE_TZ=True`), financial values
`numeric(20,4)` (Django `DecimalField`), no floats. Trading date stored separately (`date`) for the
IST session.

### TradingAccount
Purpose: logical trading account (multi-account future). Fields: `id`, `user` FK, `broker_connection`
FK (nullable), `label`, `broker`, `account_ref_masked` (never full ID), `is_active`, timestamps.
Unique: `(user, label)`. Index: `user`.

### StrategyExecutionMode
Purpose: auditable mode history per instance. Fields: `id`, `instance` FK, `mode`
(`PAPER`/`LIVE`), `authorized_by` FK nullable, `authorized_at`, `reason`, `is_current`, timestamps.
Unique partial index: one `is_current` per instance. Append history (never update old rows except to
clear `is_current`).

### LiveAuthorization
Purpose: explicit live enablement. Fields: `id`, `instance` FK, `granted_by` FK, `scope`, `expires_at`,
`revoked_at`, `reason`, timestamps. Unique: `(instance, revoked_at is null)` partial.

### IntegrationEndpoint
Purpose: adapter registration. Fields: `id`, `name`, `kind` (`snapshot_pull`/`push`), `host_label`,
`secret_fingerprint` (HMAC of key, not the key), `schema_version`, `is_enabled`, `last_seen_at`.

### IntegrationHeartbeat
Purpose: liveness. Fields: `id`, `endpoint` FK, `sequence`, `captured_at_utc`, `received_at_utc`,
`age_ms`, `health` (`OK`/`DELAYED`/`STALE`/`DOWN`), `payload_sha256`. Unique: `(endpoint, sequence)`.

### IntegrationSnapshot
Purpose: immutable ingested snapshot. Fields: `id`, `endpoint` FK, `sequence`, `snapshot_id`,
`captured_at_utc`, `received_at_utc`, `schema_version`, `trading_date`, `payload_sha256`,
`raw_payload` (JSONB, redacted), `accepted` bool, `rejection_reason`. Unique:
`(endpoint, snapshot_id)`; unique `(endpoint, sequence)`.

### LivePosition
Purpose: current projection (mutable, derived). Fields: `id`, `account` FK, `instance` FK,
`symbol`, `side`, `original_qty`, `filled_entry_qty`, `remaining_qty`, `avg_entry_price`,
`strategy_sl`, `broker_verified_sl`, `target1`, `target2`, `t1_status`, `t2_status`,
`protection_state`, `position_status`, `last_snapshot` FK, `opened_at`, `closed_at`, `updated_at`.
Unique: `(account, instance, symbol, opened_at_date)`. Index: `(instance, position_status)`.

### LivePositionSnapshot
Purpose: historical position observations. Fields: `id`, `position` FK, `snapshot` FK, quantities,
prices (`numeric(20,4)`, nullable), states, `observed_at_utc`. Unique: `(position, snapshot)`.

### LiveOrder
Purpose: live order record. Fields: `id`, `account` FK, `instance` FK, `position` FK nullable,
`broker_order_id` (indexed, nullable), `intent_type`, `order_type`, `side`, `quantity`,
`filled_quantity` (nullable — never defaulted to requested), `price`, `trigger_price`, `status`,
`uncertain` bool, `source` (`st_reported`/`broker`), `broker_payload_sha256`, timestamps.
Unique: `(account, broker_order_id)` where not null.

### LiveOrderEvent
Purpose: append-only order status history. Fields: `id`, `order` FK, `status`, `quantity`, `price`,
`event_at_utc`, `source`, `event_key` (unique), `payload` JSONB. Unique: `event_key`.

### TradeFill
Purpose: broker fills. Fields: `id`, `order` FK, `broker_fill_id`, `quantity`, `price`, `fees`,
`filled_at_utc`, `source`. Unique: `(order, broker_fill_id)`; index `(order, filled_at_utc)`.

### StopLossProtection
Purpose: protection evidence. Fields: `id`, `position` FK, `broker_sl_order_id`, `strategy_sl`,
`broker_trigger`, `broker_limit`, `quantity`, `verification_state`
(`VERIFIED`/`FAILED`/`UNKNOWN`/`CANCEL_UNCERTAIN`), `verified_at_utc`, `evidence` JSONB.
Index: `(position, verified_at_utc desc)`.

### TargetExecution
Purpose: T1/T2 evidence. Fields: `id`, `position` FK, `target` (`T1`/`T2`), `requested_qty`,
`confirmed_fill_qty`, `price`, `order` FK, `completed_at_utc`. Unique: `(position, target)`.

### ExecutionLedger
Append-only; see `06-execution-ledger-design.md`.

### ReconciliationRun / ReconciliationIssue
See `07-reconciliation-engine.md`.

### RiskEvent
Fields: `id`, `account`, `instance`, `position` nullable, `code`, `severity`, `detail` JSONB,
`detected_at_utc`, `resolved_at_utc` nullable, `source`.

### ServiceHealth
Fields: `id`, `service` (`st`, `adapter`, `django`, `worker`, `redis`, `postgres`, `broker`),
`state`, `detail`, `checked_at_utc`. Index `(service, checked_at_utc desc)`.

## 3. Constraints and indexes (summary)

- Immutable tables (`ExecutionLedger`, `LiveOrderEvent`, `TradeFill`, `IntegrationSnapshot`) reject
  UPDATE/DELETE in application services; DB roles have no UPDATE grant in production.
- `numeric(20,4)` for money; `CheckConstraint` for non-negative quantities where applicable.
- Unique idempotency keys on every event table.
- Partial unique indexes for “one current row” semantics (`StrategyExecutionMode`,
  `LiveAuthorization`).
- Timestamps `timestamptz`; `trading_date` date (IST session).

## 4. Retention

| Table | Retention |
|---|---|
| `IntegrationSnapshot` | 30 days raw, then aggregates only |
| `IntegrationHeartbeat` | 30 days |
| `LivePositionSnapshot` | 1 year |
| `LiveOrder`, `TradeFill`, `ExecutionLedger`, `TargetExecution`, `StopLossProtection` | 7 years (financial audit) |
| `ReconciliationRun` | 1 year; issues 7 years if tied to executed orders |
| `ServiceHealth` | 90 days |
| `AuditRecord` | 7 years |

## 5. SQLite → PostgreSQL migration

1. Freeze writes in a maintenance window; stop Celery/ingest.
2. `sqlite3 db.sqlite3 ".backup /backup/pre-pg.sqlite3"` (backup API, WAL-safe).
3. Create PostgreSQL DB/user; set `DATABASE_URL`.
4. Run `migrate` against PostgreSQL (schema first).
5. Export/import in dependency order using `dumpdata`/`loaddata` per app, or a scripted ETL:
   users → permissions → catalog → subscriptions → instances/state → execution/orders →
   portfolio/audit.
6. Verify row counts and checksums per table; verify UUIDs preserved.
7. Run reconciliation and smoke tests; keep SQLite backup for rollback.
8. Switch read traffic, then writes; keep old DB read-only for 7 days.

Rollback: stop app, restore SQLite backup, revert `DATABASE_URL`, replay nothing (no writes after
cutover). Never run both DBs in production simultaneously.
