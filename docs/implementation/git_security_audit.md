# Git Security Audit and Safe Push Preparation

Date: 2026-12-19
Branch: `main` at `9aea1ea`
Remote: `origin https://github.com/Vasanth242/ShareMarket-SaaS.git`
No staging, commit, push, merge or deployment was performed.

## 1. Current state

```text
main [origin/main] 9aea1ea
Origin and local main point at the same commit; all work is working-tree-only.
```

Tracked modified files are limited to the implementation/docs/systemd changes
listed below. `Index-avg` is untracked nested source; `STdailytouchzerodha` is a
dirty nested repository/gitlink and must not be added.

## 2. Proposed commit file list

### A — ready for a reviewed commit

Backend:

- `backend/.env.example`
- `backend/apps/core/tests/phase12_base.py`
- `backend/apps/index_paper/runtime.py`
- `backend/apps/index_paper/tests/test_original_telemetry.py`
- `backend/apps/index_paper/tests/test_runtime.py`
- `backend/apps/integration/authorization.py`
- `backend/apps/integration/services.py`
- `backend/apps/integration/st_telemetry_ingest.py`
- `backend/apps/integration/tests/test_ingest.py`
- `backend/apps/integration/tests/test_st_notifications.py`
- `backend/config/settings/base.py`
- `backend/apps/marketdata/models.py`
- `backend/apps/marketdata/migrations/0001_watchlist.py`
- `backend/apps/marketdata/management/__init__.py`
- `backend/apps/marketdata/management/commands/__init__.py`
- `backend/apps/marketdata/management/commands/run_marketdata_service.py`
- `backend/apps/marketdata/live_views.py`
- `backend/apps/marketdata/watchlist_views.py`
- `backend/apps/marketdata/service.py`
- `backend/apps/marketdata/providers/kite.py`
- `backend/apps/marketdata/urls.py`
- `backend/apps/marketdata/tests/test_kite.py`
- `backend/apps/marketdata/tests/test_service.py`
- `backend/apps/marketdata/tests/test_watchlist.py`

Frontend:

- `frontend/src/App.tsx`
- `frontend/src/app/navigation.tsx`
- `frontend/src/services/risk.ts`
- `frontend/src/services/admin.ts`
- `frontend/src/services/marketData.ts`
- `frontend/src/features/risk/RiskPage.tsx`
- `frontend/src/features/admin/AdminUsersPage.tsx`
- `frontend/src/features/admin/AdminRolesPage.tsx`
- `frontend/src/features/live/MarketDataPage.tsx`

Ops/docs:

- `.gitignore`
- `ops/systemd/index-paper-feed.service`
- `ops/systemd/index-paper.service`
- `ops/systemd/sharemarket-control-paper.service`
- `ops/systemd/sharemarket-control-st.service`
- `ops/systemd/sharemarket-notification-outbox.service`
- `ops/systemd/sharemarket-marketdata.service`
- `docs/PROJECT_COMPLETION_AUDIT.md`
- `docs/NEXT_AGENT_HANDOVER.md`
- `docs/implementation/limited_usage_checkpoint_1.md`
- `docs/implementation/limited_usage_checkpoint_2.md`
- `docs/implementation/limited_usage_checkpoint_3.md`
- `docs/implementation/limited_usage_git_handover.md`
- `docs/implementation/phase16_existing_vps_integration_audit.md`
- `docs/implementation/phase_a_source_verification.md`
- `docs/implementation/phase_b_market_data_broker.md`
- `docs/implementation/phase_e1_existing_zerodha_environment.md`
- `docs/implementation/phase_e1_security_ui_deployment.md`
- `docs/implementation/git_security_audit.md`

### B — commit after explicit acceptance

- `backend/apps/marketdata/providers/kite.py` and service: fake-tested only;
  `kiteconnect` is not installed, so real network behavior is unverified.
- `ops/systemd/sharemarket-marketdata.service`: template only; no
  `systemd-analyze verify`, installation or host test.
- Other systemd templates: syntax reviewed, not installed/verified.
- `backend/apps/integration/services.py` snapshot materialization: tested with
  synthetic snapshot orders/events; production ST adapter still emits empty
  orders/events.

### Excluded from the commit

| Path | Reason |
|---|---|
| `Index-avg/` | Nested repository; source dependency must be packaged separately |
| `STdailytouchzerodha/` | Nested repository with dirty runtime files; never commit from main |
| `.env`, `.env.*` | Secrets; ignored and not tracked |
| `tokens/`, token JSON | Bearer credentials; must never enter Git |
| `db.sqlite3`, `*.sqlite3-*` | Local database/runtime data; ignored |
| `logs/`, `data/`, backups, spool | Runtime/operational data; ignored |
| `github-ci-failures.txt` | CI log artifact; now ignored |
| `frontend/dist/`, `design-prototype/dist/` | Generated build output; ignored |
| `st-monitor-frontend.zip` | Already tracked generated archive; **requires a separate approved removal**, not silently deleted |
| `__pycache__/`, `*.pyc` | Generated; ignored |

## 3. Secret/security scan

- No `.env`, token JSON, database, log or generated archive is tracked.
- `.gitignore` now additionally excludes `*.sqlite3-*`, `*.zip` and
  `github-ci-failures.txt`.
- Targeted scan of changed/untracked text found only two test fixtures:
  - `backend/apps/marketdata/tests/test_kite.py` — dummy test key/token values.
  - `backend/apps/marketdata/tests/test_service.py` — dummy state/token fixture.
- These are clearly test-only literals, not production credentials. No real
  Kite, Telegram, Django or control-agent secret was found.
- `st-monitor-frontend.zip` is tracked in the existing repository. It is generated
  output and should be removed with `git rm --cached` only after approval.

## 4. Boundary review

- Index-avg adapter remains PAPER-only and has no broker order client.
- The new Kite market-data provider/service exposes no place/modify/cancel
  methods; the market-data service imports only market-data contracts.
- ST remains externally supervised; no second ST execution manager was added.
- No strategy algorithm was changed. ST telemetry hooks remain the prior
  additive source modification.
- The market-data watchlist only stores instrument IDs; it does not store
  credentials and does not dynamically command live subscriptions yet.

## 5. Tests

```text
Full backend: 660 tests OK (two consecutive runs)
Marketdata app: 28 tests OK
Kite fake tests: 4 tests OK
Market-data service: 3 tests OK
Watchlist: 2 tests OK
Index Paper: 26 tests OK
Notifications: 23 tests OK
Frontend typecheck: exit 0
Frontend production build: exit 0
Migration check: no changes detected
git diff --check: exit 0
```

No real Kite feed, token, broker order or Telegram message was used.

## 6. Recommended commit structure

Feature branch:

```text
feature/phase-e1-market-data-security
```

Suggested commits:

1. `test: isolate catalogue availability in coexistence setup`
2. `feat: add fake-tested Kite market-data bridge and watchlist`
3. `feat: materialize ST snapshot ledger and outbox events`
4. `feat: add risk and admin users/roles pages`
5. `chore: harden market-data/PAPER systemd templates and env docs`
6. `docs: record E1 security audit and handover`

Recommended commands (do not execute until approved):

```bash
git switch -c feature/phase-e1-market-data-security
# stage only the explicit file list above; never `git add .`
git status --short
git diff --cached --check
git commit -m "..."
```

Do not push `main`; push the feature branch only after the report is approved and
the remote/PR target is confirmed.

## 7. Remaining blockers

- Real KiteTicker connection (`kiteconnect` absent) is unverified.
- ST token is mode 0644 and non-atomic; protected snapshot/user is not created.
- `sharemarket-marketdata.service` is template-only and untested.
- No VPS/index migrations, token publication, service installation or Linux
  recovery validation.
- Watchlist does not yet drive live Kite subscriptions.
- Real broker auth/order lifecycle remains deliberately unimplemented.
- `st-monitor-frontend.zip` remains tracked until separately approved removal.

**Push status: NOT READY TO PUSH. Do not stage or commit without approval.**
