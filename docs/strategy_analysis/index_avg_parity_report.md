# Index-avg Behavioural Parity Report

Phase: 11 · Plugin `index-avg` v1.0.0 · Paper only · Synthetic fixtures only
Source reference: `Index-avg/ignite_zerodha.py` (read-only; 928 lines; no original tests).

## Classification

### PRESERVED

- Spot = NIFTY 50; strike = previous-session spot close rounded **up** to 50.
- Option chain: NIFTY CE/PE at exact strike, nearest expiry `>= today`, exactly one per side.
- Both selected contracts require a previous-session daily candle; otherwise skip the day
  (no older-expiry fallback).
- Reference = `(max(CE_high, PE_high) + min(CE_low, PE_low)) / 2`.
- `below_reference` arming; opening and cross signals; 09:16–15:15 inclusive window.
- Blocks: active position, entry pending, `t1_hit_today`, `simultaneous_skip`, max 2 attempts/side.
- CE/PE signals within 500 ms → skip the day; otherwise first signal.
- Ask cap = reference × 1.05; fail closed on missing ask; LIMIT at tick-rounded ask.
- Quantity = lot_size × 1 (config `lots_per_entry`).
- Initial SL = entry − 25 points; T1 at +25 moves stop to entry and ends entries for the day.
- Trailing: gain ≥ 45 → stop entry+20; +20 per further +20 gain, only raising.
- Forced exit at 15:35; long-only CE/PE; one active position; max two filled attempts/side.
- Exit ordering: T1/trailing update then SL check; forced exit after tick processing.

### ARCHITECTURALLY ADAPTED

- Kite instruments/historical/quote/websocket → platform market-data provider + normalized tick
  replay API.
- Brokers orders/SL-LIMIT → `OrderIntent` → central risk → paper execution (`immediate_full`).
- Original 0.5 s monitor thread → deterministic per-tick management + batch clock.
- In-memory state → persistent instance state with CAS.
- Telegram → audit + notifications.
- Original paper-mode SL orders never reported fills (`filled_quantity=0`); the integration triggers
  the **intended** SL/trailing exit on ticks. This corrects an original paper artifact, not live
  strategy logic.
- Local receipt-time window → event-time window (explicit, replayable).
- No REST timeout/poll/order cancellation in paper: original paper fills the first LIMIT attempt.
  Reprice/timeout/cancel are represented in config/actions but not exercised by paper fills.
- No broker-side protection verification, SL-M→SL-LIMIT migration or exit reconciliation (requires a
  broker; out of scope).
- Date rollover force-flattens an open paper position before preparing the next day (safety).

### INTENTIONAL DIFFERENCE

- Event-time semantics instead of wall-clock receipt time.
- SL/trailing exits trigger on ticks in paper (original paper SL never filled).
- Date rollover flattening; original required manual restart and lost state.
- Manual replay API instead of websocket + threads.
- No cancellation/modification/resting paper order.
- Risk/entitlement exemptions for risk-reducing exits (platform-wide safety decision, ADR-0025).

### UNVERIFIED

- Real Kite instrument master, NIFTY lot/tick values, expiry calendar and holidays.
- Real tick/depth/ask behavior, exchange vs receipt timestamps, latency, partial fills.
- Real fill outcomes for LIMIT/SL/market orders; slippage/gaps/fees.
- Broker SL-LIMIT placement/modification/protection verification/reconciliation.
- Real margin and contract availability; real P&L.
- Linux/Docker/CI execution.

### DEVIATION

None identified in the strategy rule formulas or ordering. The paper SL behavior is classified as
an intentional correction of an original paper-mode artifact, not a live-rule deviation.

## Test evidence

`apps/strategy_index/tests/` (53 tests):

- `test_parity.py` — strike ceiling, tick rounding, reference, cap, SL, trailing ladder, signal
  kinds, time boundaries.
- `test_instruments.py` — nearest expiry, exact strike, duplicate side, expired exclusion, missing
  option/spot candle day skip.
- `test_ticks.py` — normalization/sort/dedupe, invalid ticks, simultaneous skip, delayed second leg,
  cross signal, duplicate replay, out-of-order ignore, unknown instrument, window boundary, missing
  ask fallback/skip.
- `test_engine.py` — opening entry, ask-cap rejection, risk rejection, T1/trailing/SL, initial SL,
  forced exit, T1 blocks entries, attempt limit.
- `test_recovery.py` — repeated replay, crash-before-state, restart trailing stop, date rollover.
- `test_validation.py` — multi-instance, plugin registration, config, missing provider, day skip
  health, reconciliation, risk/entitlement exit exemptions.
- `test_api.py` — replay/snapshot, running requirement, invalid event, clock-only forced exit,
  IDOR.
- `test_golden.py` — opening entry, simultaneous skip, trailing exit, missing-option day skip.

## Not claimed

No real-market validation, no broker-level parity, no live execution parity, no profitability or
performance claim. All fixtures are synthetic.
