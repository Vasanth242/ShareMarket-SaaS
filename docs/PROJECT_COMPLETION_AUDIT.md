# ShareMarket — Project Completion Audit (Phase 0)

Date: 2026-12-19
Scope: read-only audit of the existing repository, followed by targeted
completion work. No VPS, broker, Telegram or original strategy source was
changed.

Latest limited-usage state: `docs/implementation/limited_usage_checkpoint_1.md`
through `3`, Git/handover in `limited_usage_git_handover.md`, and
`docs/NEXT_AGENT_HANDOVER.md`.

## 1. Executive summary

ShareMarket already contains a substantial, tested paper-trading platform:
authentication, RBAC, subscriptions, plugin contracts, paper execution, risk
gates, portfolio/P&L, audit, notifications outbox, ST read-only monitoring, and
an original Index-avg PAPER adapter. The largest genuine gaps are real broker
connectivity, live execution, background scheduling, a few broken deployment
templates, missing admin/risk UI surfaces, and the unresolved VPS deployment
state recorded in `docs/implementation/phase16_existing_vps_integration_audit.md`.

The platform is **not production-ready**. It is a strong local release
candidate with clearly blocked LIVE and host-dependent features.

## 2. Git and working-tree state

- Branch: `main`
- HEAD: `9aea1ea Add isolated Index-avg PAPER monitoring`
- Working tree contains extensive pre-existing implementation and documentation
  changes, plus nested `Index-avg/` and `STdailytouchzerodha/` repositories.
- No commit or push was performed during this audit.

## 3. Completed functionality

| Area | Evidence | Status |
|---|---|---|
| JWT auth / refresh / profile | `backend/apps/accounts`, frontend auth | Implemented |
| RBAC and role assignment | `backend/apps/permissions`, `seed_rbac` | Implemented |
| Strategy catalogue / plugins | `backend/apps/plugins`, `catalog` | Implemented; in-memory registry |
| Subscriptions / entitlements | `backend/apps/subscriptions` | Implemented; admin-provisioned |
| Paper execution/order ledger | `backend/apps/execution`, `portfolio` | Implemented |
| Risk gate / daily loss | `backend/apps/risk` | Implemented |
| Audit trail | `backend/apps/audit` | Implemented |
| Notification outbox + Telegram classifier | `backend/apps/notifications` | Implemented; disabled by default |
| ST read-only monitoring/telemetry | `backend/apps/integration`, `st_telemetry` | Implemented |
| ST market-session supervision | `STdailytouchzerodha/market_scheduler` | Implemented externally |
| Index-avg original PAPER adapter | `Index-avg/original_plugin` | Implemented and locally E2E-tested |
| Index Paper schema/API/runtime | `backend/apps/index_paper` | Implemented; host deployment blocked |
| Dashboard and charts | `frontend/src/features/dashboard`, `components/charts` | Implemented; SVG charts |
| ST / Index monitors | `frontend/src/features/live` | Implemented |
| Brokers | `backend/apps/brokers` | Simulated only; Zerodha adapter skeleton |
| Deployment templates/docs | `ops/`, `docs/implementation` | Present, partially inconsistent |

Local validation previously reported:

```text
660 backend tests OK
26 Index Paper tests OK
23 notification tests OK
11 original_plugin tests OK
19 legacy paper_service tests OK (1 Windows skip)
7 control-agent tests OK
2 reconciliation tests OK
frontend typecheck/build OK
Django system check/migration check OK
```

## 4. Incomplete or missing functionality

1. **Real Zerodha broker connection/order execution is not implemented.**
   `backend/apps/brokers/adapters/zerodha.py` is a skeleton; LIVE execution is
   deliberately routed to an unavailable adapter.
2. **Real market-data feed is not implemented in the SaaS backend.**
   `backend/apps/marketdata` uses deterministic fixtures; the external
   `Index-avg/paper_service/feed_main.py` exists but is not Linux-validated and
   depends on market-data credentials.
3. **No background execution tier.** `apps.jobs` has `NullTaskQueue` by default
   and no registered tasks; periodic work relies on external systemd timers.
4. **Integration snapshot ingest is partial.** Snapshot positions/orders/events,
   reconciliation runs/issues and critical risk events are now materialized;
   ST-specific execution-to-control-plane bridging and full mismatch policy are
   still incomplete.
5. **Command dispatch is intentionally disabled.** `integration/commands.py`
   raises `CommandExecutionDisabled`; there is no socket client to the control
   agent.
6. **Index-avg PAPER is not deployed on the VPS.** The read-only VPS audit found
   no source directory, no units, no tables and no migrations applied.
7. **Frontend missing pages:** dedicated Risk configuration, live orders,
   admin users/roles/settings/monitoring, health page, instance config editing.
   Risk, user-management and role-management pages have now been implemented;
   live orders, platform settings, monitoring and instance config editing remain
   missing.
8. **Frontend lacks automated tests/lint/error boundary.**
9. **Notifications:** ST event-to-outbox mapping now exists behind
   `ST_NOTIFICATIONS_ENABLED`, but no scheduler/timer is installed and the
   mapping is not live-validated.
10. **No payment/billing flow; subscriptions are admin-provisioned only.**
11. **Paper portfolio is long-only and uses synthetic marks/facade accounting.**
12. **Original ST source has additive telemetry hooks**, so strict byte-for-byte
    source preservation is not true for ST; Index-avg is preserved via loader.

## 5. Defects found and fixed in this completion pass

### D1 — CI failure from nested Index-avg test import

`backend/apps/index_paper/tests/test_original_telemetry.py` imported
`original_plugin` from a sibling nested checkout. Clean CI checkout does not
contain it, causing `ModuleNotFoundError`. The test is now skipped when the
external source is unavailable; local runs still execute it.

### D2 — Control-agent systemd units used script execution with relative imports

`ops/systemd/sharemarket-control-*.service` ran `python3 .../control_agent/main.py`;
`main.py` uses relative imports. Units now run `python3 -m control_agent.main`
from `/opt/sharemarket/ops` with `PYTHONPATH`.

### D3 — PAPER units pointed at inaccessible `/home/trader`

The templates used `User=indexpaper` with source under `/home/trader`, while
`/home/trader` is `trader:trader 0750`. Templates now target `/opt/index-avg`
with `ProtectHome=true`.

### D4 — Notification outbox unit lacked protected environment

Template now uses a protected service environment file instead of relying on a
working-directory `.env` owned by `trader`.

### D5 — Non-ASCII notification title

`integration/authorization.py` used a Unicode arrow in a notification title;
changed to ASCII `->` to avoid Windows console encoding failures.

### D6 — Django `Popen` runner vs systemd sole supervisor

Added `INDEX_AVG_MANAGED_BY_SYSTEMD` mode. When enabled, the Django manager
refuses to spawn/stop the runner directly and directs callers to the restricted
PAPER control agent, preventing duplicate supervision.

### D7 — Missing frontend risk configuration page

Added a risk configuration page and update API call for the existing backend
`/risk/configuration/` endpoint.

### D9 — Admin user/role pages

Added functional `/admin/users` and `/admin/roles` pages against the existing
backend APIs, with permission guards and server-side role enforcement.

### D10 — ST telemetry outbox wiring

Added optional `ST_NOTIFICATIONS_ENABLED` mapping from selected ST telemetry
events into the durable notification outbox. Duplicate events use the outbox
dedupe key and tests cover entry mapping and heartbeat exclusion.

### D11 — Snapshot materialization

Snapshot ingestion now materializes `ExternalOrder` rows, append-only
`ExecutionEvent` rows, reconciliation runs/issues, and critical `RiskEvent`
rows for unprotected positions. Snapshot tests cover the path.

### D8 — Incomplete `.env.example`

Added documented names for Index PAPER, Telegram, ST telemetry, and runtime
settings.

## 6. Remaining blockers

- Real Zerodha/Kite connection, authentication and order execution: **BLOCKED**
  pending approved credentials, broker contract implementation and explicit
  production authorization.
- LIVE execution path: **BLOCKED/BY DESIGN**; do not enable until broker and
  safety approval.
- Index-avg VPS source/units/tables/migrations: **MISSING** per read-only audit.
- VPS OS identity isolation (Django and ST share `trader`): **BLOCKER**.
- Telegram production credentials/dispatcher: **BLOCKED**.
- Linux SIGTERM/SIGKILL/feed/recovery validation: **NOT TESTED**.
- Full external order/reconciliation materialization from snapshots: incomplete.
- Frontend admin pages: user management, role/permission management and risk
  configuration now exist; live orders, platform settings and system monitoring
  remain missing.
- Real market data and full market-session parity: **NOT TESTED**.

## 7. Recommended sequence

1. Finish local CI green with nested-source skip and systemd template fixes.
2. Implement/verify risk and admin UI surfaces.
3. Implement real broker adapter only behind explicit approval and live flags.
4. Wire reconciliation snapshot materialization and command transport.
5. Deploy only after VPS backup, migrations, identity separation, Index-avg source
   installation and Linux recovery validation.
6. Run an approved live-readiness review before enabling any real orders.

Phase A source verification: `docs/implementation/phase_a_source_verification.md`.

No feature is marked complete solely because a model, endpoint or page exists.
