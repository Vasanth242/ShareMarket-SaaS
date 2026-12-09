# ADR-0026: Derived paper portfolio ledger and user-level exposure

Status: **Accepted (Phase 12)**
Related: ADR-0021 (intents/idempotency), ADR-0025 (exit exemption), ADR-0023 (daily-loss gap)

## Context

Phase 12 inspection found `max_open_positions` counted only `OPEN/PARTIALLY_FILLED` paper orders.
Both strategies use `immediate_full`, so filled entries were invisible and the limit was effectively
zero. There was no central position/exposure/P&L view; strategy positions lived only in instance
state, and paper orders lacked strategy attribution.

## Decision

1. Add a read-only `apps/portfolio` service that derives positions/closed cycles/P&L from immutable
   filled `PaperOrder` rows using average-cost matching. No new fill/position tables.
2. Use distinct open positions from this ledger for `max_open_positions` (user-level across
   strategies).
3. Add `RiskConfiguration.max_gross_exposure` (default 1,000,000) and reject entries when current
   cost-basis gross exposure + incoming order value exceeds it. Exits remain exempt.
4. Expose `GET /api/v1/portfolio/` and frontend `/trades` and `/history` pages with strategy/instance
   attribution.
5. Do **not** implement daily-loss enforcement. Keep `max_daily_loss` unenforced until a day-start
   equity/mark snapshot, fee policy and daily-change calculation exist.
6. Do not add a scheduler. Add a synchronous `run_paper_session` coordinator only.

## Consequences

- Open-position and gross-exposure limits now reflect real filled paper positions across strategies.
- P&L visibility is paper-only, average-cost, zero-fee, synthetic-mark; not accounting-grade.
- Entries fail closed with `PORTFOLIO_UNAVAILABLE` if the ledger cannot be computed; exits are not
  blocked.
- No per-strategy exposure cap and no daily-loss protection are claimed.
- Additional per-entry ledger replay cost; acceptable for paper workloads, not benchmarked at scale.
