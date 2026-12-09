# Phase 10 — ST Daily Touch Behavioural Parity Validation & Paper Testing

Status: **Complete (paper-only)**. Awaiting explicit Phase 11 approval.
Date: 2026-11-28 (Asia/Kolkata)
Plugin: `st-daily-touch` v1.0.0, plugin contract 1.0
Environment: Windows, local Python 3.15.2 interpreter (Django 5.2.19 LTS, DRF 3.18.3)

## A. Executive summary

Phase 10 validated the Phase 9 ST integration with deterministic fixtures, a new versioned golden
dataset layer, and expanded tests for entry/exit sequencing, idempotency, crash recovery,
reconciliation, risk rejection, configuration, health, audit/notifications and multi-instance
isolation. Inspection found **nine integration defects/risks**; all were fixed with targeted engine
changes and covered by tests. The full backend suite passes (**354 tests OK**), the ST suite passes
(**53 tests OK**), Django dev/production checks are clean, there is no migration drift, and the
frontend typechecks and builds.

No real market data, broker, credentials, network call, live order or live execution mode was used.
`Index-avg/` was not opened. Original strategy sources were not modified or executed.

Daily P&L / `max_daily_loss` enforcement remains **not operational**; see Section Q and ADR-0023.

## B. Files inspected

- `backend/apps/strategy_st/` — `engine.py`, `parity.py`, `plugin.py`, `config.py`, `bootstrap.py`,
  `views.py`, `urls.py`, `migrations/`, existing tests (`test_engine.py`, `test_parity.py`,
  `test_plugin.py`, `test_api.py`, `test_views.py`, `factories.py`, `base.py`).
- `backend/apps/execution/` — models, services, idempotency/materialization behaviour.
- `backend/apps/risk/` — models, services, fail-closed gate.
- `backend/apps/instances/` — lifecycle, state CAS, health, ownership checks.
- `backend/apps/marketdata/` — contracts, registry, fixture/scenario providers.
- `backend/apps/audit/`, `apps/notifications/`, `apps/subscriptions/` — audit scrub, event creation,
  entitlement checks.
- `backend/apps/core/tests/phase8_base.py` — test conventions/fixtures.
- `backend/config/settings/*` — test/dev/production configuration.
- `docs/strategy_analysis/st_strategy_integration.md`, `ST_integration_parity_report.md`,
  `strategy_behaviour_baseline.md`, Phase 8/9 development docs.
- `docs/architecture/architecture_decisions/ADR-0018`…`ADR-0022`.
- `frontend/src/features/execution/PaperOrdersPage.tsx`,
  `frontend/src/features/instances/StrategyInstancesPage.tsx`, related services.
- Original strategy **read-only from Phase 9 record only**; no source file was opened in Phase 10.

## C. Files created

- `backend/apps/strategy_st/tests/golden_datasets.py`
- `backend/apps/strategy_st/tests/test_golden.py`
- `backend/apps/strategy_st/tests/test_validation.py`
- `docs/strategy_analysis/golden_fixtures.md`
- `docs/strategy_analysis/paper_execution_limitations.md`
- `docs/strategy_analysis/phase_10_validation_report.md` (this file)
- `docs/architecture/architecture_decisions/ADR-0023-daily-pnl-gap.md`
- `docs/development/phase_10_st_validation.md`

## D. Files modified

- `backend/apps/strategy_st/engine.py` — nine fixes (Section AB).
- `backend/apps/strategy_st/tests/base.py` — scenario-provider registration helper.
- `frontend/src/features/instances/StrategyInstancesPage.tsx` — accurate paper-only/synthetic-data
  banner; no layout redesign.
- `docs/strategy_analysis/ST_integration_parity_report.md` — Phase 10 addendum.
- `docs/architecture/architecture_decisions/README.md` — ADR-0023 entry.
- `docs/roadmap/implementation_roadmap.md`, `README.md`, `tests/README.md` — Phase 10 pointers.

## E. Files deleted

None.

## F. Original strategy preservation

- No original strategy file was modified.
- No original strategy file was executed (no scanner, no backtest, no OrderManager).
- No original strategy module is imported at runtime by the platform.
- `Index-avg/` was not opened in Phase 10.
- No credentials or tokens were read or reproduced.

## G. Golden datasets

New module `golden_datasets.py`, version **1.0**, source explicitly labelled synthetic. Two
datasets: `entry-immediate-01` (5m touch/reclaim → immediate LONG paper entry) and
`exit-t1-t2-01` (1m T1 partial then final T2). Each carries day, timestamps, config overrides,
expected actions/orders/state. Documented in `golden_fixtures.md`. No randomness, no network, no
external files.

## H. Entry parity validation

Covered by existing `test_engine.py` plus new tests:

| Case | Result |
|---|---|
| Touch below ST → reclaim → immediate entry (`ENTRY`) | Pass |
| Fast-recovery entry (3×5m window, body/close-location/volume, beyond touch low/high) | Pass |
| Breakout entry after reclaim (1m close beyond reclaim high/low) | Pass |
| Immediate cutoff: reclaim after 12:00 does not enter; becomes `WAITING_BREAKOUT` | Pass (new) |
| No touch → no watchlist entry, no order | Pass (new) |
| Risk rejection (order value limit) → `REJECTED`, no paper order, no live trade | Pass (new) |
| Risk percentage filter, daily entry lock, duplicate prevention | Pass (existing) |
| Golden `entry-immediate-01` → ENTRY/LONG/FILLED | Pass (new) |
| Entry window min 09:35 / cutoff 14:30, body/range/close-location filters | Pass (existing + existing tests) |

Rejections are explained by emitted `SKIPPED`/`REJECTED` actions with reason codes.

## I. Exit parity validation

| Case | Result |
|---|---|
| Initial stop-loss full exit at stop | Pass (existing) |
| T1 partial (50%, integer truncation, clamp) then SL→entry | Pass (existing + golden) |
| Cost stop on remaining after T1 | Pass (existing) |
| T2 final exit on remaining | Pass (existing + golden) |
| EOD exit at ≥15:10 (full and partial remaining) | Pass (existing) |
| Exit ordering: SL before T1; after T1 cost-SL before T2; EOD last | Pass (code inspection + tests) |
| Failed exit is retried, not skipped | Pass (new behaviour, Section AB) |

## J. T1 partial exit and SL-to-cost validation

- Partial quantity: `int(qty × partial_book_qty)`, minimum 1, clamped to remaining; now computed with
  `Decimal` (no float).
- `partial_done=True` set only after a successful partial exit.
- `current_sl` set to entry after T1; cost-stop exits remaining at entry.
- No duplicate partial for the same trade (stable per-trade idempotency key + persisted state).
- Remaining quantity updated in engine state and reflected in the partial paper order.

## K. Stop-loss and T2 validation

- Initial SL uses strategy stop (candle low/high ± buffer, or reclaim extreme for breakout).
- Full remaining quantity exits at SL; trade moves to `completed`.
- T2 exits remaining at entry × (1 ± 2%); no further exits after completion.
- Paper fills are at the strategy price; gap/slippage realism is not modelled (Section AC).

## L. EOD validation

- EOD threshold from config (`15:10`), applied after SL/T1/T2 checks for the same candle.
- Both full and post-T1 remaining positions exit; trade completes.
- If risk/execution rejects an EOD exit, the trade remains and the candle is retried next step
  (previously it advanced and could strand the position).

## M. Idempotency validation

| Case | Result |
|---|---|
| Same step repeated | 1 order; second step emits no entry | Pass (new `test_repeated_step_is_idempotent`) |
| Same candle repeated / duplicate signals | Entry lock + daily key prevent re-entry | Pass |
| Crash after order creation but before state save | Replay reuses existing intent/order; exactly 1 order | Pass (new `test_crash_before_state_save_is_idempotent`) |
| Repeated partial/final/EOD/stop exit | Stable per-trade exit keys return the same order | Pass (by design + tests) |
| Retry after risk/execution rejection | No order created; state not corrupted | Pass |
| Rejected exit is retried on the same candle | Trade preserved; retry succeeds after limit raised; no duplicate | Pass (new `test_rejected_exit_is_retried_and_not_lost`) |
| Restart with persisted state | No duplicate entry/exit | Pass (new restart tests) |
| Concurrent execution | DB `unique(user, idempotency_key)`, one-to-one order, `transaction.atomic` | Pass (existing) |

Keys are now:
- Entry: `st:{instance}:{instrument}:ENTRY:{trade_date}` (one per symbol per day).
- Exit: `st:{instance}:{instrument}:{INTENT_TYPE}:{REASON}:{entry_order_id}`.

## N. Restart/recovery validation

- State is persisted after each step with optimistic version (CAS); a conflict surfaces as an error
  rather than being silently dropped.
- New test: order created, state write "lost", recovery from stale state produces no duplicate order
  and reconstructs the live trade.
- New test: restart after entry preserves active trade and prevents a second entry.
- Date rollover now **preserves active trades and last-managed timestamps** instead of clearing them
  (intentional safety difference; Section AB).
- Limitation: there is no worker/process supervisor; recovery is exercised through manual steps and
  tests, not an autonomous restart loop.

## O. Paper order reconciliation

New test `test_reconciliation_state_matches_orders` runs entry → T1 partial → T2 final and asserts:
- all paper orders are `FILLED`, `mode=PAPER`;
- the live trade is removed from engine state and the instrument appears in `completed`;
- audit `st.entry` and notification `st.entry` exist.

No divergence was observed in deterministic scenarios. There is **no continuous production
reconciler**; reconciliation is test-based/manual in Phase 10. Divergences are not auto-corrected.

## P. Risk engine validation

- All ST intents pass through the central Phase 8 risk gate; no strategy-specific bypass exists.
- Validated: approved entries, order-value rejection, quantity/position/rate/instrument-type paths
  (existing risk tests), execution-mode rejection, successful exits after approval.
- On rejection: no `PaperOrder`; rejection state persisted; engine records `REJECTED` and does not
  create a live trade.
- New test confirms an order-value rejection yields zero paper orders and no live trade.

## Q. Daily loss and P&L assessment

**Assessment: not safe to implement within Phase 10; remains NOT operational.**

`RiskConfiguration.max_daily_loss` is stored/serialized but never enforced. There is no fill ledger,
trade matching, fee model, mark-to-market source, or IST day-boundary accounting. Implementing
enforcement now would require a new accounting subsystem and careful exit carve-outs (a loss limit
must never block stop/target/EOD exits). Forcing it into a parity phase would risk the validated
execution path.

Proposed architecture and required components are recorded in **ADR-0023**. Proposed phase:
multi-strategy/paper portfolio work (Phase 12) or a dedicated risk phase, before any live
discussion. No account-level loss protection is claimed.

## R. Multi-instance isolation

New test creates two instances for the same user, each with its own scenario provider and state:
two separate orders, distinct `instance_id`, independent state and entry locks. Existing Phase 8/9
ownership tests (owner-scoped lookups returning 404) continue to pass in the full suite.

## S. Configuration validation

New test asserts: default config valid; `st_period=0` invalid; unknown key invalid; wrong type
invalid; instance creation rejects invalid config. Config is JSON Schema Draft 7, server-validated.
No change was made to allow live config edits during an active trade; configuration is captured at
instance creation/update and the engine reads the current instance config.

## T. Health and failure handling

- Successful step → `OK`.
- Engine exception (e.g. missing provider) now sets health `FAIL`, writes a scrubbed audit
  `st.step_error`, and raises `StrategyError`; it no longer leaves a falsely healthy instance.
- State-persistence failure sets health `FAIL`.
- Risk rejection is an expected business outcome (`REJECTED` action), not an instance failure.
- New test verifies missing provider ⇒ `StrategyError` + health `FAIL`.

## U. Audit and notification validation

Existing and new tests cover entry (`st.entry`), exits (`st.exit`, `st.partial_exit`), skip/reject
actions, risk rejection (`risk.rejected`), paper order audit (`order.paper_executed`) and
notifications (`st.entry`, `order.paper`). Audit scrub rules are unchanged; no credentials are
logged. Audit/notification records are best-effort and do not roll back execution.

## V. Frontend validation

Inspected catalogue, instance creation/config/status/health, manual paper step, paper orders, risk
decisions, notifications and audit pages. They use real APIs and show paper-only disclaimers.
Updated the instances banner to state that manual steps run against synthetic fixture data and create
simulated paper orders. No redesign. `npm run typecheck` exit 0; `npm run build` succeeded.

## W. Cross-platform validation

- Windows: tested (backend suite, checks, frontend build).
- Linux / Docker / CI: **not run in this phase; no claim of validation.**
- ST integration has no Selenium, Chrome, systemd, shell or Windows-path dependency; no broker SDK
  import; market data is fixture/scenario only.

## X. Tests executed

Commands and actual results (Windows):

```text
backend> .venv\Scripts\python.exe manage.py test apps.strategy_st --settings=config.settings.testing
Ran 53 tests in 0.803s
OK

backend> .venv\Scripts\python.exe manage.py test --settings=config.settings.testing
Ran 354 tests in 8.359s
OK

backend> manage.py check --settings=config.settings.development
System check identified no issues (0 silenced).

backend> manage.py check --settings=config.settings.production   (ephemeral check-only secrets)
System check identified no issues (0 silenced).

backend> manage.py makemigrations --check --dry-run --settings=config.settings.testing
No changes detected

frontend> npm run typecheck   → exit 0 (tsc --noEmit)
frontend> npm run build       → vite build succeeded (71 modules)
```

Production check requires `DJANGO_SECRET_KEY`, a valid Fernet `BROKER_ENCRYPTION_KEY` and
`DJANGO_ALLOWED_HOSTS`; without them it fails closed by design. No secrets were written to disk.

## Y. Regression results

All 354 backend tests pass, including Phase 2–9 suites. No test was deleted, weakened or skipped.
No prior architecture was replaced. Frontend typecheck/build pass. No migration drift.

## Z. Known limitations

- No worker/scheduler; steps are manual (or test-driven).
- No daily P&L ledger or daily-loss enforcement (`max_daily_loss` unenforced).
- No continuous reconciliation service; no broker trade book.
- Paper fills are optimistic (no spread/slippage/gap/liquidity/fees/margin).
- No broker-side SL-LIMIT protection/verification/migration.
- In-process LocMem throttling (per-process) remains.
- Access tokens are not revoked on password change.
- DB audit exists but retention/tamper-resistance is not implemented.
- Credential encryption key is co-located with the app (external KMS recommended).
- SQLite concurrency limits; no load/concurrency testing beyond transactional tests.
- Market data is synthetic fixtures only; no real historical data.

## AA. Unverified behaviour

- Parity against real Kite candles, ticks, fills/status strings, tick sizes and margins.
- Real F&O universe and lot-size tables (inspected in Phase 9, not exercised).
- Real broker SL-M→SL-LIMIT migration, protection verification and ambiguous-exit recovery.
- Real ordering/timing/latency and multi-symbol concurrent scanning.
- Fee/tax/slippage impact on P&L.
- Linux/Docker/CI execution.
- Behaviour under a real restart (process kill) rather than test-simulated stale state.

## AB. Behavioural discrepancies

| Classification | Items |
|---|---|
| **PRESERVED** | SuperTrend (10, 3.0) on prior day; touch/reclaim/fast-recovery/immediate/breakout conditions; body/range/close-location/volume filters; entry window 09:35–14:30; immediate cutoff 12:00; risk ≤1.20%; T1 +1% 50%; T2 +2%; SL→cost after T1; EOD 15:10; one entry per symbol/day; even quantity ≥2; exit ordering |
| **ARCHITECTURALLY ADAPTED** | Broker calls → order intents + central risk + paper execution; broker margin query → configured budget × assumed leverage; JSON position file/in-memory scan state → durable instance state; Kite 5s/5-min loops → controlled manual paper step; Telegram → audit + notification services; dynamic F&O universe → configured fixture universe |
| **INTENTIONAL DIFFERENCE** | Active trades are preserved across a date rollover instead of being cleared (safety); failed exits are retried on the same candle; entry idempotency key is daily-stable; exit keys are per-trade stable; no broker SL-LIMIT resting order |
| **UNVERIFIED** | Real data/broker parity items in Section AA |
| **DEVIATION** | None identified in strategy rule math or sequencing |

Defects found and fixed in Phase 10 (all now test-covered):

1. Fast-recovery/immediate success aborted reclaim processing for remaining instruments (`return`).
2. Trade management processed 1-minute candles from the whole day, including pre-entry candles.
3. Entry timestamp used the step time, not the signal candle timestamp.
4. Entry idempotency key was timestamp-based → duplicate risk after a crash before state save.
5. Exit idempotency keys were step-time-based → retries could duplicate exits.
6. A failed exit advanced `last_managed`, so the exit was never retried.
7. Date rollover silently dropped active trades.
8. Engine exceptions left health `OK`.
9. Partial quantity used float arithmetic.

## AC. Security findings

- No new high/critical issue. No credentials, tokens or secrets were read, logged or committed.
- Audit scrub continues to cover `password/secret/token/api_key/credential/private_key`.
- Engine failure messages are internal and contain no broker credentials; no raw payloads are stored.
- Idempotency keys are scoped by `unique(user, key)` and include instance IDs; cross-user reuse is not
  possible through the API.
- Residual platform risks from earlier phases (LocMem throttle, token revocation, audit retention,
  co-located encryption key) remain unchanged and are documented, not overclaimed.
- No VAPT/security-proof claim is made.

## AD. Live trading and broker activity

Confirmed for Phase 10:

- No Zerodha connection.
- No broker authentication.
- No real broker credentials used.
- No real orders.
- No live trading.
- No real market execution.
- Live execution mode was not enabled anywhere; LIVE intents are rejected by validation/risk.
- Market data remained synthetic fixtures/scenarios only.

## AE. Phase 11 readiness assessment

The integration foundation is ready for a second paper-only plugin: the plugin contract, instance
state/health, central risk, idempotent paper execution, audit/notifications and ownership model are
working and regression-tested. ST exercises the path end-to-end.

Caveats before Index-avg integration (Phase 11, not started):

- Index-avg is tick-driven with in-memory-only state in the original; it will need a deterministic
  step/candle mapping and durable state, similar to the ST adaptation.
- No worker/scheduler exists; validation will again be manual/deterministic.
- Daily-loss/P&L, continuous reconciliation, realistic fills and broker protection remain gaps.
- Real-market parity cannot be claimed without authorized data/broker phases.

Recommendation: **proceed to Phase 11 paper-only integration when explicitly approved**, reusing the
golden/validation pattern, with the same parity-report classification and no live/broker activity.
