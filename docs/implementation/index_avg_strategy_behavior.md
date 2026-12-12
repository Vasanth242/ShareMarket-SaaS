# Index-avg original strategy behavior

Source: `D:\Projects\Index-avg` (`main.py`, `papertrader/engine.py`, README).
The `ignite_zerodha.py` file in the same folder is **not** the entry point and is not imported by `main.py`; it is a separate NIFTY strike/reference strategy. Do not use it as the behavior specification for this integration.

## Market and instruments

- Underlying market data comes from KiteTicker spot index tokens for each enabled index in `config.json["indices"]` (`main.py:95-111`).
- Supported examples from README: NIFTY 50, BANKNIFTY, SENSEX. The engine is per-index and can run multiple independently.
- Instrument master is downloaded at startup (`main.py:82-83`); cached to `runtime.instrument_cache_file`.
- Contracts are selected from the current instrument master by:
  - exchange = `cfg["option_exchange"]`;
  - name = `cfg["underlying_name"]`;
  - instrument_type = CE/PE;
  - expiry date >= current date;
  - nearest expiry among candidates;
  - strike nearest to the spot price at signal time;
  - exact tie chooses the higher strike (`engine.py:73-92`).
- Lot size and tick size come from the selected contract; quantity is `lots_per_trade * lot_size` (`engine.py:249-253`).
- One position per index; no simultaneous CE and PE for the same index (`README.md`).

## Timeframe and indicator

- Spot candles are 5-minute OHLC buckets assembled from exchange-timestamped ticks (`main.py:196-231`).
- Supertrend: period 10, multiplier 3 (`papertrader/indicators.py`; config defaults in README).
- ATR uses Wilder-style exponential smoothing.
- First partial 5-minute bucket after connect/reconnect is discarded (`main.py:148-164`, `:196-208`).
- Incomplete candles are not processed; only a later bucket completing the previous candle triggers `process_bar` (`main.py:218-231`).

## Setup identification (`engine.py:134-211`)

For an enabled, feed-healthy engine with enough bars:

1. Add Supertrend/ATR/direction to the candle frame.
2. Skip if the candle key equals the last processed key.
3. If a position exists, run spot-bar position management.
4. If a setup exists and no position:
   - CE setup enters when a later completed candle closes above `marked_high`.
   - CE cancels when a later candle closes below `marked_low` and Supertrend direction is bearish (`-1`).
   - PE setup enters when a later candle closes below `marked_low`.
   - PE cancels when a later candle closes above `marked_high` and direction is bullish (`+1`).
5. If no position and no setup:
   - Bullish touch: direction `+1`, candle low <= Supertrend, close > Supertrend → CE setup.
   - Bearish touch: direction `-1`, candle high >= Supertrend, close < Supertrend → PE setup.

A setup records `signal_id`, side, signal time, marked high/low, selected option contract, and `option_sl` (`_mark_setup`, `:186-209`).

`option_sl` is the low of the selected option contract's exact matching 5-minute candle (`_option_candle_low`, `:94-102`). If that candle is unavailable, the setup is skipped.

## Entry (`engine.py:220-268`)

- Confirmation candle close triggers `_enter`.
- Entry is rejected/cancelled if confirmation time is at/after `strategy["entry_cutoff_time_ist"]` (`:220-223`).
- A fresh option quote is required:
  - quote token must match the setup contract;
  - ask must exist;
  - quote time must exist;
  - quote must not predate the confirmation candle;
  - quote age must be within `max_quote_age_seconds`;
  - stale/future quotes leave the setup pending (`:224-239`).
- Initial SL must be positive and below entry; otherwise setup is cancelled (`:240-243`).
- Quantity = lots × lot size (`:249-253`).
- Trade/position JSON records entry at best ask, initial SL, active SL, highest, trailing false, signal/confirmation/entry times, token, expiry, strike, exchange (`:253-266`).
- A signal is persisted as `ENTERED`; trade is persisted OPEN; Telegram message is emitted.
- No partial entry, no reprice loop, no broker order.
- A setup is consumed only after a simulated entry is persisted.

## Stop loss and trailing (`engine.py:277-311`)

- Entry SL = exact same-interval option candle low (`option_sl`).
- Trailing activation when observed premium reaches `entry + trail_activation_points`.
- On activation, active SL moves to entry.
- Thereafter active SL = `max(entry, highest - trail_distance_points)`.
- Highest observed uses LTP when positive, otherwise bid (`:290-292`).
- SL only moves up; `new_sl > active_sl` required (`:300-302`).
- Exit when best bid <= active SL (`:309-311`); exit price is the bid.
- If trailing is not active, observed high is still updated/persisted.
- If a fresh bid is stale/missing, no exit is fabricated.

## Exits

- **Supertrend reversal:** on a completed spot candle whose direction is opposite the position side, `_request_exit("SUPERTREND_REVERSAL")` (`:270-275`). It does not immediately close; it waits for a fresh option bid (`:277-288`, `:313-320`).
- **SL/trailing:** closes at best bid when bid <= active SL (`:309-311`, `:338-361`).
- **Forced time exit:** `forced_exit_check()` requests `FORCED_TIME_EXIT` when current IST time >= `strategy["forced_exit_time_ist"]` (`:363-364`). It still waits for a fresh bid.
- Exit P&L is `(exit_bid - entry) * quantity`; return percent is premium return (`:342-343`).
- Exit reason is stored (`SUPERTREND_REVERSAL`, `INITIAL_OPTION_SL`, `TRAILING_SL`, `FORCED_TIME_EXIT`).
- **No Target 1, Target 2, Target 3, or partial exits are implemented in the actual `papertrader` engine.** The old `ignite_zerodha.py` T1/trailing logic is unrelated and must not be substituted.

## Position monitoring

- Option quotes are dispatched only to the engine owning the position/setup token (`main.py:180-194`).
- `manage_option_quote` requires a positive bid and fresh quote; it updates last quote time, handles pending exits, updates highest/trailing, then checks SL.
- Spot reversal checks occur on completed spot bars.
- Forced-exit checks occur each main-loop iteration.
- One position per index; a setup and position are mutually exclusive.

## Market close / forced exit

- Forced time is configuration-driven (`forced_exit_time_ist`), not hardcoded in engine.
- README recommends confirming the exchange calendar and notes the original 15:35 preference is after the normal 15:30 derivatives close; sample config uses 15:25.
- No automatic flatten or broker action; exit requires a fresh bid.

## Restart and recovery (`engine.py:104-132`)

- `Store.load_pending_signals` returns PENDING setup rows; latest is restored only if its option token exists in the current instrument master.
- If the token is absent, setup is not reselected; a recovery warning is emitted and the DB record remains.
- `Store.load_open_trades` returns OPEN trades per index.
- More than one open trade → recovery paused for that index and an error is emitted.
- One open trade → `position_json` is restored, setup cleared, and the engine waits for fresh quotes.
- Restored position does not place an order; it needs feed quotes and spot history to continue.
- README explicitly says recovery is incomplete/requires manual review; open positions are not fully reconstructed with all surrounding process state.

## Error handling

- Missing config/sections/tokens fails startup (`main.py:19-35`, `:65-91`).
- PAPER safety requires exact `trading_mode == "PAPER"` and `allow_live_orders is False`.
- Empty instrument master, missing spot index, no enabled engines fail startup.
- Missing contract, missing option candle, invalid SL, invalid lot, stale quote, missing ask/bid are handled by skipping/requesting/alerting as described.
- WebSocket disconnect marks all engines unhealthy, clears candles/subscriptions, pauses entries, sends Telegram.
- Reconnect refreshes spot history and discards the first partial bucket.
- Telegram failures are printed only; no retry/dedupe/outbox.
- `Store` uses SQLite transactions and additive column migrations.

## Telegram behavior

- `papertrader/notify.py` sends direct HTTP when enabled.
- Messages include setup, cancellation, entry, trailing activation/update, exit pending, close, reconnect/disconnect.
- No central outbox, dedupe, retry or delivery status.
- ShareMarket must suppress this direct sender and route equivalent events through the platform outbox for the SaaS integration.

## Contradictions / limitations to preserve

- README says recovery is incomplete; engine does restore position JSON but not all process/candle state. Do not claim full recovery.
- README says missing bid is never treated as a fresh executable quote; engine enforces this.
- Forced exit may remain pending indefinitely if no bid arrives; no fabricated exit.
- `ignite_zerodha.py` in the same folder is a different strategy and must not be used to define Index-avg behavior.
