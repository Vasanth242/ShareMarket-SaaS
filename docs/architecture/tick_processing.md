# Tick Processing Architecture (Phase 11)

Status: implemented for Index-avg paper replay; no websocket, broker or live data.

## Normalized tick contract

`apps.marketdata.contracts.StreamEvent` now carries:

- `instrument_id`, `timestamp`, `last_price`
- optional `best_bid`, `best_ask`, `sequence`, `volume`
- `source` (e.g. `replay`, `index_fixture`) and `is_synthetic`

`apps.marketdata.ticks` provides validation, IST normalization, ordering and de-duplication.
Invalid events (missing ID, non-positive price, invalid bid/ask or ask < bid) are rejected at the
API boundary; the engine also refuses invalid events.

## Deterministic ordering

1. Normalize timestamps to `Asia/Kolkata`.
2. Sort by `(timestamp, sequence or 0, strategy leg order, instrument_id)`.
   Index-avg supplies CE-before-PE leg order; `sequence` disambiguates same-timestamp events.
3. De-duplicate identical events by
   `(instrument_id, timestamp, sequence, last_price, best_ask)`.
4. Across batches, events older than the persisted `last_event_ts` are ignored as
   `OUT_OF_ORDER_IGNORED`; recently seen keys are ignored as `DUPLICATE_TICK_IGNORED`.
5. Unknown instruments are ignored without advancing the selected-instrument event clock.

## Batch/window semantics

A replay request is a deterministic time window. `flush=true` resolves all pending signals at the
end; `flush=false` persists unexpired signals for a later request. Before each event, pending
signals whose 500 ms decision window has elapsed are decided.

This yields:

- CE at t and PE at t+300 ms in one batch → both buffered → simultaneous skip.
- CE at t and PE at t+600 ms → CE decided before PE; PE is then blocked by the active position.
- A single CE tick with flush → opening/cross entry.
- Interrupted batch with `flush=false` → signal buffer persisted; next batch resolves it.

The original strategy used local receipt timestamps and a timer thread. Event-time replay is an
intentional adaptation for determinism; exchange timestamp semantics remain unverified.

## Position management

The original monitor thread polled LTP every 0.5 s. The integration manages the active position on
each tick for its instrument:

1. T1 at gain ≥ 25 points → stop to entry, no further entries.
2. Trailing at gain ≥ 45 → stop entry+20, then +20 per +20 gain; only raises.
3. SL check (last price ≤ stop) → paper STOP_LOSS intent at the stop.

Forced exit at 15:35 is evaluated at the batch clock using the last known price (no tick required).
This is deterministic and avoids background threads; it is not a real-time monitor.

## State and recovery

Signals, last prices, below-reference flags, position/trailing state, last event timestamp and a
bounded recent-key list are persisted in instance state (`index/engine`) with optimistic CAS.
Crash/replay is safe because entry/exit intents use stable idempotency keys. Date rollover with an
open position force-flattens before preparing the new day.

## Boundary and limitations

- No websocket, scheduler or autonomous worker; replay is manual/API-driven.
- No broker tick/depth feed, no exchange timestamp guarantee.
- No resting SL order, broker fill reconciliation or partial-fill handling.
- Paper fills are optimistic; see `paper_execution_limitations.md`.
- Simultaneity at exactly the 500 ms boundary is decided deterministically (window expired before
  the next event), not by thread race.
