# ST Daily Touch — Behavioural Parity Report

Reference: `STdailytouchzerodha/` (live scanner + order_manager), read-only. The live scanner is the
authoritative behaviour; backtest-only filters are **not** adopted.

Classification: PRESERVED · ARCHITECTURALLY ADAPTED · INTENTIONAL DIFFERENCE · UNVERIFIED · DEVIATION.

## Summary
Core signal/indicator/stop/target/sequencing rules are PRESERVED and covered by parity tests.
Execution, state persistence, instrument universe, sizing and broker-SL mechanics are
ARCHITECTURALLY ADAPTED or INTENTIONAL DIFFERENCES due to the paper-only platform. **No DEVIATION in
core rule math was introduced.** Several areas are UNVERIFIED against real broker/market behaviour.

## Preserved (parity-tested)
| Behaviour | Evidence |
|---|---|
| Wilder ATR (period 10, alpha 1/period, seed at period-1) | `parity.calculate_atr`, `test_parity` |
| SuperTrend band/direction logic (10, 3.0) | `parity.compute_supertrend`, direction tests |
| Candle body %, range %, close location % | `parity.*`, unit tests |
| Average previous volume lookback | `parity.avg_previous_volume` |
| Touch: dir -1 & low≤ST (LONG); dir 1 & high≥ST (SHORT) | `engine.scan_watchlist` |
| Reclaim: body≥0.65, range 0.50–1.00%, close beyond ST, close-loc≥0.70/≤0.30 | `engine.process_reclaim` |
| Immediate reclaim: body≥0.70, close-loc≥0.75/≤0.25, vol≥1.2×, ≤12:00 | `engine._try_immediate_entry` |
| Fast recovery: ≤3 candles, body≥0.60, close-loc≥0.75/≤0.25, vol≥1.5×, prior extreme break | `engine._try_fast_recovery` |
| Breakout: 1-min close beyond reclaim extreme, body≥0.50, vol≥1.2× prev 25 | `engine.process_breakout` |
| Pre-entry invalidation on SL breach | `engine.process_breakout` |
| Stop from candle extreme ±0.25% | `parity.stop_from_candle` |
| Risk% ≤ 1.20 filter | `engine._open_trade` |
| Targets +1% / +2%, 50% partial, SL→cost | `parity.entry_targets`, `engine.manage_trades` |
| Initial SL / cost SL / target-2 / EOD 15:10 ordering | `engine.manage_trades` |
| Entry windows (09:35–14:30) and watchlist (09:30–14:30) | exceptions in `engine.*` |
| Daily entry lock (one attempt/symbol/day) | `state.entry_locks` |
| SL-LIMIT tick pricing (Decimal + cushion) | `parity.sl_limit_prices` (original expected values) |

## Architecturally adapted
- **Instrument universe**: configured list/fixtures instead of the live F&O universe derived from
  Kite instruments. (F&O symbol/lot tables were inspected; platform uses fixture instruments.)
- **Sizing**: original queries broker `order_margins`. Paper uses a deterministic
  `margin_budget × assumed_leverage / price`, even quantity, fail-closed. Approximation.
- **Execution**: strategy emits intents; `apps.execution` performs validation/entitlement/risk/
  idempotency/paper fill. Original called OrderManager/Kite directly.
- **State**: platform instance state (optimistic version) + DB idempotency replace the JSON position
  file and SQLite daily-entry lock as authoritative.
- **Scheduling**: original 5-min master + 5-s fast loop; platform uses a controlled manual paper
  step (no worker). Same candle-processing logic per step.
- **Notifications/audit**: platform services replace direct Telegram.

## Intentional differences
- **Paper-only**: no live broker, no real orders, no real market data.
- **No broker SL-LIMIT resting order / protection verification**: paper models strategy SL and exits
  via paper orders. The original's broker SL verification, SL-M→SL-LIMIT migration, ambiguous-exit
  reconciliation and critical-protection state machine cannot be reproduced without a real broker.
  The strategy-level SL/target sequencing is preserved.
- **No Selenium/TOTP login, IP-whitelist automation, systemd**: replaced by platform abstractions.

## Unverified
- Parity against real Kite fills/status strings, real daily/5m/1m candles, tick sizes and margins.
- Exact behaviour of the live F&O universe and lot sizing (tables inspected, not exercised).
- Original critical-protection/ambiguous-exit recovery semantics under a real broker (not
  reproducible in paper).
- Backtest accuracy filters (ADX/time/LONG-only) are **not** in the live scanner and were excluded.

## Deviations
None in core rule math. The adapted sizing model, instrument universe, paper SL mechanics and manual
stepping are documented architectural adaptations, not silent trading-rule changes.

## Parity test coverage (`apps/strategy_st/tests/`)
- `test_parity.py`: SL-LIMIT expected examples (LONG/SHORT, multiple ticks, zero cushion), targets,
  risk, quality helpers, margin sizing, ATR/ST direction.
- `test_engine.py`: touch→immediate entry, fast-recovery entry, breakout entry, partial→target-2,
  stop-loss exit, EOD exit (all emitting paper orders/state transitions).
- `test_plugin.py`: registration, metadata, config schema validation.
- `test_api.py`: step/snapshot, running-instance requirement, ownership (IDOR), auth.

## Explicitly not claimed
Full broker-level parity, live execution parity, or real market-data parity. Those require the
future real-market/real-broker phases and a dedicated validation.

## Phase 10 addendum (behavioural validation)

Phase 10 added deterministic golden datasets (`golden_fixtures.md`) and validation tests
(`test_golden.py`, `test_validation.py`). Inspection found and fixed defects that affected parity
and safety:

- Reclaim processing aborted remaining instruments after a fast-recovery/immediate entry.
- Trade management processed pre-entry 1-minute candles from the whole day.
- Entry timestamp used step time instead of the signal candle timestamp.
- Entry idempotency key was timestamp-based (duplicate risk after crash before state save); now
  daily-stable per symbol.
- Exit idempotency keys were step-time-based; now per-trade stable.
- A failed exit advanced `last_managed`, preventing retry; now the same candle is retried.
- Date rollover dropped active trades; now preserved (intentional safety difference).
- Engine exceptions left health `OK`; now health `FAIL` + scrubbed audit + `StrategyError`.
- Partial quantity used float; now `Decimal`.

Validated: full entry/exit lifecycle, T1/SL-to-cost/T2/EOD, repeated steps, crash-before-state-save
recovery, restart, reconciliation, risk rejection, config boundaries, health failure, multi-instance
isolation, audit/notifications. Full report: `phase_10_validation_report.md`.

No new deviation in rule math was found. Real-data, real-broker, margin, SL-LIMIT protection and
Linux/Docker/CI items remain unverified. Daily-loss enforcement remains unimplemented (ADR-0023).
