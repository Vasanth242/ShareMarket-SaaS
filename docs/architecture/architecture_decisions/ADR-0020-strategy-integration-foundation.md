# ADR-0020 — Strategy integration foundation (interfaces + paper execution)

**Status:** Accepted (Phase 8)

## Context
Phase 7 showed the platform lacks market data, execution, risk, instance/state, notification and
audit infrastructure needed before either real strategy can run. No strategy integration is allowed
yet; live trading must remain disabled.

## Decision
Add platform services and interfaces, all paper-only:
- Market-data contracts + registry + deterministic synthetic fixture provider.
- Additive broker capability/stub extensions (still cannot enable trading/market capabilities).
- Order-intent model + central risk gate + paper execution engine with explicit fill models.
- Strategy instances with validated lifecycle and entitlement checks.
- Instance-scoped persistent state with optimistic concurrency.
- In-app notifications; persistent, scrubbed audit records.
- Durability via DB unique constraints/transactions for idempotency.

## Consequences
- Future strategy plugins can target mediated interfaces; no core redesign.
- Live execution has no code path (rejected at intent creation, risk, and execution).
- Paper fills are simulated and explicitly not realistic.
- Some gaps remain (daily-loss enforcement, reconciliation, workers, real market data).
- Phase 5 contract/context unchanged; interfaces are not injected yet.
