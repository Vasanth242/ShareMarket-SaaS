# Index-avg — Technical & Trading-Logic Analysis

> Phase 7 read-only analysis. No original files modified or executed; no broker/market calls made.
> Supersedes the Phase 1 placeholder `index_strategy_analysis.md`.

Repository path: `Index-avg/` (single file `ignite_zerodha.py`, 928 lines; its own git repo).

## 1. Project structure
`Index-avg/ignite_zerodha.py` is a self-contained single-file intraday **NIFTY 50 index-options**
strategy. Dependencies: `kiteconnect` (KiteConnect + KiteTicker), `python-dotenv`, `requests`.
Config via `.env`: `KITE_API_KEY`, `KITE_ACCESS_TOKEN`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`,
`PAPER_TRADING` (default `true`). Logs to `ignite.log`.

## 2. Trading strategy (from source)
### Instrument selection (`prepare_day`)
1. `_find_spot_token()`: NIFTY 50 index token from NSE instruments (segment `INDICES`).
2. `_previous_session_spot_close()`: latest completed daily NIFTY candle strictly before today
   (20-day window).
3. `strike = round_up_strike(spot_close)` = spot close **rounded UP** to nearest `STRIKE_STEP=50`.
4. `_select_contracts()`: from NFO, NIFTY CE/PE at exactly that strike with expiry `>= today`;
   choose **nearest expiry**; require exactly one CE and one PE.
5. `_previous_day_option_range()`: each selected contract must have a valid **previous-session daily
   candle**, else **skip the whole day** (never substitutes an older expiry).
6. **Reference price** = `(max(CE_high, PE_high) + min(CE_low, PE_low)) / 2`.

### Signal generation (WebSocket ticks, MODE_FULL)
`on_ticks()` per side (CE/PE):
- Track last price; while `price < reference`, mark `below_reference[side]=True`.
- Entry window `ENTRY_START_TIME=09:16` … `ENTRY_CUTOFF_TIME=15:15`.
- Blocked if: active position, entry pending, `t1_hit_today`, `simultaneous_skip`, or
  `attempts[side] >= MAX_ATTEMPTS_PER_SIDE=2`.
- Signal when **opening** (first tick ever for that side) or **cross** (`prev < reference <= price`
  with `below_reference`).
- Signals buffered; `_decide_signals()` fires after `SIMULTANEOUS_WINDOW_MS=500`:
  - If both CE and PE signal → **skip the day** (`simultaneous_skip=True`).
  - Else take the single side; require a fresh best **ask** (market depth), reject if `ask > cap`
    where `cap = reference × ENTRY_CAP_MULTIPLIER (1.05)`.

### Entry (`_enter_position`)
- Quantity = `lot_size × LOTS_PER_ENTRY (1)`.
- LIMIT BUY at ask (tick-rounded); up to `MAX_REPRICES=3` with `REPRICE_INTERVAL_SECONDS=1.0`,
  re-quoting and re-checking the cap each attempt.
- Poll `order_history` up to `ORDER_TIMEOUT_SECONDS=8`; on `COMPLETE` require
  `filled_qty == qty` and positive average price else flag manual reconciliation; on
  `REJECTED/CANCELLED` retry within attempt budget; cancel unfilled.
- Paper mode synthesizes fills at the limit price.

### Stop-loss & management
- Initial SL = `entry_price − INITIAL_SL_POINTS (25)` (fixed points, not ATR/%).
- Protective **SL-LIMIT** sell: trigger tick-rounded; limit = `max(tick, trigger − 2×tick)`.
- `monitor_position()` thread (0.5 s):
  - **Force exit** at `FORCE_EXIT_TIME=15:35` (cancel SL, market sell).
  - **T1**: gain `≥ T1_POINTS (25)` → set `t1_hit`, move SL to entry, **no more entries today**.
  - **Trailing**: gain `≥ TRAIL_START_POINTS (45)` → SL = entry + 20; then +20 per additional
    `TRAIL_STEP_POINTS (20)` milestone (45→E+20, 65→E+40, 85→E+60 …).
  - Detect SL fill via `order_history`; on complete → finalize exit; on rejected/cancelled → alert.
- SL placement failure → `_emergency_exit` market sell and alert.

### Exits
Trailing stop fill, forced exit 15:35, emergency exit. P&L = `(exit − entry) × quantity` (options
long only; CE/PE both bought).

## 3. State & recovery
- `DayState`/`Position` dataclasses fully **in-memory**; no persistence, no restart recovery, no
  broker reconciliation after crash. Date change breaks the loop → operator must restart.
- Single active position, at most 2 attempts per side, `t1_hit` ends entries for the day.
- No duplicate-order lock beyond in-memory flags; no persisted daily reservation.

## 4. Market data
Kite `historical_data` (daily, previous session), `instruments` (NFO/NSE), `quote` (depth/ask),
`ltp`, and `KiteTicker` websocket ticks (MODE_FULL) for live signal + LTP. Timezone `Asia/Kolkata`
via `zoneinfo`.

## 5. Broker dependencies
`KiteConnect`: instruments, historical_data, quote, ltp, place_order (LIMIT buy, SL sell, MARKET
exit), modify_order, cancel_order, order_history. `KiteTicker` for streaming. Product `MIS`; order
tags `IGNITE`/`IGNITE_EXIT`/`IGNITE_EMERGENCY`. Auth via pre-issued `KITE_ACCESS_TOKEN` from env.

## 6. Operational behaviour
One process: `prepare_day()` once, position-monitor thread, `KiteTicker` (threaded) callbacks,
1-second loop detecting date change. Telegram non-blocking notifications in a daemon thread. Paper
mode default; logs to `ignite.log`.

## 7. Strategy-specific assumptions
- Long-only buying of CE or PE; no selling/hedging.
- Fixed-point SL/target (options premium points), not percent or ATR.
- Strike derived from **previous session** spot close, not live spot.
- Reference is a midpoint of prior-day option ranges (not the spot).
- One trade per day; both-sides simultaneity skips the day.
- Requires previous-session candles for the current-expiry contracts.

## 8. Cross-platform findings
Pure Python; portable (no OS-specific paths, no shell, no systemd). Requires network/websocket and a
valid access token.

## 9. Security observations (no secrets present on disk)
- Secrets env-only; **no token file** (unlike the other strategy) — long-lived `KITE_ACCESS_TOKEN`
  in environment.
- Paper default (`PAPER_TRADING=true`); enabling live relies on env, with a warning only.
- No persisted tokens/state; nothing sensitive on disk observed.
- Telegram token env-driven; not logged.

## 10. Tests inspected
No dedicated test suite in `Index-avg/` (single-file script). Parity must be established with new
deterministic fixtures (see baseline document).

## 11. Phase 11 integration

Implemented as the paper-only `index-avg` plugin with deterministic tick replay. See
`index_avg_integration.md`, `index_avg_parity_report.md`, `index_tick_fixtures.md` and
`docs/architecture/tick_processing.md`. Original file unchanged and not executed.
