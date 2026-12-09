# Database Design

## Principles
- Django ORM + migrations only (no ad-hoc raw SQL).
- **UUID primary keys** (portable, non-guessable).
- **`Decimal` for all money/quantity/price** (never float). `max_digits`/`decimal_places` explicit.
- Foreign keys + explicit `on_delete` (mostly `PROTECT`/`RESTRICT`; `CASCADE` only for pure
  child/event rows with documented reason).
- Unique constraints for idempotency and one-to-one relations.
- JSON config stored as JSON text, validated by Pydantic at the boundary (Postgres-ready `jsonb`).
- `created_at`/`updated_at` on all mutable entities.
- Indexes on user scoping + common filters (status, timestamps, foreign keys).

## SQLite → PostgreSQL
- SQLite in **WAL** mode; single-writer semantics documented. Strategy workers minimize writes
  (heartbeat interval tuned; batched event writes).
- **Migration triggers** to Postgres: sustained concurrent-write contention, multi-host deployment,
  or live-trading throughput needs.
- Schema uses only portable Django field types + `Decimal` + UUID; no SQLite-specific SQL. Migration
  = dumpdata/subset export + `migrate` against Postgres + verification (documented in
  `deployment/backup_recovery.md`).

## Entity map (ERD)

```mermaid
erDiagram
    USER ||--|| USER_PROFILE : has
    USER ||--o{ USER_ROLE : assigned
    ROLE ||--o{ USER_ROLE : maps
    ROLE ||--o{ ROLE_PERMISSION : grants
    PERMISSION ||--o{ ROLE_PERMISSION : maps

    USER ||--o{ SUBSCRIPTION : holds
    SUBSCRIPTION_PLAN ||--o{ SUBSCRIPTION : defines
    SUBSCRIPTION ||--o{ STRATEGY_ENTITLEMENT : yields
    STRATEGY ||--o{ STRATEGY_ENTITLEMENT : grants

    STRATEGY ||--o{ STRATEGY_VERSION : has
    STRATEGY ||--o{ USER_STRATEGY_PROFILE : configured_by
    USER ||--o{ USER_STRATEGY_PROFILE : owns
    USER_STRATEGY_PROFILE ||--o{ STRATEGY_CONFIGURATION : versions
    USER_STRATEGY_PROFILE ||--o{ STRATEGY_INSTANCE : instantiates
    STRATEGY_INSTANCE ||--o| STRATEGY_WORKER : runs
    STRATEGY_INSTANCE ||--o{ STRATEGY_EXECUTION : produces

    USER ||--o{ BROKER_CONNECTION : connects
    BROKER ||--o{ BROKER_CONNECTION : type

    STRATEGY_INSTANCE ||--o{ EXECUTION_INTENT : emits
    EXECUTION_INTENT ||--o{ ORDER : creates
    ORDER ||--o{ ORDER_EVENT : logs
    ORDER ||--o{ TRADE : realizes
    TRADE ||--o{ TRADE_EVENT : logs
    TRADE }o--|| POSITION : references
    BROKER_CONNECTION ||--o{ ORDER : routes

    USER ||--o{ NOTIFICATION : receives
    USER ||--o{ AUDIT_LOG : actor
    USER ||--o{ RISK_CONFIGURATION : sets
```

## Core tables (summary)
| Table | Key fields / notes |
|---|---|
| `User` | email login, status, timestamps |
| `UserProfile` | display name, prefs, MFA extension field |
| `Role`, `Permission`, `UserRole`, `RolePermission` | RBAC |
| `Broker` | slug, name, capabilities |
| `BrokerConnection` | user, broker, status, `credentials_enc` (encrypted), masked hint, token expiry |
| `SubscriptionPlan` | name, price `Decimal`, duration, strategies M2M |
| `Subscription` | user, plan, status, start, expiry, renewal |
| `StrategyEntitlement` | user, strategy, source (plan/admin), active, expiry |
| `Strategy` | plugin_id (unique), name, status, availability |
| `StrategyVersion` | strategy, version, schema snapshot, checksum |
| `UserStrategyProfile` | user, strategy, name, active, unique(user, strategy, name) |
| `StrategyConfiguration` | profile, config JSON, version, validated flag, `is_live` (default false) |
| `StrategyInstance` | profile, mode, state, unique(profile) active constraint |
| `StrategyWorker` | instance, pid, host, status, heartbeat_at, lease_id (unique active) |
| `StrategyExecution` | instance, type, status, timestamps |
| `ExecutionIntent` | instance, instrument, side, qty `Decimal`, price `Decimal`, idempotency_key (unique) |
| `Order` | intent, broker_connection, broker_order_id, status, side, qty `Decimal`, price `Decimal`, mode, idempotency_key (unique) |
| `OrderEvent` | order, type, payload, ts |
| `Trade` | order(s), instrument, entry/exit `Decimal`, qty `Decimal`, sl/target/trailing `Decimal`, pnl `Decimal`, status, mode |
| `TradeEvent` | trade, type, payload, ts |
| `Position` | user, strategy, instrument, qty `Decimal`, avg_price `Decimal`, mode |
| `Notification` | user, severity, title, body, read_at |
| `AuditLog` | actor, action, target_type/id, ip, meta, ts (append-only) |
| `SystemEvent` | service, severity, message, ts |
| `RiskConfiguration` | user (nullable=global), limits (Decimal), enabled |

## Money/quantity policy
All `price`, `quantity`, `value`, `pnl`, `limit` fields are `DecimalField(max_digits=18,
decimal_places=4)` (values) with per-field precision chosen explicitly. Conversions from broker
floats happen at the adapter boundary using `Decimal(str(x))`.
