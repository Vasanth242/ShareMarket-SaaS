# Index-avg Tick Fixtures

Version: **1.0** · Introduced: Phase 11
Code: `backend/apps/strategy_index/tests/golden_datasets.py` and `factories.py`

## Honesty statement

All ticks/candles/quotes are **synthetic**. They are not real market data and were not obtained from
Zerodha/Kite or the original strategy. No live-market validation is claimed.

## Dataset registry

| Dataset | Version | Purpose | Expected |
|---|---|---|---|
| `index-opening-entry-01` | 1.0 | First CE tick at/above reference | `ENTRY`, CE, price 175 |
| `index-simultaneous-skip-01` | 1.0 | CE and PE signals in the same 500 ms window | `SIMULTANEOUS_SKIP`, no position |
| `index-trailing-exit-01` | 1.0 | Entry → T1 → trail levels → stop exit | `TRAILING_STOP` exit at 215, `t1_hit` |
| `index-missing-option-day-01` | 1.0 | Selected PE has no previous-session candle | `DAY_SKIPPED`, not prepared |

Each dataset carries `dataset_id`, `version`, `source`, explicit events, batch clock and expected
outcome. Tests assert all fields are present and versioned.

## Synthetic instrument data

- Spot: `NSE:NIFTY 50`; previous session 2026-11-27, daily candle 23980–24050 (close 24015).
- Strike: 24050; expiry: 2026-12-24; CE range 150–210; PE range 130–190.
- Reference: 170; entry cap 178.5; CE quote 175, PE quote 165 (ask +0.05).
- Lot size 50, tick size 0.05.

## Reproducibility

Fixed IST timestamps, no randomness/network, synthetic provider only. Tests run through the same
order-intent/risk/paper-execution path as production paper use. Changing a dataset requires a version
bump and an update to the parity report.
