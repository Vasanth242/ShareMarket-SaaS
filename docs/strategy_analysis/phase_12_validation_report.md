# Phase 12 — Multi-Strategy Paper Execution & Coexistence Validation Report

Status: Complete (paper-only). Awaiting Phase 13 approval.
Environment: Windows, local Python 3.15.2 interpreter (Django 5.2.19 LTS), SQLite.

## A. Executive summary

ST and Index-avg run together through one paper platform. Phase 12 found and fixed an ineffective
open-position risk control (it counted only `OPEN/PARTIALLY_FILLED` orders, while filled entries are
`FILLED`), added a central derived portfolio/P&L ledger, user-level gross-exposure enforcement,
strategy/instance attribution, and a deterministic multi-strategy session runner with failure
isolation. Both strategies retain independent instance state, orders, idempotency and trade cycles.

Full backend suite: **429 tests OK**. Frontend typecheck/build pass. No broker/live activity.

## B. Architecture changes

- New read-only `apps/portfolio` derived ledger (no new fill/position tables): open positions,
  average cost, closed cycles, realized/unrealized P&L, gross exposure.
- `max_open_positions` now counts filled open positions (user-level across strategies).
- New `RiskConfiguration.max_gross_exposure` (default 1,000,000) rejects entries above aggregate
  cost-basis exposure; exit intents exempt. Ledger failure rejects entries (`PORTFOLIO_UNAVAILABLE`).
- `run_paper_session` deterministic sequential coordinator with per-task failure isolation.
- Paper-order/risk-decision attribution (strategy, intent type, instance name).
- Frontend `/trades`, `/history`, paper-order/risk attribution.
- Daily-loss enforcement still **not implemented** (ADR-0023 addendum).

## C. Files inspected

Both strategy integrations (ST engine/tests, Index engine/config/provider/tests), Phase 10/11
validation reports, risk/execution models+services+serializers/views, order-intent/idempotency,
instances/state, market-data registry/providers/ticks, plugin registry, audit/notifications,
subscription/entitlement, strategy_runtime supervisor, frontend execution/instances/navigation/App,
ADRs, tests. Original strategy repos were not opened/modified in Phase 12.

## D. Files created

- `backend/apps/portfolio/`: `__init__.py`, `apps.py`, `services.py`, `views.py`, `urls.py`
- `backend/apps/portfolio/tests/`: `__init__.py`, `test_ledger.py`, `test_exposure.py`, `test_api.py`
- `backend/apps/strategy_runtime/paper_session.py`
- `backend/apps/strategy_runtime/tests/`: `__init__.py`, `base.py`, `test_coexistence.py`,
  `test_failure_isolation.py`, `test_recovery.py`, `test_performance.py`
- `backend/apps/core/tests/phase12_base.py`
- `backend/apps/risk/migrations/0002_riskconfiguration_max_gross_exposure.py`
- `frontend/src/services/portfolio.ts`
- `frontend/src/features/portfolio/ActiveTradesPage.tsx`, `TradeHistoryPage.tsx`
- `docs/architecture/multi_strategy_paper.md`, `portfolio_ledger.md`
- `docs/development/phase_12_multi_strategy.md`
- `docs/strategy_analysis/phase_12_validation_report.md`
- `docs/architecture/architecture_decisions/ADR-0026-paper-portfolio-ledger.md`

## E. Files modified

`apps/risk/models.py`, `services.py`, `serializers.py`; `apps/execution/serializers.py`, `views.py`;
`config/settings/base.py`, `config/urls.py`; frontend `services/execution.ts`, `risk.ts`,
`features/execution/PaperOrdersPage.tsx`, `App.tsx`, `app/navigation.ts`; docs ADR-0023 addendum,
ADR README, roadmap, README, tests README.

## F. Files deleted

None.

## G. Original strategy preservation

No original ST/Index file was modified or executed. No original module imported. `git -C Index-avg
status` was clean; `STdailytouchzerodha` retains pre-existing staged entries, untouched by Phase 12.

## H. ST coexistence validation

ST runs alongside Index via the session runner; its state/order/lifecycle remains in
`st/engine` and `PaperOrder` attribution. ST entry, stop/target/partial/EOD behavior continues to
pass Phase 9/10 suites. Cross-strategy tests assert ST order and state exist independently while
Index also enters.

## I. Index-avg coexistence validation

Index tick replay runs alongside ST; `index/engine` state, attempts, trailing and forced-exit logic
remain intact. Phase 11 suite still passes. Session tests assert Index entry and position are
independent of ST.

## J. Multi-instance validation

- ST vs Index, ST vs ST, Index vs Index, same user and cross-user ownership tests.
- Separate state rows, instance-scoped orders, separate idempotency keys (asserted distinct), separate
  audit/notification attribution.
- API ownership returns 404 for foreign instances/portfolio/orders.

## K. Market-data coexistence

ST uses synthetic candle provider; Index uses synthetic NIFTY daily/tick provider. Both are
registered together; no real data. Tests verify independent state and that missing/invalid Index data
produces `DEGRADED` without blocking ST, and a missing ST provider produces `FAIL` without blocking
Index. No shared mutable event/candle buffers.

## L. Shared risk validation

Both strategies use the same risk engine. Entries are gated by entitlement, paper mode, quantity,
order value, instrument type, user-level open-position count and gross exposure. Exits are exempt
(ADR-0025). Boundaries:
- per-intent: execution mode, quantity, order value, instrument, entitlement;
- user-level across strategies: open positions, gross exposure, recent-intent rate;
- no per-strategy exposure cap, no daily-loss enforcement, no margin/equity model.

## M. Order-intent validation

Both strategies create intents through the same service. Keys are distinct and instance-scoped
(`st:...` vs `idx:...`); no cross-strategy collisions. Repeated ST/Index tasks do not duplicate
orders. Paper order/risk attribution now includes strategy/intent type/instance.

## N. Idempotency validation

DB `unique(user, idempotency_key)` and one-to-one paper order remain authoritative. Tests cover
duplicate session replay for both strategies, crash/replay behavior inherited from Phases 9–11, and
independent keys. No architecture weakened.

## O. Paper execution validation

Both strategies use the same paper pipeline (`immediate_full`). Entries/exits modeled as intents;
no strategy-specific execution bypass. Fills remain optimistic; paper results are not real
performance.

## P. Trade lifecycle validation

ST: entry, initial stop, T1 50% partial, SL-to-cost, T2, stop/EOD exits, recovery/reconciliation
tests from Phase 9/10 remain green.
Index: selection, entry, SL, T1/trailing, forced exit, recovery from Phase 11 remain green.
Cross-strategy: independent active positions/cycles; portfolio ledger closes ST and Index cycles
independently with correct attribution.

## Q. Failure isolation

- ST missing provider → ST `FAIL`; Index enters normally.
- Index missing data/day skip → Index `DEGRADED`; ST enters normally.
- Session catches per-task errors, records `paper.session_error`, continues.
- Shared SQLite write failure is platform-wide; not isolatable. Documented.

## R. Recovery

Both strategies with active positions recover via persisted state; replaying the same session does
not duplicate orders. New session tasks with later events preserve active positions and attempts.
No autonomous restart; manual/replay only.

## S. Reconciliation

Portfolio ledger reconciles filled orders into positions/closed cycles. Tests assert ST partial
cycle and Index full cycle values, attribution, and open-position counts. No broker reconciliation;
paper-only. No automatic correction of strategy state vs ledger divergence.

## T. P&L and daily-loss assessment

Implemented: central derived ledger with realized total/today, unrealized (synthetic marks),
gross exposure, closed cycles, strategy/instance attribution, open-position/gross-exposure risk
controls.

Not implemented: `max_daily_loss` enforcement. A correct daily calculation needs day-start
equity/marks, fee policy and daily-change accounting; all-time unrealized is not valid. The ledger is
a prerequisite. **No daily-loss protection is claimed.**

## U. Worker/scheduler assessment

No scheduler/worker exists; `DisabledSupervisor` remains. `run_paper_session` is synchronous and
manual/replay-driven, with deterministic ordering. No background process, no live execution. A
future worker must preserve idempotency and per-instance failure isolation.

## V. Audit and notifications

Both strategies emit strategy-specific audit/notification events with instance metadata. Session
failures add `paper.session_error`. Portfolio API is read-only. Tests assert attribution and
ownership; no credentials/sensitive values logged.

## W. Frontend validation

- Catalogue/instance pages support both strategies.
- `/trades`: open paper positions with strategy/instance/instrument/qty/avg cost/mark/open P&L.
- `/history`: closed paper trades with strategy/instance and realized P&L.
- Paper-orders/risk tables show strategy, instance, intent type.
- Paper/synthetic labels retained; no real-performance claims. Typecheck/build pass.

## X. Performance and concurrency results

Workload: 4 instances (2 ST + 2 Index), 42 synthetic Index tick events + 2 ST steps, sequential
session; measured **~0.040 s** locally (test environment). Full suite ~15.1 s. SQLite single-writer;
no threaded concurrency test, no production scalability/throughput claim. State writes use
`select_for_update`/CAS; DB uniqueness protects duplicate intents.

## Y. Cross-platform validation

Windows tested. Linux/Docker/CI not executed; no claim. Both strategies remain free of Selenium,
Chrome, systemd, broker SDKs, live credentials and OS-specific paths.

## Z. Test commands and actual results

```text
backend> python manage.py test apps.portfolio apps.strategy_runtime apps.risk --settings=config.settings.testing
Ran 36 tests ... OK

backend> python manage.py test --settings=config.settings.testing
Ran 429 tests in 15.137s
OK

backend> manage.py check --settings=config.settings.development
System check identified no issues (0 silenced).

backend> manage.py check --settings=config.settings.production   (check-only env secrets)
System check identified no issues (0 silenced).

backend> manage.py makemigrations --check --dry-run --settings=config.settings.testing
No changes detected

frontend> npm run typecheck   → exit 0
frontend> npm run build       → success
```

Production check fails closed without required secrets; none stored.

## AA. Regression results

All 429 tests pass, including Phases 2–11 (407 prior + 22 Phase 12). No tests deleted/weakened/skipped.
No prior architecture replaced. Frontend green; no migration drift.

## AB. Security findings

No new high/critical issue. Portfolio/orders/risk APIs are authenticated and user-scoped; foreign
objects 404. No secrets. Exit exemption remains intentional. Ledger is derived from user's own fills.
Residual risks: LocMem throttling, token revocation, audit retention, co-located encryption key,
unenforced daily loss, synthetic marks. No VAPT claim.

## AC. Known limitations

Daily-loss not enforced; P&L average-cost/zero-fee/synthetic-mark; no per-strategy exposure cap; no
scheduler/worker; SQLite single-writer; optimistic paper fills; no broker SL-LIMIT/reconciliation/real
data; no threaded concurrency or scalability claim; unmatched sells ignored; no admin portfolio view;
Linux/Docker/CI unverified.

## AD. Unverified behaviour

Real broker/market data, margins, fills, SL-LIMIT/reconciliation, fees/slippage, day-start marks,
daily-loss behavior, production concurrency/scalability, Linux/Docker/CI. No real-market parity claim.

## AE. Behavioural discrepancies

- PRESERVED: both strategy rule sets and lifecycle behavior from Phases 9/11.
- ARCHITECTURALLY ADAPTED: shared paper risk/execution/audit; derived ledger; session runner;
  user-level exposure; attribution; manual replay.
- INTENTIONAL DIFFERENCE: open-position risk now reflects filled paper positions (was effectively
  zero); gross exposure added; portfolio/P&L visibility; no daily-loss enforcement.
- UNVERIFIED: items in AD.
- DEVIATION: none in strategy rule math; risk-boundary change is intentional and documented.

## AF. Broker and live-trading activity

Confirmed: no Zerodha connection/authentication, no real credentials, no real orders, no live
execution/market data, no live mode. Original strategy repos untouched/unexecuted.

## AG. Phase 13 readiness

The platform now demonstrates paper multi-strategy coexistence, isolation, idempotency, recovery and
shared exposure/risk, with full regression green. Ready for Phase 13 planning with explicit
limitations: no worker/scheduler, no daily-loss enforcement, optimistic fills, no broker
reconciliation/real data, and SQLite concurrency limits. No live-trading readiness is claimed.
