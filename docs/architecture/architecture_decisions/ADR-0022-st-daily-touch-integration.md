# ADR-0022 — ST Daily Touch integration as a paper-only plugin

**Status:** Accepted (Phase 9)

## Context
`STdailytouchzerodha` is a monolithic Kite-coupled scanner (import-time broker login, JSON/SQLite
state, Telegram, Selenium, systemd). It cannot be imported or safely run as a subprocess inside the
platform without bypassing platform controls. Phase 7 recommended extract-and-parity.

## Decision
- Implement `st-daily-touch` as a trusted Phase 5 plugin with a JSON-Schema config.
- Reimplement pure calculations in `parity.py` (parity-tested against original expected values) and
  orchestration in `engine.py`.
- Emit order intents through the Phase 8 execution pipeline; never call brokers.
- Persist state in the instance state store with optimistic concurrency; use DB idempotency instead
  of JSON/SQLite locks.
- Paper-only; no live mode; controlled manual paper step instead of a scheduler/worker.
- Do not implement broker SL-LIMIT resting orders/protection verification in paper (documented
  intentional difference).

## Consequences
- Core trading rules preserved and tested; execution/state/sizing/universe adapted and documented.
- No live/real-market parity claimed; real broker SL mechanics and recovery remain future work.
- The original repository is untouched and not a runtime dependency.
- Index-avg is not integrated.
