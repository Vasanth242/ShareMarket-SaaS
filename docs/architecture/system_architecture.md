# System Architecture

## Purpose
Defines the high-level structure of the multi-strategy trading SaaS platform: a **modular monolith**
(Django) that owns platform concerns, plus **independently managed strategy worker processes** that
execute strategy plugins through the platform's broker, risk, execution and notification interfaces.

## Architectural style
- **Modular monolith** initially. No microservices.
- Clear in-process boundaries between apps; strategy logic lives behind a **plugin contract** and is
  never imported directly by platform core.
- Strategy execution runs in **separate OS processes** supervised by `strategy_runtime`
  (see `cross_platform_architecture.md` and ADR-0002), not inside the web/API process.
- All broker access goes through the **Broker Adapter** layer; strategies never touch a broker SDK.

## Bounded contexts (Django apps)
| Context | App | Responsibility |
|---|---|---|
| Identity | `accounts` | Users, profiles, sessions, password/MFA extension |
| Authorization | `permissions` | Roles, permissions, role/permission mapping, object-level policy |
| Billing | `subscriptions` | Plans, subscriptions, entitlements, status transitions |
| Registry | `strategies` | Strategy catalogue, versions, plugin registry, user profiles/configs |
| Runtime | `strategy_runtime` | Worker supervisor, worker registry, heartbeat, lifecycle |
| Broker | `brokers` | Broker catalogue, connections, encrypted credentials, adapters |
| Market data | `market_data` | Provider abstraction, normalization, caching, timestamps |
| Execution | `execution` | Orchestration, state machine, idempotency, reconciliation |
| Risk | `risk` | Central pre-trade risk gate, limits, daily-loss, order-frequency |
| Trading records | `trades` / `orders` / `positions` | Trade/order/position tracking + event history |
| Notifications | `notifications` | In-app + email/Telegram extension points |
| Audit | `audit` | Security/administrative audit trail |
| Monitoring | `monitoring` | Health, worker/strategy/broker/db status |

## Cross-cutting infrastructure
- **DB:** SQLite (WAL) now, Postgres-ready (see `database_design.md`).
- **Async jobs:** Celery + Redis for ancillary tasks (notifications, reconciliation sweeps),
  Windows-safe pool. Critical strategy scheduling is handled by the worker supervisor, not a queue.
- **Auth:** DRF + SimpleJWT (see `authentication_authorization.md`).
- **Secrets:** env + encrypted-at-rest broker credentials (see `security_architecture.md`).

## Diagram A — System architecture

```mermaid
flowchart TB
    U([User]):::actor
    A([Administrator]):::actor

    subgraph FE["Frontend — React + TS (SPA)"]
      FEUI["Dashboard / Strategies / Trades / Orders /\nBrokers / Subscriptions / Admin"]
    end

    subgraph BE["Backend — Django modular monolith"]
      API["REST API (DRF)"]
      AUTHN["Authentication (JWT)"]
      AUTHZ["RBAC + Object-level Authorization"]
      SUB["Subscription & Entitlement Service"]
      REG["Strategy Registry / Plugin Manager"]
      RISK["Risk Gate"]
      EXEC["Execution Orchestrator"]
      TRADE["Trade / Order / Position Services"]
      NOTIF["Notification Service"]
      AUDIT["Audit Service"]
      MON["Monitoring / Health"]
    end

    subgraph WORKERS["Strategy Workers (separate OS processes)"]
      SUP["Worker Supervisor (strategy_runtime)"]
      W1["Worker: Daily Strategy"]
      W2["Worker: Index Strategy"]
    end

    subgraph INTEGRATIONS["Integration layer"]
      BRK["Broker Adapters\n(Zerodha | Simulated)"]
      MD["Market Data Abstraction"]
    end

    DB[("SQLite now\nPostgreSQL target")]
    REDIS[("Redis (Celery broker)")]
    EXT[["External Broker / Market Data APIs"]]

    U --> FEUI
    A --> FEUI
    FEUI -->|HTTPS/JSON| API
    API --> AUTHN --> AUTHZ
    API --> SUB
    API --> REG
    API --> MON
    API --> TRADE
    REG --> SUP
    SUP --> W1
    SUP --> W2
    W1 --> RISK
    W2 --> RISK
    W1 --> EXEC
    W2 --> EXEC
    RISK --> EXEC
    EXEC --> BRK
    W1 --> MD
    W2 --> MD
    BRK --> EXT
    MD --> EXT
    EXEC --> TRADE
    TRADE --> DB
    SUB --> DB
    AUTHZ --> DB
    AUDIT --> DB
    MON --> DB
    NOTIF --> REDIS
    NOTIF --> EXT
    W1 -.heartbeat.-> DB
    W2 -.heartbeat.-> DB
    SUP -.registry.-> DB

    classDef actor fill:#0e2a33,stroke:#2dd4bf,color:#e6f4f1;
```

## Deployment topology
- **Single host** (Windows or Linux) for the initial product: reverse proxy (HTTPS) → Django (ASGI/WSGI)
  → SQLite; Celery worker(s) + Redis; one or more strategy worker processes; optional frontend static
  build served by the proxy.
- **Docker Compose** variant documented (Redis, backend, celery, worker-supervisor, frontend;
  note Docker not yet installed in the current dev environment — see compatibility analysis).

## Non-goals (initial)
Microservices, multi-region, real-time tick streaming UI (polling/refresh is acceptable first),
payment gateway implementation, backtesting engine.

## Key invariants
- Strategies **never** bypass risk, authorization, entitlement or execution layers.
- Paper trading default; live trading disabled unless explicitly authorized (ADR-0008, ADR-0013 planned).
- All financial values stored as `Decimal`.
- Every user-owned object access is authorization-checked server-side.
