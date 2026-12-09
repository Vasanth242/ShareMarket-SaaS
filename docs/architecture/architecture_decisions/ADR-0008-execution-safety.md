# ADR-0008 — Idempotent execution engine, paper-first, gated live

**Status:** Accepted

## Context
Trading execution is high-risk; duplicates and unintended live orders are unacceptable.

## Decision
Execution orchestrator with DB-backed state machines, idempotency keys, unique constraints, and a
central risk gate. Paper trading is default. Live requires both a `LiveTradingAuthorization` record
and a global `LIVE_TRADING_ENABLED=false` master switch. Broker timeouts → `UNKNOWN` + reconciliation,
never blind retry.

## Consequences
- Safe-by-default execution; auditable.
- More schema (intents/events/state).
- Live enablement is a deliberate, documented admin action.
