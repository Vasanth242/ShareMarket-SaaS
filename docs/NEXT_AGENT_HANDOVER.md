# NEXT AGENT HANDOVER — ShareMarket SaaS

Date: 2026-12-19
Start here. Do not repeat completed work.

## 1. Architecture / operating model

- ST Daily Touch remains the external LIVE Zerodha engine; it owns scanner,
  order manager, targets, SL, partial exits and EOD. ShareMarket is read-only
  for ST order execution and telemetry.
- Index-avg is PAPER only. The original `papertrader.IndexEngine` is loaded by
  `Index-avg/original_plugin`; it has no broker order client or credentials.
- ShareMarket is Django/DRF + React/Vite. PAPER orders, positions, P&L and risk
  are separate from ST LIVE data.
- Systemd is intended to be the sole Index PAPER runner supervisor. The external
  ST market-session controller remains the ST session authority.

## 2. Completed and evidenced

- ST read-only telemetry/spool ingestion, ST monitor APIs and dashboard.
- JWT auth, RBAC, subscriptions/entitlements, audit, paper execution, risk gate,
  portfolio ledger, notification outbox with fake-provider tests.
- Original Index-avg adapter and parity/E2E tests; manual close; ownership;
  two-index restore; reconciliation block; fail-closed owner ingestion.
- Test isolation guard; full suite 655 tests OK twice.
- Fake-tested Kite market-data adapter.
- ST snapshot materialization for orders/events/reconciliation/risk.
- ST telemetry→durable outbox mapping behind `ST_NOTIFICATIONS_ENABLED`.
- Risk page; admin users and roles pages.
- Systemd/control-agent path and invocation fixes.

## 3. Current Git

- Branch `main`, HEAD `9aea1ea`, remote `origin/main`.
- Uncommitted changes and untracked docs/source. No commits/pushes.
- Nested `Index-avg/` and `STdailytouchzerodha/` repos are dirty and must not be
  committed as ordinary main-repo files.
- `github-ci-failures.txt` is an untracked log artifact and must not be committed.

## 4. Test state

```text
Full backend: 660 tests OK
Index Paper: 26 OK; Notifications: 23 OK; Marketdata: 28 OK
Kite fake tests: 4 OK; ST outbox: 2 OK; snapshot ledger: 1 OK
Control agent: 7 OK; reconciliation: 2 OK; original adapter: 11 OK
Frontend typecheck/build: 0
Migration check: no changes detected
```

## 5. Incomplete / blockers

- Real Kite login/session/request-token/access-token flow.
- Mock/live Zerodha order lifecycle; real order capabilities deliberately disabled.
- Unified worker/scheduler; `apps.jobs` is null/inline and external timers are
  the current scheduling mechanism.
- Full ST telemetry→ExecutionEvent bridge and reconciliation policy.
- Platform settings, live orders, monitoring and instance config UI.
- Linux SIGTERM/SIGKILL/feed/reconnect/recovery validation.
- VPS Index-avg source, migrations, isolated service identities and tables.
- Production Telegram credentials/dispatcher.

## 6. Files to inspect first

- `docs/PROJECT_COMPLETION_AUDIT.md`
- `docs/implementation/phase_a_source_verification.md`
- `docs/implementation/phase_b_market_data_broker.md`
- `docs/implementation/limited_usage_checkpoint_1.md` through `3`
- `docs/implementation/limited_usage_git_handover.md`
- `backend/apps/marketdata/providers/kite.py`
- `backend/apps/integration/services.py`
- `backend/apps/integration/st_telemetry_ingest.py`
- `backend/apps/brokers/adapters/zerodha.py`
- `backend/apps/jobs/`
- `frontend/src/App.tsx`, `frontend/src/app/navigation.tsx`
- `ops/systemd/`

## 7. Recommended order

1. Add a mock-only Zerodha transport contract and tests (submission, ack,
   rejection, partial/full, modify, cancel, timeout, idempotency, reconcile).
2. Add Kite login URL/request-token/session/refresh APIs with mocked exchange.
3. Add a minimal persisted job-runner seam and timer templates.
4. Complete ST telemetry→ExecutionEvent linkage with gap reporting.
5. Wire Kite provider into an isolated feed process; validate fake/network-free.
6. Linux staging tests only after 1–5 and VPS backup/migrations/identity fixes.

## 8. Approval required

- Adding `kiteconnect` or equivalent dependency.
- Non-production Kite credentials and redirect URL.
- Enabling any broker order capability or LIVE authorization.
- ST control transport.
- VPS changes, migrations, service restarts, Telegram sends, commit or push.
- Any change to original ST/Index strategy source.

## 9. Do not repeat

Do not rebuild auth/RBAC, paper execution, portfolio, risk gate, ST monitor,
Index-avg adapter, ownership/migrations 0004, outbox mechanics, Kite fake adapter,
snapshot materialization, risk/admin UI, or test-isolation guard.

## 10. Exact next action

Open `docs/implementation/limited_usage_git_handover.md`, review the proposed
commit plan and exclude nested repositories/log artifacts. Then implement the
mock-only Zerodha transport contract (no capabilities enabled, no real orders)
and its deterministic lifecycle tests.

## 11. Staging classification

**NOT READY FOR STAGING.** Local paper/regression work is strong; real broker
auth/orders, Linux recovery, VPS Index deployment/migrations and Telegram remain
unverified.
