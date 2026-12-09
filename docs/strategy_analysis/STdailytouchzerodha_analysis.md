# STdailytouchzerodha — Technical & Trading-Logic Analysis

> Phase 7 read-only analysis. No original files were modified or executed, and no broker/market
> calls were made. This document supersedes the Phase 1 placeholder
> `daily_strategy_analysis.md` (which remains as historical scaffolding).

Repository path: `STdailytouchzerodha/` (its own git repo). Python, Kite Connect, pandas/numpy.

### Inspected scope (honest)
- **Read in full:** `scanner_FNO_reclaim_live-1min.py`, `auth.py`, `config.py`, `trading_config.py`,
  `chrome_preflight.py`, `market_scheduler/market_session_controller.py`,
  `market_scheduler/nse_holidays.py`, `check_and_store_ip.py`, `check_ip4.py`,
  `patch_scanner_changes.py`, `.gitignore`, `requirements.txt`, and 5 test files.
- **Read partially:** `order_manager.py` (~first 3,200 of 4,210 lines; the tail helper methods for SL
  verification/sync/reconciliation were not fully read — their behavior is inferred from call sites
  and the isolated tests); `backtest_FNO_reclaim_1min.py` (~first 500 of 1,152 lines).
- **Not read:** the bodies of `fno_symbols.py`, `lot_sizes.py`, the remainder of the backtests, and
  the other 7 test files. `bt_cache/` (data) was not opened.
- Nothing was executed; no network/broker calls were made.

## 1. Project structure
| File / dir | Role |
|---|---|
| `auth.py` | Selenium+TOTP Zerodha login, access-token file, single-instance lock, launches scanner via subprocess |
| `config.py` | Env-driven secrets, Telegram, Supertrend/risk/market constants |
| `trading_config.py` | `LIVE_TRADING = True` (default live mode — see risks) |
| `scanner_FNO_reclaim_live-1min.py` | **The live strategy engine** (watchlist → reclaim → breakout → trade management) |
| `order_manager.py` | Broker/paper order lifecycle, SL-LIMIT pricing, duplicate prevention, recovery |
| `fno_symbols.py`, `lot_sizes.py` | Local fallback symbols / lot-size tables |
| `market_scheduler/` | `market_session_controller.py` (systemd start/stop), `nse_holidays.py` (2026 only) |
| `chrome_preflight.py` | 09:00–09:15 browser/driver compatibility gate |
| `check_and_store_ip.py` | Selenium automation of Kite Developer Console IP whitelist (weekly limit) |
| `backtest_FNO_reclaim_1min.py` (+ "without adx filters" variant) | Offline replay of scanner logic |
| `tests/` | 12 isolated unit tests (AST extraction / fake Kite) |

Dependencies (`requirements.txt`): `kiteconnect==5.1.0`, `pandas==3.0.2`, `numpy==2.4.4`,
`selenium==4.46.0`, `PyOTP`, `python-dotenv`, `requests`, `schedule`, `openpyxl`, `pytest`-style
unittest. Secrets come from `.env` via `load_dotenv()` (`.env`, `tokens/`, runtime state are
gitignored and were **not present** on disk during analysis).

## 2. Trading strategy (from source)
### Universe & selection
- `load_fno_symbols()` builds the **F&O stock universe** by intersecting Kite `NFO` futures names
  with NSE `EQ` tradingsymbols (≈180–220 names); falls back to local `fno_symbols.py`. (The scanner
  docstring still says "Nifty 500"; `main()` calls `load_fno_symbols()`.)
- No per-stock fundamental filter; eligibility is "F&O stock with a valid previous daily Supertrend".

### Daily Supertrend (fixed per day)
- `calculate_atr()`: Wilder ATR, `period=ST_PERIOD=10` (`alpha = 1/period`, seeded at bar `period-1`).
- `compute_supertrend(df, 10, 3.0)` (`config.ST_MULTIPLIER=3.0`): standard final-band carry-forward
  and direction flip (dir `1` = uptrend, `-1` = downtrend).
- `previous_completed_daily_st_uncached()` uses only daily candles strictly before today; cached per
  trading date in `daily_st_cache` (`st_val`, `st_dir`, `source_date`, `prev_close`, bands).

### Watchlist (touch) — 09:30–14:30, master scan every 5 min
`check_master_symbol()`: for each newly completed **5-minute** candle in the watchlist window:
- LONG arm: `st_dir == -1 and low <= st_val`
- SHORT arm: `st_dir == 1 and high >= st_val`
Skips symbols already `waiting_reclaim`, `waiting_breakout`, `live_trades`, or completed today.

### Entry paths (all after a touch; entry window starts 09:35, cutoff 14:30)
1. **Fast recovery** (`try_fast_recovery_entry`) — first `≤3` 5-min candles after touch:
   body `≥0.60`, volume `≥1.5×` avg previous 5 candles, optional prev high/low break, close beyond
   daily ST, close-location `≥0.75` (LONG) / `≤0.25` (SHORT). SL from candle extreme ±`0.25%`.
2. **Quality reclaim** (`process_waiting_reclaim`) on completed 5-min candle:
   body `≥0.65`, range `0.50%–1.00%`, close beyond daily ST, close-location `≥0.70`/`≤0.30`.
   Then either:
   - **Immediate reclaim** (`try_immediate_reclaim_entry`, until 12:00): body `≥0.70`,
     close-loc `≥0.75`/`≤0.25`, volume `≥1.2×` avg prev 5 → enter at reclaim close; or
   - move to `waiting_breakout`.
3. **Breakout** (`process_waiting_breakout`) on completed **1-minute** candles strictly after the
   reclaim candle closes: body `≥0.50`, volume `≥1.2×` avg previous **25** 1-min bars, close beyond
   `reclaim_high` (LONG) / `reclaim_low` (SHORT). Pre-entry invalidation if 1-min low `< eff_sl`
   (LONG) / high `> eff_sl` (SHORT).

### Stop-loss, targets, sizing
- `eff_sl` (LONG) = reclaim/recovery candle low × `(1 − SL_BUFFER_PCT/100)` with `SL_BUFFER_PCT=0.25`;
  SHORT = high × `(1 + 0.25%)`.
- `risk_pct = |entry − eff_sl| / entry × 100`; rejected if `> MAX_RISK_PCT = 1.20`.
- **Targets:** T1 = entry × `(1 ± 1.00%)` (`PARTIAL_BOOK_PCT`); book **50%** (`PARTIAL_BOOK_QTY`),
  move SL to entry; T2 = entry × `(1 ± 2.00%)` (`FINAL_TARGET_PCT`); else EOD exit `15:10`.
- **Sizing:** live uses broker MIS **margin** via `kite.order_margins`, budget
  `SIZING_CAPITAL_PER_TRADE = ₹10,000`, quantity must be a **positive even integer**, with monotonic
  margin checks and refreshed final/next-quantity validation; any invalid/over-budget response skips
  the trade. Backtest uses `CAPITAL_PER_TRADE=50,000 × MIS_LEVERAGE=5` (different model — parity note).

### Order mechanics (`order_manager.py`)
- Entry: `MARKET`, product `MIS`, `market_protection=-1`.
- Protective stop: **SL-LIMIT** (`order_type=SL`) for full quantity.
  `_calculate_sl_limit_prices_decimal()` is the single source of truth: LONG trigger = floor(SL/tick),
  limit = floor(SL×(1−cushion)/tick); SHORT trigger = ceil(SL/tick), limit = ceil(SL×(1+cushion)/tick);
  cushion `SL_LIMIT_PRICE_CUSHION_PCT=0.001`; invariant checks (limit beyond trigger, tick multiples).
- T1 exit: `MARKET` for 50%; then `modify_order` SL-LIMIT down to entry.
- Final: `MARKET` remaining; cancel/ignore SL (broker SL may have fired → `BROKER_SL_HIT`).
- Restart: `restore_tool_order` recovers SL order id, converts SL-M → SL-LIMIT, recreates if missing;
  unverifiable protection → `CRITICAL_UNPROTECTED_POSITION`.

## 3. Trade lifecycle
signal/touch → reclaim → (immediate entry | breakout) → risk filter → margin sizing → `place_entry_order`
→ wait `COMPLETE` → place SL-LIMIT → T1 partial + SL→entry → T2 or EOD → P&L from actual broker fills →
persist. Broker SL hits are detected first each cycle (`check_sl_filled`).

## 4. Market data
Kite `historical_data` (daily: 365-day lookback; 5-min: 7 days; 1-min: 2 days), instrument masters
(`NSE`, `NFO`), live values via `order_margins`/`positions`. No websocket in this strategy. Timeframe
split: **daily** ST, **5-min** touch/reclaim/indicators, **1-min** breakout/exit monitoring. Candles
deduplicated, tz-normalized to Asia/Kolkata, sorted; API gap `0.25s`, 3 retries with backoff.

## 5. Broker dependencies
`kiteconnect`: `profile`, `instruments`, `historical_data`, `order_margins`, `place_order`,
`modify_order`, `cancel_order`, `orders`, `positions`; constants for MIS/SL/MARKET; tick sizes from
instrument master. Auth: Selenium login + TOTP → request_token → access token file.

## 6. State & recovery
- In-memory: `waiting_reclaim`, `waiting_breakout`, `live_trades`, `completed_symbols_today`,
  `daily_st_cache`, `last_master_processed_5m`, `daily_trade_log`.
- Persistent: `tool_positions_today.json` (atomic replace; per-day guard), `daily_entry_lock.sqlite3`
  (PK `trading_date+symbol`, statuses RESERVED/FILLED/ENTRY_UNCERTAIN; release only on verified zero
  fill of a rejected/cancelled order), `broker_duplicate_today.json` (pre-existing broker activity).
- Restart restores positions + OrderManager, verifies broker protection, migrates SL-M→SL-LIMIT.
  Ambiguous exits/entries are never retried; `pos()` reconciliation gates retries.

## 7. Operational behaviour
Single-instance lock (`msvcrt` Windows / `fcntl` Linux). `auth.py` launches the scanner as a child
process. Scanner loop: 5-min master scan, **5-second** fast state scan, EOD exit 15:10, EOD summary
15:15, auto-shutdown 15:20 when flat. `market_session_controller.py` starts/stops
`st-trader.service` via `sudo -n systemctl` (Linux, dry-run by default) 09:15–15:20, using
`nse_holidays.py` (2026 only; unknown year fails closed). Telegram notifications throughout.

## 8. Strategy-specific logic notes
- Entry indicators (SMA20/EMA13/VWAP/RSI/NIFTY EMA20) are **logging only**, not filters.
- `RR_RATIO`/`TRAIL_STEP_PCT` in config appear unused by the live scanner (targets are % based).
- `get_lot_size()` returns `1`; sizing is margin-based, not lot-based.
- Backtest variant contains **post-entry accuracy filters** (ADX, time-since-touch, LONG-only fast
  recovery) that are **not** present in the live scanner — a parity hazard (see comparison).
- EOD exit differs: live `15:10`, backtest `15:15`.

## 9. Cross-platform findings
Linux-oriented: `/snap/bin/chromium`, `/tmp/...` profiles, `systemd`+`sudo`, `fcntl` path.
`auth.py` has a Windows `msvcrt` lock branch, so the core lock is portable, but login/browser/IP
automation and service control are Linux-specific. Scanner logic itself is portable Python +
kiteconnect + pandas.

## 10. Security observations (no secrets present on disk)
- Secrets are env-driven (`config.py` reads env; `.env` gitignored, absent during analysis).
- Access token would be stored **plaintext JSON** at `tokens/access_token.json` (gitignored); currently
  absent.
- Selenium automates interactive broker login and **Kite Developer Console IP-whitelist editing**
  (privileged; weekly limit). Hardcoded `VERIFIED_STATIC_IPV4` (infrastructure identifier, not a secret).
- `patch_scanner_changes.py` rewrites a source file (`scanner_nifty500_reclaim_live.py`, a stale name) —
  do not run.
- `trading_config.LIVE_TRADING = True` — the project defaults to **live** trading.

## 11. Tests inspected (reference invariants)
`tests/test_sl_limit_pricing_isolated.py` (Decimal tick/cushion, all SL paths consistent),
`test_margin_sizing_isolated.py` (even qty, fail-closed, refreshed final), plus quantity validator,
fill parser, daily lock, critical protection, exit PnL, chrome preflight. These are excellent parity
fixtures for integration.
