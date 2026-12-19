# Limited-Usage Checkpoint 4 — Git and Push Readiness

## Current branch

```text
main -> origin/main at 9aea1ea
```

No commit or push has been performed. Local changes are uncommitted. Remote
tracking exists (`origin https://github.com/Vasanth242/ShareMarket-SaaS.git`),
but push readiness cannot be confirmed until a reviewed commit is created and
`git status -sb` is rechecked.

## Change classification

### A — Safe and ready to commit after review

- `backend/apps/core/tests/phase12_base.py`
- `backend/apps/index_paper/tests/test_original_telemetry.py`
- `backend/apps/index_paper/runtime.py`
- `backend/apps/index_paper/tests/test_runtime.py`
- `backend/apps/integration/authorization.py`
- `backend/apps/integration/services.py`
- `backend/apps/integration/st_telemetry_ingest.py`
- `backend/apps/integration/tests/test_ingest.py`
- `backend/apps/integration/tests/test_st_notifications.py`
- `backend/config/settings/base.py`
- `backend/.env.example`
- `frontend/src/App.tsx`
- `frontend/src/app/navigation.tsx`
- `frontend/src/services/risk.ts`
- `frontend/src/services/admin.ts`
- `frontend/src/features/risk/RiskPage.tsx`
- `frontend/src/features/admin/AdminUsersPage.tsx`
- `frontend/src/features/admin/AdminRolesPage.tsx`
- `docs/PROJECT_COMPLETION_AUDIT.md`
- `docs/implementation/phase_a_source_verification.md`
- `docs/implementation/phase_b_market_data_broker.md`
- `docs/implementation/limited_usage_checkpoint_1.md`
- `docs/implementation/limited_usage_checkpoint_2.md`
- `docs/implementation/limited_usage_checkpoint_3.md`
- `docs/implementation/limited_usage_git_handover.md`
- `docs/implementation/phase16_existing_vps_integration_audit.md`

### B — Implemented, needs more validation before commit

- `backend/apps/marketdata/providers/kite.py` — fake transport tests pass; real
  `kiteconnect` dependency/network path is not installed or tested.
- `backend/apps/marketdata/tests/test_kite.py` — tests are deterministic, but
  the provider is not wired into a real feed process.
- `ops/systemd/index-paper*.service` and control/notification units — templates
  are syntactically edited but not installed or `systemd-analyze` validated.
- `backend/apps/integration/services.py` materialization — tested locally, but
  production snapshot schema still emits empty orders/events.

### C — Incomplete / keep uncommitted

- Real Kite authentication/session flow.
- Mock/live Zerodha order lifecycle.
- Background scheduler/worker tier.
- Full ST telemetry→ExecutionEvent bridge.
- Platform settings/monitoring/live orders UI.
- VPS deployment/migration/service changes.

### D — Must never be committed / must be reviewed out

- `github-ci-failures.txt` — 1.1 MB CI log artifact; secret-pattern scan found zero
  hits, but it is test log output and must not enter source control.
- `Index-avg/` — nested repository. Do not add as a normal directory or gitlink.
- `STdailytouchzerodha/` — nested repository with dirty working tree and runtime
  files. Do not commit its changes from the main repo.
- Any `.env`, database, log, runtime spool, backup, generated `dist/`, or
  credential file. `.gitignore` already excludes normal instances; verify before
  staging with `git status --ignored`.
- `st-monitor-frontend.zip` or other generated archives if present.

## Proposed commit plan (do not execute without approval)

1. `test: isolate catalogue availability in coexistence tests`
   - `phase12_base.py`, `test_original_telemetry.py`.
2. `feat: add fake-tested Kite market-data adapter`
   - `marketdata/providers/kite.py`, `marketdata/tests/test_kite.py`.
3. `feat: materialize ST snapshot ledger and outbox events`
   - `integration/services.py`, `integration/st_telemetry_ingest.py`,
     integration tests, settings.
4. `feat: add risk and admin user/role pages`
   - frontend files and risk service.
5. `chore: harden PAPER systemd templates and env documentation`
   - ops templates, `.env.example`, deployment docs.
6. `docs: add completion audit and handover documents`
   - audit/checkpoint/phase docs.

Before committing:

```bash
git status --short
git diff --check
git diff --cached --check
git status --ignored --short
```

Do not stage nested repos, logs, archives, data, `.env` files or credentials.
Do not push until the operator approves the exact commits and verifies the remote
branch state.

## Push readiness

**Not ready to push.** No commits have been created, and the nested source
repositories are unresolved. `main` is at the remote commit `9aea1ea`; local
changes are working-tree only.
