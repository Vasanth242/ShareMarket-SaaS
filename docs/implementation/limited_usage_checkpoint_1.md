# Limited-Usage Checkpoint 1 — Progress and Git Audit

Date: 2026-12-19
Branch: `main` at `9aea1ea`; remote `origin/main` configured.

## Status table

| Area | Status | Evidence | Remaining work | Priority |
|---|---|---|---|---|
| Original strategy preservation | **PARTIALLY VERIFIED** | Phase A source hashes and parity doc; original engine loader; ST source has additive telemetry hooks | Decide packaging of nested repos; accept/revert ST telemetry modifications | P0 |
| Index-avg PAPER isolation | **IMPLEMENTED / LOCAL VERIFIED** | Original adapter, separate tables, owner fail-closed, E2E, two-index restore | Linux feed and VPS deployment | P1 |
| ST LIVE integration | **EXTERNAL / READ-ONLY VERIFIED** | ST market-session controller remains authority; ShareMarket telemetry monitor; no second ST manager | Real broker/ST control remains blocked | P0 |
| Kite market data | **IMPLEMENTED / FAKE-TESTED** | `marketdata/providers/kite.py`, 4 fake transfe tests | `kiteconnect`, real credentials, feed wiring | P1 |
| Broker abstraction | **PARTIAL** | Broker contracts/registry/encryption; Zerodha skeleton | Real adapter capabilities remain disabled | P0 |
| Mock order lifecycle | **NOT IMPLEMENTED** | Zerodha adapter deliberately raises unsupported | Mock transport + lifecycle tests | P1 |
| Authentication/session management | **NOT IMPLEMENTED** | No Kite login/session model or callback | Approved credentials and flow design | P1 |
| Execution ledger | **PARTIAL** | PAPER ledger; ST snapshot materialization; ST telemetry outbox | Full ST telemetry→ExecutionEvent linkage | P1 |
| Background workers | **PARTIAL** | systemd timers; `apps.jobs` null/inline seam | Unified worker/run bookkeeping | P2 |
| Frontend dashboard | **IMPLEMENTED / PARTIAL** | Dashboard/charts/monitors; new risk/admin users/roles | Live orders/settings/monitoring/config editing | P2 |
| Risk management | **IMPLEMENTED** | Backend gate, daily loss, new Risk page | Linux/paper integration verification | P1 |
| Notifications | **IMPLEMENTED / PARTIAL** | Outbox, fake provider tests, ST event mapping | Dispatcher timer/real non-prod test | P2 |
| Security/RBAC | **IMPLEMENTED / PARTIAL** | JWT, RBAC, ownership, encrypted broker creds | VPS user isolation; broker token session | P0 |
| Linux deployment readiness | **BLOCKED** | Read-only VPS audit found missing Index source/tables/identities | Backup, migrations, identities, Linux tests | P0 |

## Git facts

- Branch `main`, HEAD `9aea1ea`; remote tracking `origin/main`.
- No commits or pushes made.
- Working tree: modified backend/frontend/docs/systemd files and untracked implementation/docs.
- `Index-avg` and `STdailytouchzerodha` are nested repositories/gitlinks with dirty working trees. They are not safe to commit as ordinary source.
- `github-ci-failures.txt` is untracked, ~1.1 MB; secret-pattern scan returned zero hits, but it is test log data and should not be committed.
- `.gitignore` excludes `.env*`, `db.sqlite3`, logs, data, node_modules and dist. No local secrets were found in tracked candidates.

## Classification

**Completed and verified:** local PAPER adapter and original-strategy parity; PAPER APIs/ownership; risk/portfolio paper foundations; frontend build; test isolation guard.
**Implemented but not fully verified:** Kite provider, ST outbox mapping, snapshot materialization, new admin/risk UI.
**Partially implemented:** execution bridge, workers, Linux/VPS deployment.
**Not implemented:** real Kite auth/session, real broker orders, unified scheduler.
**Blocked:** VPS deployment, real feed/credentials, production Telegram, Linux recovery tests.

## Critical conflict / data-loss check

No new architectural conflict or data-loss risk was introduced by this checkpoint. The existing blocker remains: Django and ST share an OS identity on the VPS, and Index-avg is not deployed there.

**Checkpoint 1 conclusion: continue, but do not commit nested repos or CI log artifacts.**
