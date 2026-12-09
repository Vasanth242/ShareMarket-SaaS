# ADR-0023: Daily P&L and daily-loss enforcement deferred

Status: **Superseded by ADR-0027 (Phase 13 implementation)**
Date: Phase 10
Related: ADR-0021 (order intents/idempotency), Phase 8 risk engine

## Context

`RiskConfiguration.max_daily_loss` exists and is exposed through the risk API, but the risk gate
never reads it. There is no realized/unrealized P&L ledger, no fee model, and no per-day portfolio
snapshot. Phase 8 and Phase 9 reports already disclosed this gap.

Phase 10 assessed whether enforcement could be added safely without destabilising validated paper
behaviour.

## Decision

**Do not implement daily-loss enforcement in Phase 10.** It is recorded as a known gap and remains
**not operational**. `max_daily_loss` must not be presented as account protection.

## Why not now

A correct implementation needs architecture that does not exist yet:

1. **Fill ledger** — a durable record of every entry/partial/final fill with fees and instrument
   metadata, keyed to user, instance and trade.
2. **Trade matching** — pairing entry and exit fills into realized P&L per trade; handling partial
   exits, reversals and multiple concurrent instances.
3. **Mark-to-market** — unrealized P&L requires authoritative quotes; current market data is
   synthetic fixtures only.
4. **Day boundary** — IST trading-day boundaries, session holidays and expiry.
5. **Exit carve-out** — enforcement must apply only to risk-increasing (entry) intents and must
   never block stop-loss, target, EOD or other risk-reducing exits, including when P&L calculation
   fails.
6. **Failure semantics** — fail-closed for new entries, fail-open for exits; health/audit/notification
   for ledger errors.
7. **Tenant scope** — per-user vs per-instance limits, admin configuration and UI.

Forcing this into Phase 10 would mix a new accounting subsystem into a parity-validation phase and
risk blocking protective exits — the opposite of the safety requirement.

## Required architecture (proposed)

- New `apps/portfolio` (or `apps/pnl`) app with `Fill`, `TradeMatch`/`PositionLot`, `DailyPnl`
  models; all money as `Decimal`.
- A single `record_fill()` service called from paper execution (and later broker fills).
- `PnlService.realized(user, day)` and `unrealized(user, as_of)` using the market-data contract.
- Risk gate extension: for `intent_type == ENTRY` only, reject with `DAILY_LOSS_EXCEEDED` when
  `realized + unrealized <= -max_daily_loss`. Exit intents bypass the check unconditionally.
- Audit event `risk.daily_loss_blocked`, notification, and a read-only status endpoint/UI.
- Deterministic tests for: entry block, exit still allowed, loss recovery, day rollover, ledger
  failure, multi-instance aggregation.
- Fees/slippage assumptions documented separately; initial version may use zero fees with an explicit
  caveat.

## Consequences

- `max_daily_loss` remains stored but unenforced; documented in the Phase 10 report and ADR index.
- Proposed implementation phase: alongside multi-strategy/paper portfolio work (Phase 12) or a
  dedicated risk phase, before any live execution discussion.

## Phase 12 addendum

Phase 12 implemented the derived paper portfolio ledger and P&L visibility (ADR-0026): open
positions, closed cycles, realized/unrealized P&L with average cost and synthetic marks, plus
user-level open-position/gross-exposure limits. **Daily-loss enforcement remains not operational.**
`max_daily_loss` is still unenforced; no account-level loss protection is claimed.

Reason: correct daily-loss enforcement still needs day-start equity/marks, fee policy and
day-change accounting, not all-time open P&L. The original decision stands; the ledger is a
prerequisite, not enforcement.
