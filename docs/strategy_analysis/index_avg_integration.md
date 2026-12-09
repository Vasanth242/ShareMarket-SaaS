# Index-avg Integration (Phase 11)

Paper-only integration of `Index-avg/ignite_zerodha.py` as the trusted `index-avg` plugin.
Original source was read-only; no original module is imported or executed, and no broker/network/
real data is used.

## 1. Original source summary (928 lines, single file, no tests)

- **Universe**: NIFTY 50 index spot (`NSE`, segment `INDICES`); NFO NIFTY CE/PE at a strike derived
  from the previous session's spot close, nearest expiry `>= today`, exactly one CE and one PE.
- **Reference**: previous-session daily spot close (latest completed candle strictly before today,
  20-day lookback) → `strike = ceil(close / 50) * 50`; each selected option must have a valid
  previous-session daily candle, else the day is skipped (never substitute an older expiry).
  `reference = (max(CE_high, PE_high) + min(CE_low, PE_low)) / 2`.
- **Signals (tick-driven)**: track last price per side; price below reference arms
  `below_reference`; signal on **opening** (first tick for the side) or **cross**
  (`prev < reference <= price` and armed). Entry window 09:16–15:15 inclusive. Blocked by active
  position, entry pending, `t1_hit_today`, `simultaneous_skip`, or `attempts[side] >= 2`.
- **Simultaneity**: signals buffered; decision 500 ms after the first. CE and PE within the window
  → skip the whole day; otherwise take the first signal.
- **Entry**: fresh best ask; fail closed without an ask; reject if `ask > reference × 1.05`;
  LIMIT BUY at tick-rounded ask; quantity = lot_size × 1; up to 3 reprices, 8 s timeout, cancel
  unfilled. In original **paper mode the first LIMIT attempt fills immediately at limit price**.
- **Position**: long-only; initial SL = entry − 25 points; protective SL-LIMIT (trigger rounded,
  limit = max(tick, trigger − 2 ticks)).
- **T1**: gain ≥ 25 → `t1_hit_today`, stop moved to entry, no further entries. No partial booking.
- **Trailing**: gain ≥ 45 → stop entry + 20; then +20 per additional +20 gain; only raises.
- **Exits**: SL fill, forced exit 15:35 (cancel SL then market), emergency exit if SL placement
  fails. P&L = (exit − entry) × quantity.
- **State**: entirely in-memory; no restart recovery; date change requires manual restart.

## 2. Platform mapping

| Original | Platform |
|---|---|
| Kite instruments / historical / quote | `IndexFixtureMarketDataProvider` (`index_fixture`), synthetic daily candles and quotes |
| KiteTicker websocket | Normalized `StreamEvent` tick replay API (`/strategy-index/.../replay/`) |
| In-memory `DayState`/`Position` | `StrategyInstanceState` namespace `index`, key `engine`, CAS-versioned |
| Direct Kite orders | `OrderIntent` → central risk → paper execution (`immediate_full`) |
| Telegram | audit records + notification events |
| Position monitor thread (0.5 s) | deterministic per-tick management + batch clock for forced exit |
| Broker SL-LIMIT order/history | strategy-level SL trigger on ticks (paper); no resting order |

## 3. Configuration (defaults equal original constants)

`marketdata_provider=index_fixture`, `spot_instrument_id=NSE:NIFTY 50`, `option_exchange=NFO`,
`option_name=NIFTY`, `strike_step=50`, `entry_cap_multiplier=1.05`, `lots_per_entry=1`,
`max_attempts_per_side=2`, `simultaneous_window_ms=500`, `initial_sl_points=25`, `t1_points=25`,
`trail_start_points=45`, `trail_step_points=20`, `entry_start_time=09:16`,
`entry_cutoff_time=15:15`, `force_exit_time=15:35`, `order_timeout_seconds=8`,
`max_reprices=3`, `reprice_interval_seconds=1.0`, `poll_interval_seconds=0.25`,
`tick_size_fallback=0.05`, `max_events_per_batch=500`.

Server-side JSON Schema (Draft 7) validation; invalid configs rejected; config cannot change while an
instance is RUNNING (existing instance service). Exposing these values is documented, but changing
strike/expiry/cap/window/SL/trailing values changes strategy behaviour.

## 4. Instrument selection

Engine `prepare_day()`:
1. Latest spot daily candle before the trading date (20-day window).
2. `round_up_strike(spot_close, strike_step)`.
3. Select CE/PE at the exact strike, expiry ≥ date, nearest expiry, exactly one per side.
4. Require a valid previous-session daily candle for both contracts; otherwise `DAY_SKIPPED`.
5. Reference midpoint; persist contracts, strike, expiry, reference, previous session, spot close.

Synthetic fixture defaults: previous session 2026-11-27, spot candle 23980–24050 (close 24015) →
strike 24050; CE 24050 range 150–210, PE 24050 range 130–190 → reference 170; nearest expiry
2026-12-24; CE quote 175, PE 165. No real instrument master is used.

## 5. Tick replay model

- API accepts a JSON array of ticks: `instrument_id`, `timestamp`, `last_price`, optional
  `best_bid`, `best_ask`, `sequence`.
- Events are validated, normalized to IST, de-duplicated, sorted by
  `(timestamp, sequence, CE-before-PE, instrument)`.
- Event-time semantics replace original local receipt time. A replay request is a deterministic
  window; `flush=true` resolves pending signals at the end. `flush=false` persists unexpired
  signals for a later batch.
- Simultaneity window is enforced by deciding pending signals when the next event crosses
  `first_signal_ts + 500 ms`.
- Duplicate keys ignored; events older than persisted `last_event_ts` ignored as out-of-order.
- Position management runs on each relevant tick; forced exit uses the batch clock (`at`) and last
  known price.

See `docs/architecture/tick_processing.md`.

## 6. Order-intent mapping / paper lifecycle

- Entry: `LIMIT` BUY at tick-rounded ask, `intent_type=ENTRY`, paper `immediate_full` fill at limit.
  Key: `idx:{instance}:{instrument}:ENTRY:{date}:{signal_ts_ms}:{attempt}`.
- SL exit: `SL` SELL with `price=trigger=stop`, `intent_type=STOP_LOSS`, filled at stop.
- Forced/emergency/rollover exit: `MARKET` SELL at last price, `intent_type=EXIT`.
- Exit key: `idx:{instance}:{instrument}:{INTENT_TYPE}:{REASON}:{entry_order_id}`.
- No partial exits (T1 only moves the stop). No cancel/modify/resting paper order: original paper
  mode fills the first attempt, so cancellation/repricing are not exercised; no valid ask skips the
  signal. This is documented as an architectural adaptation.
- All intents pass through central risk; exits are exempt from entry limits (ADR-0025).

## 7. Risk-reducing exit safety

`apps/risk/services.py` approves `EXIT`/`STOP_LOSS` intents after execution-mode/positive
quantity/price checks, bypassing config enablement, value/quantity/position/rate/instrument limits.
`apps/execution/services.py` skips the entitlement check for those intent types. Entries remain
fully gated (entitlement, risk limits). See ADR-0025.

## 8. Persistent state

`index/engine`: trade date, preparation state/error, spot ID/previous session/spot close, strike,
expiry, contracts, reference, attempts, t1/simultaneous/entry-pending flags, active position
(side, instrument, quantity, entry order/price/time, stop, t1, trail level), completed trades,
last tick price/timestamp, below-reference flags, signal buffer, last event timestamp, bounded
recent event keys, last clock.

State is persisted with optimistic version (CAS). Duplicate/out-of-order replay is handled before
state mutation; stable idempotency keys make crash/replay safe.

## 9. Recovery

- Restart with an active position restores stop/trailing/T1 state from persisted state.
- Replaying the same batch does not create duplicate orders.
- Order created before state save is recovered through the stable entry key.
- Date rollover with an open position force-flattens at the last known price (`DATE_ROLLOVER`), then
  prepares the new day. This is an intentional safety extension over the original in-memory strategy.
- No worker/autonomous scheduler; replay is manual/API-driven.

## 10. Health/failure handling

- Day skip / invalid data → `DEGRADED` with `prepare_error`.
- Engine exception / missing provider / state persistence failure → `FAIL` + scrubbed audit +
  `StrategyError`.
- Risk rejection is a normal action and creates no order.
- Failed exits keep the position and retry on subsequent events/clock.

## 11. Limitations

Synthetic data only; no real Kite instruments/ticks/depth/lot master/holiday calendar. Paper fills
are optimistic (no spread/slippage/gap/liquidity/fees/margin). No broker SL-LIMIT resting order or
reconciliation. `max_daily_loss` remains unimplemented (Phase 10 ADR-0023). No Linux/Docker/CI
validation claimed. No live trading, broker authentication or real orders.
