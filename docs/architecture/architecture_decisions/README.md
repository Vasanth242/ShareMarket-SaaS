# Architecture Decision Records

| ADR | Title | Status |
|---|---|---|
| [ADR-0001](ADR-0001-modular-monolith.md) | Modular monolith + separate strategy workers | Accepted |
| [ADR-0002](ADR-0002-worker-supervisor.md) | DB-coordinated worker supervisor; Celery only for ancillary jobs | Accepted |
| [ADR-0003](ADR-0003-database.md) | SQLite (WAL) now, PostgreSQL-ready schema | Accepted |
| [ADR-0004](ADR-0004-authentication.md) | JWT access-in-memory + refresh cookie | Accepted |
| [ADR-0005](ADR-0005-rbac.md) | Explicit RBAC + object-level authorization | Accepted |
| [ADR-0006](ADR-0006-plugin-contract.md) | Abstract StrategyPlugin contract + registry | Accepted |
| [ADR-0007](ADR-0007-broker-abstraction.md) | BrokerClient abstraction + encrypted credentials | Accepted |
| [ADR-0008](ADR-0008-execution-safety.md) | Idempotent execution engine, paper-first, gated live | Accepted |
| [ADR-0009](ADR-0009-frontend-stack.md) | React + TS + Vite + Tailwind + Query/Zustand | Accepted |
| [ADR-0010](ADR-0010-secrets.md) | Env secrets + separate encryption key, display masking | Accepted |
| [ADR-0011](ADR-0011-ci-security.md) | CI matrix Win/Linux + dependency/static scanning | Accepted |
| [ADR-0012](ADR-0012-ui-direction.md) | Product-register dark trading UI, no AI-reflex styling | Accepted |
| [ADR-0013](ADR-0013-python-django-runtime.md) | Python/Django runtime selection (Django 5.2 LTS) | Accepted |
| [ADR-0014](ADR-0014-background-processing.md) | Background processing deferred; interface-first | Accepted |
| [ADR-0015](ADR-0015-jwt-auth.md) | JWT access-in-memory + refresh-in-cookie, CSRF-protected | Accepted |
| [ADR-0016](ADR-0016-user-model.md) | Built-in User + UserProfile (custom user deferred) | Accepted |
| [ADR-0017](ADR-0017-subscriptions-entitlements.md) | Subscriptions with derived entitlements; date-computed validity | Accepted |
| [ADR-0018](ADR-0018-plugin-system.md) | Strategy plugin contract, registry, JSON-Schema config | Accepted |
| [ADR-0019](ADR-0019-broker-abstraction.md) | Broker abstraction + encrypted credentials | Accepted |
| [ADR-0020](ADR-0020-strategy-integration-foundation.md) | Strategy integration foundation (interfaces + paper execution) | Accepted |
| [ADR-0021](ADR-0021-order-intents-idempotency.md) | Order intents, durable idempotency, atomic paper materialization | Accepted |
| [ADR-0022](ADR-0022-st-daily-touch-integration.md) | ST Daily Touch integration as a paper-only plugin | Accepted |
| [ADR-0023](ADR-0023-daily-pnl-gap.md) | Daily P&L / daily-loss enforcement deferred (superseded) | Superseded |
| [ADR-0024](ADR-0024-tick-driven-integration.md) | Tick-driven integration + deterministic replay | Accepted |
| [ADR-0025](ADR-0025-risk-reducing-exit-exemption.md) | Risk-reducing exit exemption (central) | Accepted |
| [ADR-0026](ADR-0026-paper-portfolio-ledger.md) | Derived paper portfolio ledger + user-level exposure | Accepted |
| [ADR-0027](ADR-0027-daily-loss-baseline.md) | Persisted paper daily-loss baseline + entry guardrail | Accepted |
| [ADR-0028](ADR-0028-plugin-runtime-execution.md) | Plugin runtime ownership + execution-mode router | Accepted |
