# Golden Fixtures — ST Daily Touch

Version: **1.0**
Introduced: Phase 10
Module: `backend/apps/strategy_st/tests/golden_datasets.py`

## Purpose

Deterministic, repeatable datasets for behavioural parity tests of the integrated
`st-daily-touch` plugin. Every dataset is explicit: timestamps, instrument, interval, indicator
input, expected signal/order/state outcomes.

## Source and honesty statement

All candles are **synthetic**, generated in code for this repository. They are **not** real market
data, not harvested from Zerodha/Kite, and not derived from the original strategy's backtest files.
They exist only to exercise deterministic rule behaviour. No claim of real-market validation is made.

## Dataset registry

| Dataset | Version | Instrument | Interval | Purpose |
|---|---|---|---|---|
| `entry-immediate-01` | 1.0 | `NSE:DEMO-EQ` | 5-minute (+ daily ST input) | Touch below SuperTrend → reclaim → immediate paper entry |
| `exit-t1-t2-01` | 1.0 | `NSE:DEMO-EQ` | 1-minute | Existing LONG trade → T1 50% partial → final T2 exit |

Each dataset carries `dataset_id`, `version`, `source`, `day`, `at`, `candles`, `daily_st`,
`config_overrides`, optional `trade_state`, and `expected` outcomes. `GOLDEN_DATASETS` maps IDs to
factories so tests can assert versioning/source presence.

## Expected outcomes

- `entry-immediate-01`: action `ENTRY`, side `LONG`, paper order status `FILLED`.
- `exit-t1-t2-01`: exit reasons `PARTIAL_T1_50PCT` then `FINAL_TARGET_2PCT`; trade removed from
  `live_trades`; instrument added to `completed`.

## Reproducibility rules

- Fixed timestamps in `Asia/Kolkata`, no `now()` dependence.
- No randomness, no network, no external files.
- Tests use the scenario market-data provider (in-memory) and the paper execution pipeline.
- Changing a dataset requires bumping its version and updating
  `docs/strategy_analysis/phase_10_validation_report.md`.

## Limitations

- Synthetic prices do not model gaps, spreads, liquidity, slippage or broker behaviour.
- SuperTrend input is supplied directly (`daily_st`) rather than computed from a long daily series;
  SuperTrend/ATR math itself is unit-tested in `test_parity.py`.
- No real F&O universe or lot-size tables are exercised.
