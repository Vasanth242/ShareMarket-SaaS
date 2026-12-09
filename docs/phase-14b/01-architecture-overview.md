# 01 — Architecture Overview

## 1. Goal

Make ShareMarket the unified observation and control surface for a portfolio of strategies where
**ST Daily Touch LIVE** runs in the existing standalone service and **Index Average** runs paper
inside ShareMarket — without building a second trading engine.

## 2. Why an integration boundary (not a merge)

Three verified constraints force a process boundary:

1. **Import-time side effects.** Production `order_manager.py` constructs `OrderManager` at module
   import and may call `kite.instruments("NSE")`. Importing it into Django would authenticate and
   fetch broker data during web startup.
2. **Single execution authority.** Two scanners on the same account can produce duplicate entries;
   the existing daily lock and duplicate guard live in ST's own SQLite/JSON files.
3. **Operational independence.** ST must keep running and be deployable separately; a failed Django
   deploy must not stop trading, and a failed ST deploy must not corrupt the dashboard.

## 3. Component roles

| Component | Role | Owns | Must never |
|---|---|---|---|
| React SPA | Read-only dashboard + existing paper UI | Presentation, polling | Decide trading, hold secrets |
| Nginx | TLS termination, static build, proxy | Certificates, routing | Bypass auth |
| Django REST API | Read-only integration + existing platform APIs | Validation, persistence, RBAC | Create broker orders |
| Auth/RBAC | Identity, roles, permissions | Users, roles, tokens | Store broker tokens |
| Entitlements | Strategy access | Subscriptions | Authorize execution |
| Strategy registry/plugins | Metadata, config schemas, runtimes | Plugin contract | Own ST live logic |
| Integration ingest | Accept + validate snapshots | Normalization, idempotent ingest | Trust unverified input |
| Execution ledger | Append-only event history | Immutable events | Overwrite history |
| Reconciliation engine | Compare ST vs ledger vs broker | Issue records | Repair automatically |
| Adapter (separate process) | Collect ST state read-only | Snapshot files | Read tokens, call broker, run ST |
| Existing ST service | Sole LIVE execution | Live orders/positions | Be commanded by ShareMarket |
| Celery/Redis (future) | Scheduled ingest, reconciliation | Job scheduling | Be required for correctness |
| PostgreSQL (future) | Durable store | All platform records | Be assumed present today |

## 4. Data ownership

| Data | Owner | ShareMarket access |
|---|---|---|
| Broker orders/fills/positions | Zerodha | Read-only, via ST snapshot or broker read API (future) |
| ST live positions (`tool_positions_today.json`) | ST | Read-only copy via adapter |
| Daily entry lock (`daily_entry_lock.sqlite3`) | ST | Not read directly by ShareMarket; summarized by adapter |
| Duplicate guard (`broker_duplicate_today.json`) | ST | Read-only copy via adapter |
| Access token (`tokens/access_token.json`) | ST | **Never read** |
| `ip_state.json` | ST | Read-only copy (non-secret fields) |
| Paper orders/positions | ShareMarket | Full |
| Ledger/audit | ShareMarket | Append-only |

## 5. Trust boundaries

1. **Internet → Nginx:** TLS, HSTS, rate limits.
2. **Nginx → Django:** loopback only.
3. **Django → PostgreSQL/Redis:** private network/loopback.
4. **Adapter → Django:** authenticated, integrity-checked, one-way.
5. **Adapter → ST files:** read-only filesystem permission on a narrow path.
6. **ST → broker:** unchanged, exclusive, outside ShareMarket.

## 6. What is verified vs proposed

**Verified (repository/14A):** plugin contract and registry, paper execution + idempotency,
portfolio ledger, RBAC/entitlements, audit/notifications, ST runtime file names, ST import-time
side effect, LIVE rejection in platform code, absence of Celery/Redis.

**Proposed (not implemented):** adapter protocol, snapshot schema, PostgreSQL models, ledger,
reconciliation engine, read APIs, dashboard, deployment units, Celery jobs.

**Unresolved:** whether the adapter runs on the ST host or a separate host; whether a broker read-only
API is permitted before cutover; final retention windows; PostgreSQL timing.

## 7. Explicitly out of scope for the initial integration

- Any command path into ST (start/stop/scan/order/SL/recovery).
- Any ShareMarket-initiated broker order.
- Replacing ST's scanner, session controller, or state files.
- Index Average LIVE.
