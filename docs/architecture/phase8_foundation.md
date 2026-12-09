# Strategy Integration Foundation (Phase 8)

Infrastructure only. **No strategy was integrated/imported/executed; no broker, network, real market
data, or live trading.** Builds the capabilities Phase 7 identified as missing.

## Components
| Area | App / module |
|---|---|
| Market data + instruments + synthetic provider | `apps.marketdata` |
| Broker capability/stub extension | `apps.brokers` (additive) |
| Order intents + paper execution + idempotency | `apps.execution` |
| Central risk gate | `apps.risk` |
| Strategy instances + instance state | `apps.instances` |
| Persistent audit | `apps.audit` (+ `apps.core.audit` now persists) |
| Notifications (in-app) | `apps.notifications` |

## Market data
- Contracts (`contracts.py`): `Instrument`, `Candle` (auto-validating), `Quote`, `StreamEvent`,
  `MarketDataProvider` ABC, `MarketDataStream` ABC, `Timeframe`, `InstrumentType`, `OptionType`.
- Instrument: id, exchange, trading symbol, name, type, tick size, optional lot/expiry/strike/option
  type; type-specific validation (options require expiry/strike/type; equity/index forbid them).
- Candles: Decimal OHLCV, timezone-aware timestamp, high/low consistency validation.
  `normalize_candles()` validates, normalizes to IST, de-duplicates (keep first), sorts.
- Provider registry (`registry.py`) with a deterministic **synthetic** `FixtureMarketDataProvider`
  (5 instruments, deterministic candles for 1m/5m/15m/1h/day, deterministic quotes, thread-free
  test stream). Every payload is flagged `is_synthetic=true`, `source="fixture"`.
- No real market-data provider, no Zerodha, no external API.

## Broker capability extension (additive, safe)
New capability enum values (`instruments`, `historical_data`, `quote`, `order_margins`,
`order_history`, `trade_history`, `funds`) and corresponding `BrokerClient` stubs that raise
`BrokerUnsupportedOperationError`. The Phase 6 rule remains: **enabled capabilities may only be
`connect`/`validate_credentials`**, so nothing trading/market is enable-able. No adapter changes, no
network.

## Order intents
`OrderIntent` (UUID, user, optional instance, strategy_slug, instrument, side, Decimal quantity,
order type, price/trigger/reference price, intent type, execution mode, unique `(user,
idempotency_key)`, status, validation errors, risk result). Statuses: DRAFT, VALIDATED,
RISK_APPROVED, RISK_REJECTED, REJECTED, EXECUTED. Intents are platform-managed; no strategy source
creates them.

## Risk
`RiskConfiguration` (per-user or global defaults) + `RiskDecision` records. `evaluate_order_intent`
is the authoritative gate and **fails closed**:
- execution mode must be PAPER (LIVE → `EXECUTION_MODE_DISABLED`);
- risk must be enabled;
- positive quantity/price, max quantity, max order value, allowed instrument types,
  max open positions, per-minute order rate.
Approval codes: `APPROVED` or one of `EXECUTION_MODE_DISABLED`, `INVALID_QUANTITY`,
`INVALID_PRICE`, `ORDER_VALUE_EXCEEDED`, `QUANTITY_EXCEEDED`, `OPEN_POSITIONS_EXCEEDED`,
`RATE_LIMIT_EXCEEDED`, `INSTRUMENT_NOT_ALLOWED`, `RISK_DISABLED`.
**Gap:** `max_daily_loss` is stored but not yet enforced (no realized-P&L ledger in Phase 8).

## Paper execution
`ExecutionService` pipeline: idempotency → live-mode rejection → entitlement (`is_entitled`) →
intent validation → risk → atomic order materialization. Paper order statuses: CREATED, VALIDATED,
RISK_APPROVED, REJECTED, SUBMITTED, OPEN, PARTIALLY_FILLED, FILLED, CANCELLED, EXPIRED, FAILED, with
validated transitions and an event log.
Fill models (explicit): `immediate_full` (default), `partial` (requires 0<fill<qty), `no_fill`
(leaves OPEN). Price resolution: explicit fill price → intent price → reference price → synthetic
quote. **This is a simulation, not a model of real broker execution.** No live adapter exists.

## Idempotency
Durable DB mechanisms: unique `(user, idempotency_key)` on `OrderIntent`; one-to-one `PaperOrder` per
intent (unique). Order materialization is `transaction.atomic`; a concurrent duplicate loses the
unique race (`IntegrityError`) and the existing order is returned. Rejections (entitlement/risk/
validation) are persisted (not rolled back). No reliance on in-memory locks.

## Strategy instances & state
`StrategyInstance` (UUID, user, catalogue strategy, plugin id/version, name, config, execution mode
PAPER, status, health, timestamps). Lifecycle: CREATED → CONFIGURED → READY → RUNNING → STOPPING →
STOPPED, with DISABLED/ERROR recovery paths; transitions validated. Creation requires a **registered
plugin** for the strategy slug, an **active entitlement**, and a config valid against the plugin's
JSON schema. Start also re-checks entitlement. State: `StrategyInstanceState` unique
`(instance, namespace, key)` with optimistic `version` (compare-and-swap via `expected_version`);
fully instance-scoped.

## Notifications
`NotificationEvent` (user nullable = broadcast, event type, severity, title, body, metadata, read).
Channels: `LogNotificationChannel` (default) and `InMemoryNotificationChannel` (tests). No Telegram/
email/network. User API is ownership-scoped.

## Audit
`AuditRecord` (actor/user, event, resource, correlation id, outcome, reason, metadata, timestamp).
`record()` scrubs sensitive metadata keys (password/secret/token/api_key/credential/private_key).
`apps.core.audit.audit()` now best-effort persists as well as logs. Admin read-only API
(`admin.audit.view`); no update/delete endpoints. Retention/tamper-resistance are documented gaps.

## APIs (authenticated; ownership-scoped; paper only)
Market data: `GET /api/v1/marketdata/{health,instruments,instruments/<id>,candles,quote/<id>}`.
Instances: `GET/POST /strategy-instances/`, `GET/PATCH /{id}/`, `POST /{id}/{start,stop,disable,enable}/`,
`GET /{id}/health/`, `GET /{id}/state/`, `GET/PUT /{id}/state/<ns>/<key>/`.
Execution: `GET/POST /order-intents/`, `GET /order-intents/<id>/`, `POST /order-intents/<id>/execute/`,
`GET /paper-orders/`, `GET /paper-orders/<id>/`.
Risk: `GET/PATCH /risk/configuration/`, `GET /risk/decisions/`.
Audit: `GET /audit/` (admin). Notifications: `GET /notifications/`, `POST /notifications/<id>/read/`.
No endpoint enables live execution or exposes broker operations.

## Plugin integration boundary
The Phase 5 contract is unchanged. `StrategyContext` still exposes only clock/logger/entitlements;
`market_data/broker/risk/execution/notifications/state` remain `None` Protocol stubs. Phase 8 builds
the services behind those future interfaces but does **not** inject them or register real strategies.
Plugins still receive no credentials and no unrestricted broker/execution access.

## Cross-platform & security
Pure Python/Django; no OS-specific paths or shell. Object-level ownership, entitlement enforcement,
capability allowlist, live-mode rejection, Decimal quantities/prices, audit scrubbing, no secrets in
APIs/logs. SQLite remains the dev DB (PostgreSQL-compatible models).

## Explicitly out of scope
Real strategies, real market data, broker connectivity, order placement, live execution, workers,
scheduling, reconciliation, P&L ledger, daily-loss enforcement.
