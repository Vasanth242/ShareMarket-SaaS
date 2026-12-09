# Phase 13 — Plugin-Centric Hardening, Execution Routing & Operational Reliability

Status: Complete (paper-only). Awaiting Phase 14 approval.
Environment: Windows, local Python 3.15.2 interpreter (Django 5.2.19 LTS), SQLite.

## A. Executive summary

Phase 13 established the plugin-owned decision / platform-routed execution boundary, made strategy
execution-mode aware without changing strategy rules, and hardened risk, ledger, reconciliation,
security and UI. It added a persisted paper daily-loss guardrail, fixed partial-fill accounting,
added read-only state↔ledger reconciliation, and revokes refresh tokens on password change.

All 455 backend tests pass; frontend typecheck/build pass; Django dev/production/deploy checks,
migration drift and `pip check` are clean. Paper-only: no broker/live activity.

## B. Files inspected

Repository structure, Phases 1–12 docs/ADRs, plugin contract/registry/context/runtime, ST/Index
engines/plugins/views, execution models/services/serializers/views, broker contracts (live
unavailable), risk models/services/serializers/views/tests, portfolio ledger/exposure/API, instances
and state, session runner, auth/serializers/views/cookies/settings, audit/notifications, frontend
risk/portfolio/orders/instances/navigation, tests and local auth configuration. Original strategy
repositories were not opened/modified.

## C. Files created

- `backend/apps/plugins/runtime.py`
- `backend/apps/strategy_st/runtime.py`, `backend/apps/strategy_index/runtime.py`
- `backend/apps/execution/router.py`
- `backend/apps/risk/daily_loss.py`, `backend/apps/risk/migrations/0003_dailyrisksnapshot.py`
- `backend/apps/risk/tests/test_daily_loss.py`
- `backend/apps/portfolio/reconciliation.py`
- `backend/apps/portfolio/management/{__init__.py,commands/__init__.py,commands/reconcile_paper.py}`
- `backend/apps/portfolio/tests/test_partial_fills.py`, `test_reconciliation.py`
- `backend/apps/strategy_runtime/tests/test_execution_boundary.py`
- `backend/apps/accounts/tokens.py`
- `docs/architecture/plugin_runtime_execution.md`, `daily_loss.md`, `reconciliation.md`
- `docs/security/phase_13_security_review.md`
- `docs/development/phase_13_hardening.md`
- `docs/strategy_analysis/phase_13_validation_report.md`
- `docs/architecture/architecture_decisions/ADR-0027-daily-loss-baseline.md`
- `docs/architecture/architecture_decisions/ADR-0028-plugin-runtime-execution.md`

## D. Files modified

- `apps/plugins/contract.py`; `strategy_st/plugin.py`; `strategy_index/plugin.py`
- `strategy_st/views.py`; `strategy_index/views.py`; `strategy_runtime/paper_session.py`
- `apps/execution/services.py` (router delegation); `strategy_st/engine.py` and
  `strategy_index/engine.py` (execution-mode argument only)
- `apps/risk/models.py`, `services.py`, `views.py`, `urls.py`
- `apps/portfolio/services.py`, `views.py`, `urls.py`
- `apps/accounts/views.py`, `apps/accounts/tests/test_profile.py`
- `apps/portfolio/tests/test_ledger.py`, `test_api.py`
- Frontend `api/errors.ts`, `services/risk.ts`, `services/portfolio.ts`,
  `features/execution/PaperOrdersPage.tsx`, `features/portfolio/ActiveTradesPage.tsx`
- Docs: ADR-0023 status, ADR README, README, roadmap, tests README

## E. Files deleted

None.

## F. Authentication preflight findings and fixes

- Development CSRF trusted origins for Vite (`localhost`/`127.0.0.1:5173/5174`) were already added;
  verified with trusted-Origin refresh test. Production remains strict and reads environment.
- Email login uses `authenticate(username=email)`; built-in user requires username to equal lowercase
  email. Superuser must be created/updated accordingly and `seed_rbac` run.
- Registration 400 was serializer validation (password rules/email); the frontend now surfaces the
  first validation detail.
- CORS/cookies/CSRF not weakened. No auth redesign.

## G. Portfolio ledger assessment

- Fixed: all `PaperOrder` rows with `filled_quantity > 0` and a price are included, regardless of
  terminal status, covering partial entries/exits and partially filled-then-cancelled orders.
- Average-cost, Decimal, closed-cycle, attribution and restart-derived behavior preserved.
- Tests cover partial entry/exit, cancelled partial, multiple entries, open-position risk count.

## H. Daily-loss protection implementation and validation

- Central, user-scoped, paper-only **entry guardrail**; no exits/liquidation generated.
- `DailyRiskSnapshot` per user/IST date persists baseline and survives restart.
- `daily_pnl = Δrealized + Δunrealized` from the paper ledger; limit from `max_daily_loss` (>0;
  <=0 disables); breach at `daily_pnl <= -limit`.
- Missing marks/incomplete baseline → entries fail closed (`DAILY_LOSS_UNAVAILABLE`); exits exempt.
- Session runner initializes baseline; risk also ensures it.
- API/UI show OK/BREACHED/UNAVAILABLE/DISABLED/NOT_INITIALIZED.
- Limitations: baseline is first paper session/evaluation, not midnight/broker equity; synthetic
  marks; zero fees/slippage/taxes. Not broker-equivalent protection.

## I. Risk-control hardening

- Entries: entitlement, paper mode, quantity/value/instrument, user-level open positions, gross
  exposure, daily loss, rate; exits exempt.
- Per-intent limits vs user-level exposure/daily guardrails documented.
- Risk remains allow/reject only; no signal generation or liquidation.
- Rejection codes/reasons persisted in `RiskDecision`/intent/audit.

## J. Database/concurrency assessment

- Additive `risk.0003_dailyrisksnapshot` migration; no PostgreSQL switch/destructive migration.
- SQLite WAL enabled; single-writer. `select_for_update`/CAS where applicable; daily snapshot unique
  constraint handles races. Full concurrent risk read/write isolation is not claimed.
- PostgreSQL migration strategy documented (env settings, schema compatibility, migration order,
  data migration/rollback) but not executed.

## K. Worker/supervisor assessment

`DisabledSupervisor` remains. `run_paper_session` is synchronous, explicit, deterministic, with
per-task failure isolation and daily baseline initialization. No auto-start, background thread,
scheduler or live execution. Future supervisor requirements documented (explicit start, locking,
heartbeat, idempotency, recovery).

## L. Recovery and reconciliation

- Existing state/replay recovery tests remain green.
- Read-only reconciliation compares ST `live_trades` / Index `active_position` quantities with the
  ledger; reports STATE_MISSING / LEDGER_MISSING / QUANTITY_MISMATCH. No writes/invented fills.
- API and `reconcile_paper` command; frontend panel.

## M. Security findings and fixes

- Password change revokes all outstanding refresh tokens, clears refresh cookie, audits
  `auth.password_changed`; access tokens survive until 15-minute expiry (documented).
- CSRF/CORS/ownership/IDOR tests pass; no production weakening; no secrets logged.
- Residual: per-process LocMem throttling, audit retention/tamper resistance, key custody, no
  VAPT/dependency vulnerability audit. `pip check` clean.

## N. Audit and monitoring improvements

Added password-change audit; daily-loss risk decisions persist status/reasons; reconciliation is
diagnostic-only. No historical audit deletion. Retention/tamper resistance remains incomplete.

## O. Frontend changes

Daily-loss panel on Paper Orders; reconciliation panel on Active Trades; validation-detail errors;
paper/synthetic disclaimers. Existing execution-mode/paper labels retained. Typecheck/build pass.

## P. Tests added

Daily loss (baseline, realized/unrealized, boundary, day rollover, missing marks, exits, disabled,
API), partial-fill ledger, reconciliation (all discrepancy types, command, read-only), plugin
runtime/execution router/live rejection/mode-aware call sites, password token revocation/audit.
Existing Phase 12 tests updated only for the now-enabled daily-loss flag.

## Q. Full backend test results

```text
Ran 455 tests in 18.042s
OK
```

Auth suite: 46 tests OK. No tests deleted/skipped/weakened.

## R. Regression test results

All Phases 2–12 suites pass within the 455-test run. No prior architecture replaced.

## S. Django checks

- Development: no issues.
- Production: no issues with check-only env secrets.
- `check --deploy` production: no issues (check-only env).

## T. Migration checks

`makemigrations --check --dry-run` → `No changes detected`.
Local development `migrate` applied `risk.0003_dailyrisksnapshot` successfully.

## U. Frontend typecheck/build

`npm run typecheck` → exit 0; `npm run build` → success (74 modules).

## V. Windows validation

All tests/builds/checks above ran on Windows. Application startup/auth preflight verified.

## W. Linux/Docker/CI validation

Not executed; no claim. Cross-platform portability was reviewed (no OS-specific strategy paths,
no Selenium/Chrome/systemd/broker SDK).

## X. Performance and concurrency testing

No new benchmark beyond existing 4-instance paper workload; full suite 18.0 s. Daily-loss checks add
ledger reads/one persisted baseline per user/day. SQLite single-writer; no threaded concurrency test
or production scalability claim.

## Y. Git status and diff summary

Root repository has no commits; all project files remain untracked (`git status` shows directories).
No Phase 13 commit was made. `Index-avg` status is clean. `STdailytouchzerodha` retains pre-existing
staged files; Phase 13 made no writes there. Original strategy files were not modified/executed.

## Z. Remaining limitations

Daily loss uses first-session baseline/synthetic marks/zero fees; no midnight equity. No
worker/scheduler, no PostgreSQL migration, SQLite concurrency limits, no broker reconciliation/real
market data, optimistic fills. Access tokens survive password change until expiry. Audit retention/
tamper resistance and shared cache throttling remain. No VAPT claim. Linux/Docker/CI unverified.

## AA. Unverified behavior

Real broker/market data, margins, fills, SL-LIMIT/reconciliation, fees/slippage, midnight equity,
daily-loss behavior with real marks, concurrent multi-process risk isolation, Linux/Docker/CI,
production scale.

## AB. Deviations from strategy rules

None. Only execution-mode plumbing changed (`instance.execution_mode` instead of literal `"PAPER"`);
signals, entries/exits, SL, targets, trailing, sizing, state and parity rules are unchanged.

## AC. Broker/live-trading activity

Confirmed: no Zerodha/broker connection or auth, no credentials, no real orders/market data, no live
mode. LIVE adapter is unavailable and rejects; no live execution path.

## AD. Phase 14 readiness

Architecture now has a plugin-owned runtime boundary, mode router, central guardrails and safer
ledger/security operations with full regression green. Phase 14 can be planned for controlled
paper operations, but live trading is not ready or authorized; worker/Postgres/real-data gaps remain.
