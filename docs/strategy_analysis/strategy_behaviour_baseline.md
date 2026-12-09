# Strategy Behaviour Baseline (Parity Requirements)

This baseline defines what must **not** change when the strategies are integrated. It is derived
only from the source code inspected in Phase 7. Any future deviation requires an explicit change
report and parity tests.

## A. STdailytouchzerodha — baseline

### Inputs / configuration
- `ST_PERIOD=10`, `ST_MULTIPLIER=3.0`; `SL_BUFFER_PCT=0.25`; `SL_LIMIT_PRICE_CUSHION_PCT=0.001`.
- `MASTER_SCAN_START=09:30`, `NO_NEW_WATCHLIST_AFTER=14:30`, `MIN_ENTRY_TIME=09:35`,
  `ENTRY_CUTOFF_TIME=14:30`, `EOD_EXIT_TIME=15:10`, `AUTO_SHUTDOWN_TIME=15:20`.
- Reclaim: `MIN_RECLAIM_BODY_PCT=0.65`, `MIN_RECLAIM_RANGE_PCT=0.50`, `MAX_RECLAIM_RANGE_PCT=1.00`,
  `RECLAIM_CLOSE_LOCATION=0.70`.
- Breakout: `BREAKOUT_BODY_PCT=0.50`, `BREAKOUT_VOLUME_FACTOR=1.20`,
  `BREAKOUT_VOLUME_LOOKBACK=5`, `BREAKOUT_VOLUME_LOOKBACK_1MIN=25`.
- Immediate reclaim: enabled, `1.20` vol, `0.70` body, `0.75` close-loc, until `12:00`.
- Fast recovery: enabled, `≤3` candles, `0.60` body, `0.75` close-loc, `1.50` vol, prev-extreme break.
- Risk: `MAX_RISK_PCT=1.20`; targets `+1%` (50%) then `+2%`; `SIZING_CAPITAL_PER_TRADE=10000`.

### Critical invariants
1. **Daily ST** uses Wilder ATR (`alpha=1/period`, seed at `period-1`) and the standard SuperTrend
   final-band carry-forward; only **completed prior-day** candles; fixed for the whole day.
2. Touch: LONG iff `st_dir==-1 and 5m_low <= st_val`; SHORT iff `st_dir==1 and 5m_high >= st_val`
   (completed 5-min candles only, window 09:30–14:30).
3. **Reclaim** requires all of: body ≥0.65, 0.50 ≤ range% ≤ 1.00, close beyond daily ST,
   close-loc ≥0.70 (LONG)/≤0.30 (SHORT).
4. **Immediate reclaim** entry at reclaim close only if body ≥0.70, close-loc ≥0.75/≤0.25,
   volume ≥1.2× avg previous 5, time ≤12:00.
5. **Fast recovery** only within 3 candles after touch, body ≥0.60, close-loc ≥0.75/≤0.25,
   volume ≥1.5× avg previous 5, close beyond daily ST, prior high/low break (LONG c>prev_high;
   SHORT c<prev_low).
6. **Breakout** uses closed 1-min candles starting after the reclaim candle's close; body ≥0.50,
   volume ≥1.2× avg previous 25 1-min bars, close beyond reclaim extreme. Pre-entry invalidation on
   SL breach. (High/low penetration alone is insufficient.)
7. `eff_sl` = candle low ×(1−0.0025) LONG / high ×(1+0.0025) SHORT; reject if risk% > 1.20.
8. **Targets/exit order:** T1 +1% → exit 50% → SL to entry; T2 +2% → exit remaining; else EOD 15:10.
9. **SL-LIMIT pricing** is authoritative and exact:
   LONG trigger=floor(SL/tick), limit=floor(SL×0.999/tick);
   SHORT trigger=ceil(SL/tick), limit=ceil(SL×1.001/tick); all tick-multiple invariants enforced.
10. **Order sequence:** MARKET entry → wait COMPLETE → SL-LIMIT full qty → partial MARKET → modify SL
    → final MARKET → cancel/observe SL. Broker SL hit is detected before management.
11. **Sizing:** broker MIS margin ≤ ₹10,000; positive **even** integer quantity; fail-closed on
    invalid/inconsistent/over-budget margin; refreshed final and next-quantity validation.
12. **Duplicate prevention:** one daily entry attempt per symbol/IST date (SQLite PK), tool-owned
    position block, broker-duplicate check, TGT1 one-shot, ambiguous exit/entry never auto-retried.
13. **Critical protection:** unverified broker SL → block trailing/target management; at most one
    emergency flatten; state persists across restart.
14. **P&L** uses actual broker fills/quantities per leg, not requested targets (live).

### Ambiguities / parity hazards
- Backtest variant adds **accuracy filters** (ADX, max minutes after touch, LONG-only fast recovery,
  distance filter) that are **absent from the live scanner**. Live is authoritative; reconcile before
  trusting backtests.
- EOD exit time differs live `15:10` vs backtest `15:15`.
- Paper/backtest sizing (`₹50k × 5`) differs from live margin sizing (`₹10k`).
- `RR_RATIO`, `TRAIL_STEP_PCT` appear unused.
- Entry indicators (SMA/EMA/VWAP/RSI/NIFTY) are logging-only.

### Parity fixtures
Reuse/extend original isolated tests: `test_sl_limit_pricing_isolated.py`,
`test_margin_sizing_isolated.py`, `test_quantity_validator_isolated.py`,
`test_fill_quantity_parser_isolated.py`, `test_daily_entry_lock_isolated.py`,
`test_confirmed_fill_state_isolated.py`, `test_exit_trade_actual_fills_isolated.py`,
`test_pnl_alert_calculations_isolated.py`, `test_scanner_critical_protection_isolated.py`,
`test_order_manager_quantity_isolated.py`, `test_sl_limit_pricing_isolated.py`,
`test_chrome_preflight_*`. Add golden-candle tests for ST/touch/reclaim/breakout.

## B. Index-avg — baseline

### Inputs / configuration
- `STRIKE_STEP=50`, `ENTRY_CAP_MULTIPLIER=1.05`, `LOTS_PER_ENTRY=1`, `MAX_ATTEMPTS_PER_SIDE=2`,
  `SIMULTANEOUS_WINDOW_MS=500`, `INITIAL_SL_POINTS=25`, `T1_POINTS=25`,
  `TRAIL_START_POINTS=45`, `TRAIL_STEP_POINTS=20`, `ENTRY_START=09:16`, `ENTRY_CUTOFF=15:15`,
  `FORCE_EXIT=15:35`, `ORDER_TIMEOUT=8s`, `MAX_REPRICES=3`, `REPRICE_INTERVAL=1s`.

### Critical invariants
1. Strike = previous-session NIFTY spot close **rounded up** to nearest 50.
2. Nearest expiry `>= today`; exactly one CE and one PE at the strike.
3. Both selected contracts must have a valid **previous-session daily candle**, else skip the day.
4. Reference = `(max(CE_high, PE_high) + min(CE_low, PE_low)) / 2`.
5. Signal = opening tick or upward cross `prev < reference <= price` per side, only within
   09:16–15:15; blocked by active/pending/t1_hit/simultaneous; max 2 attempts per side.
6. Simultaneous CE+PE signals within 500 ms → **skip the day**.
7. Entry requires fresh best ask; reject if `ask > reference × 1.05`; LIMIT at ask, tick-rounded;
   reprice ≤3 times; 8 s completion timeout; cancel unfilled.
8. Initial SL = entry − 25 points; protective SL-LIMIT sell (trigger tick-rounded,
   limit = max(tick, trigger − 2 ticks)).
9. T1 at +25 points → SL to entry, `t1_hit_today=True`, no further entries.
10. Trailing: gain≥45 → SL entry+20; each +20 points of gain raises SL by +20.
11. Forced exit at 15:35 (cancel SL then market sell); emergency market exit on SL failure.
12. Long-only CE/PE buys; one active position; `quantity = lot_size × 1`.

### Ambiguities / parity hazards
- No persistence/recovery; restart loses open positions (integration must add safe recovery, but
  that is a behavior extension requiring explicit approval, not a silent change).
- Fixed-point SL/targets on **premium** are instrument-specific; lot/tick from instrument master.
- Paper fill simulation is simplistic.
- No dedicated tests; parity needs new fixtures (signal window, reference, trailing ladder,
  forced-exit time, simultaneous skip).

### Parity fixtures to create
Deterministic synthetic day: prior-session spot/option candles → strike/reference; tick sequences for
opening/cross/simultaneous; ask-cap rejection; SL/trail ladder progression; forced-exit at 15:35.

---

## C. Phase 9 source-verification addendum (ST strategy)

The previously unread `order_manager.py` tail, `fno_symbols.py`, `lot_sizes.py`, and the critical
protection / exit-fill tests were inspected (read-only). Findings **confirm** the baseline rather
than revise it:
- **SL protection verification** (order_manager tail): an active SL is accepted only when status is
  live, order type is `SL`, transaction side matches the protective exit, quantity matches, and
  limit/trigger match within half a tick. A `COMPLETE` SL is never treated as protection and never
  blindly replaced (reconciliation required).
- **SL migration**: missing SL → place SL-LIMIT; SL-M → modify to SL-LIMIT; terminal SL → replace;
  already-correct SL → verify; failures mark `CRITICAL_UNPROTECTED_POSITION`.
- **Exit handling**: broker fill quantity/price are authoritative for P&L; T1 completion is
  permanent even if post-T1 SL modification fails; ambiguous exits block new exits.
- **Critical protection**: one-shot emergency flatten, no retries, alert/persist once.
- **Universe/lot tables**: static F&O symbol and lot-size lists exist; live universe is derived from
  Kite instruments.
These are **paper-inapplicable** (no broker SL resting order in paper) and are recorded as
intentional differences in `ST_integration_parity_report.md`. No core trading-rule correction was
needed.

---

## D. Phase 11 source-verification addendum (Index-avg)

The full 928-line `Index-avg/ignite_zerodha.py` was read-only inspected. Findings confirm the
Section B baseline with these clarifications:

- Entry/signal decisions use **local receipt time** (`time.time()`), not exchange timestamps; the
  platform replay uses normalized event timestamps (documented adaptation).
- In original **paper mode**, `place_stop_loss_sell` returns a synthetic order and
  `order_history` reports `COMPLETE` with `filled_quantity=0`, so `_check_stop_order_filled` never
  finalizes an SL. Paper mode therefore only exits via 15:35 forced exit/emergency unless the
  process is restarted. Phase 11 implements the **intended** SL/trailing trigger on ticks and
  records this as an intentional correction of a paper artifact, not a live-rule change.
- No persistence or restart recovery; date change stops the process. Phase 11 adds durable state and
  flattens on date rollover as a safety extension.
- No cancellation/modification is needed for paper parity: original paper mode fills the first
  LIMIT attempt immediately; live-only repricing/timeout/cancel is not reproduced.
- No original tests exist; Phase 11 parity is synthetic-fixture based only.

See `index_avg_integration.md`, `index_avg_parity_report.md` and
`docs/architecture/tick_processing.md`.
