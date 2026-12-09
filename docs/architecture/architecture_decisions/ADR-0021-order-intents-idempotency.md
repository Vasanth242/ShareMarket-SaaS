# ADR-0021 — Order intents with durable idempotency and atomic paper materialization

**Status:** Accepted (Phase 8)

## Context
Duplicate order processing and ambiguous retries are dangerous. In-memory locks are insufficient
across restarts/workers; the DB is the durable coordination point.

## Decision
- `OrderIntent` has unique `(user, idempotency_key)`.
- `PaperOrder` is one-to-one with its intent (unique constraint).
- Order materialization runs inside `transaction.atomic`; a concurrent duplicate loses the unique
  race and the existing order is returned.
- Rejection states (entitlement/risk/validation) are persisted before raising (not rolled back), so
  audit/status survive.
- Paper fill models are explicit: `immediate_full`, `partial` (0<fill<qty), `no_fill`.

## Consequences
- Idempotent create/execute across retries and concurrency.
- Invalid partial fills roll back the order but keep the approved intent state.
- Live execution is rejected at every stage; no adapter exists.
- Fill realism is out of scope; documented limitation.
