# Phase 14B — ShareMarket Integration Architecture

**Status:** Architecture and specification only. No application source, migrations, services, broker
calls or live pathways were created or changed.

**Objective:** define a production-oriented, read-only integration so ShareMarket can eventually
become the unified dashboard for **ST Daily Touch LIVE** (existing standalone service, remains the
sole execution authority) and **Index Average PAPER**, without creating a second scanner or
execution engine.

---

## Verified repository facts (2026-11-29)

| Item | Verified state |
|---|---|
| Branch | `main`, **no commits yet** (unborn HEAD); all project files untracked |
| Backend apps | accounts, audit, brokers, catalog, core, execution, instances, jobs, marketdata, notifications, permissions, plugins, portfolio, risk, strategy_index, strategy_runtime, strategy_st, subscriptions |
| Live execution | Rejected at instance creation, execution service and execution router |
| Zerodha adapter | Skeleton; credential-format validation only; no network/SDK/orders |
| Broker capability gate | Only connect / validate credentials may be enabled |
| Background processing | `apps.jobs` interface only; default backend `null`; **Celery/Redis are not installed** |
| Database | SQLite (WAL). PostgreSQL is planned, not implemented |
| Existing paper models | `OrderIntent`, `PaperOrder`, `PaperOrderEvent`, `StrategyInstance`, `StrategyInstanceState`, `BrokerConnection`, `AuditRecord`, `NotificationEvent` |
| Frontend routes | `/`, `/strategies`, `/instances`, `/trades`, `/history`, `/paper-orders`, `/brokers`, `/subscriptions`, `/notifications`, admin routes |
| `docs/phase-14b/` | Did not exist before this phase |

> The prompt states Celery/Redis are "planned/integrated in parts". Verified reality: **not
> integrated** — only a backend-agnostic `TaskQueue` interface exists. All documents treat Celery
> and Redis as future components and never assume they are running.

---

## Design principles

1. **ST remains the sole LIVE execution authority.** ShareMarket observes; it does not trade.
2. **No shared Python process.** `order_manager.py`, `auth.py` and the scanner have import-time
   broker side effects and must never be imported by Django.
3. **Broker truth over local state.** Broker order/fill/position data is authoritative; local JSON
   is operational state. ShareMarket must label strategy-reported vs broker-confirmed data.
4. **Never invent data.** Missing/stale/partial information yields explicit statuses, never zeros.
5. **Append-only history.** Execution events and fills are never overwritten.
6. **Safe failure.** Uncertainty blocks automated action and raises a manual-review status.
7. **Read-only first.** The initial deployment has no command endpoints and no broker actions.

---

## Document index

| # | Document | Purpose |
|---|---|---|
| 1 | [01-architecture-overview.md](01-architecture-overview.md) | Goals, boundaries, component diagram |
| 2 | [02-component-responsibilities.md](02-component-responsibilities.md) | Ownership matrix and failure modes |
| 3 | [03-integration-adapter-design.md](03-integration-adapter-design.md) | Adapter options, recommendation, protocol |
| 4 | [04-data-flow-and-state-machine.md](04-data-flow-and-state-machine.md) | Snapshot → API → dashboard flow, state machines |
| 5 | [05-postgresql-data-model.md](05-postgresql-data-model.md) | Schema, constraints, retention, migration |
| 6 | [06-execution-ledger-design.md](06-execution-ledger-design.md) | Append-only ledger, idempotency, crash gap |
| 7 | [07-reconciliation-engine.md](07-reconciliation-engine.md) | Read-only reconciliation and statuses |
| 8 | [08-django-api-specification.md](08-django-api-specification.md) | Read-only API contracts |
| 9 | [09-security-and-rbac.md](09-security-and-rbac.md) | Tenant isolation, service auth, permissions |
| 10 | [10-dashboard-specification.md](10-dashboard-specification.md) | Wireframes, columns, API mapping |
| 11 | [11-failure-recovery-and-operational-safety.md](11-failure-recovery-and-operational-safety.md) | Scenario matrix |
| 12 | [12-linux-deployment-architecture.md](12-linux-deployment-architecture.md) | Server sizing, services, ports |
| 13 | [13-testing-and-validation-plan.md](13-testing-and-validation-plan.md) | Test matrices and required fixtures |
| 14 | [14-implementation-roadmap.md](14-implementation-roadmap.md) | 14B–14L gates |
| 15 | [15-open-risks-and-decisions.md](15-open-risks-and-decisions.md) | Risks, assumptions, decisions needed |

Also:
- [architecture.mmd](architecture.mmd) — Mermaid architecture diagram
- [implementation-checklist.md](implementation-checklist.md) — ordered future tasks

---

## Scope boundary (Phase 14B)

**In scope:** documentation only.

**Out of scope and not performed:** Python/React/Django changes, migrations, dependency installs,
systemd changes, server access, broker authentication, order operations, token access, runtime state
changes, branch operations.

## Explicit non-claims

- No live adapter exists.
- No broker reconciliation has been executed or validated.
- No parity between platform ST and the production ST has been established beyond Phase 9/10 paper
  comparisons.
- No PostgreSQL, Celery, Redis, or Linux deployment has been implemented or validated.
