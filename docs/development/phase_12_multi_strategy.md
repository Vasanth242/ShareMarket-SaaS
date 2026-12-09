# Phase 12 — Multi-Strategy Paper Execution Notes

Paper-only coexistence validation for ST and Index-avg. Architecture:
`docs/architecture/multi_strategy_paper.md`, `portfolio_ledger.md`.
Completion evidence: `docs/strategy_analysis/phase_12_validation_report.md`.

## Changes

### Portfolio ledger (`apps/portfolio`)

- Read-only derivation from filled paper orders: open positions, average cost, closed cycles,
  realized/unrealized P&L, gross exposure, strategy/instance attribution.
- `GET /api/v1/portfolio/`; frontend `/trades` and `/history` pages.
- No new fill/position tables.

### Risk

- `max_open_positions` now counts filled open positions (user-level across strategies) from the
  ledger instead of `OPEN` paper-order status.
- New `RiskConfiguration.max_gross_exposure` (default 1,000,000) with migration; entries reject with
  `GROSS_EXPOSURE_EXCEEDED`; ledger failure rejects with `PORTFOLIO_UNAVAILABLE` (fail closed).
- Exits remain exempt (ADR-0025). `max_daily_loss` remains **unenforced**.

### Session runner

`apps/strategy_runtime/paper_session.py` — sequential deterministic ST/Index tasks with per-task
failure isolation, health update and `paper.session_error` audit. No scheduler/worker.

### Attribution

- `PaperOrderSerializer`: strategy, intent type, instance name.
- `RiskDecisionSerializer`: strategy/instance attribution.
- Frontend paper-orders/risk tables show attribution; active positions/history pages added.

## Tests

- Portfolio: 11 tests (SC/partial/final cycles, marks, exposure, API ownership/attribution).
- Strategy runtime: 11 tests (coexistence, same-strategy instances, duplicate replay, failure
  isolation, recovery, performance workload).
- Full suite: **429 tests OK** (Phase 11 baseline 407 + 22).

## Commands / actual results

```text
backend> python manage.py test apps.portfolio apps.strategy_runtime apps.risk --settings=config.settings.testing
Ran 36 tests ... OK

backend> python manage.py test --settings=config.settings.testing
Ran 429 tests in 15.137s
OK

backend> manage.py check --settings=config.settings.development
System check identified no issues (0 silenced).

backend> manage.py makemigrations --check --dry-run --settings=config.settings.testing
No changes detected

frontend> npm run typecheck   → exit 0
frontend> npm run build       → success
```

Performance workload: 4 instances (2 ST + 2 Index), 42 Index tick events + 2 ST steps, sequential
session measured **~0.040 s** locally (test environment). Not a scalability claim.

## Limitations

- Daily-loss enforcement not operational; `max_daily_loss` unenforced.
- P&L average-cost, zero fees/slippage, synthetic marks; not accounting-grade.
- No per-strategy exposure cap; only user-level open-position/gross-exposure plus per-intent limits.
- No scheduler/worker; synchronous session runner only.
- SQLite single-writer; no threaded concurrency test or production scalability claim.
- Paper fills optimistic; no broker/SL-LIMIT/reconciliation/real data.
- Original strategies untouched/unexecuted.
