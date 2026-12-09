# ADR-0024: Tick-driven strategy integration and deterministic replay

Status: **Accepted (Phase 11)**
Related: ADR-0020 (strategy foundation), ADR-0022 (ST integration)

## Context

Index-avg is a tick-driven NIFTY options strategy (opening/cross signals, 500 ms CE/PE simultaneity
window, LTP-based trailing, forced exit). Phase 8 market data was candle-oriented with a synthetic
stream stub. The original strategy is broker-coupled (KiteTicker/KiteConnect), in-memory and has no
restart recovery.

## Decision

1. Extend `StreamEvent` additively with optional `best_bid`, `best_ask`, `sequence`, `source`.
2. Add `apps.marketdata.ticks` for validation, IST normalization, ordering, de-duplication and
   event keys.
3. Integrate the strategy as `index-avg` through the trusted Phase 5 plugin registry, with a
   deterministic replay API. Event timestamps (not wall-clock receipt time) define ordering and the
   simultaneity window.
4. Persist all strategy/tick state in instance-scoped state with CAS; use stable idempotency keys
   for entries/exits.
5. Use a dedicated synthetic `index_fixture` provider plus additive NIFTY instrument metadata in the
   default fixture provider so central execution can validate option instruments.
6. Manage positions on ticks and evaluate forced exit at the batch clock; no background monitor
   thread, websocket or scheduler.

## Consequences

- Fully deterministic, testable tick replay with no broker dependency; no live market validation.
- Event-time semantics differ from original receipt-time timers; documented.
- A replay request is a time window (`flush` controls pending decisions), not a real-time stream.
- Original paper-mode SL artifact is not reproduced; intended SL/trailing exits are triggered.
- No cancel/modify/resting paper order; original paper fills the first LIMIT attempt.
- Manual replay only until a scheduler/streaming phase is approved.
