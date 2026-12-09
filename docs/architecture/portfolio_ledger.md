# Paper Portfolio Ledger & Exposure (Phase 12)

## Purpose

Read-only central view of paper positions, closed cycles, realized/unrealized P&L and gross
exposure across ST and Index-avg instances. It is derived from immutable filled `PaperOrder` rows;
no duplicate fill/position tables.

## Derivation

For a user, replay `PaperOrder(status=FILLED, filled_quantity>0)` ordered by fill time, grouped by
`(instance, instrument)`:

- BUY: add quantity and cost basis; `entry_value += qty × price`.
- SELL: match up to held quantity at average cost:
  `realized += (sell_price − average_cost) × matched`;
  reduce quantity/cost; `exit_value += matched × sell_price`.
- When quantity reaches zero, emit a closed trade with entry/exit values, realized P&L and times.
- Unmatched sells are ignored for position/P&L (strategies are long-only).
- Re-opening starts a new cycle.

## Metrics

- **Realized total**: closed cycles + realized on partially open positions.
- **Realized today**: matched-sell P&L where fill date (local/IST) is today.
- **Unrealized**: `qty × (synthetic mark − average cost)` for open positions. If the instance's
  provider cannot supply a mark, the position is `priced=false` and contributes 0 (never invented).
- **Gross exposure**: sum of open cost basis (`qty × average cost`).
- **Open/closed counts**, `priced` flag, `daily_loss_enforced=false`.

## Risk use

- `max_open_positions` counts distinct open `(instance, instrument)` positions for the user across
  strategies (not `OPEN` paper-order status).
- `max_gross_exposure` (new risk config field, default 1,000,000) rejects entries when
  `current gross exposure + incoming order value` exceeds the limit.
- Exit intents remain exempt.
- If the ledger cannot be computed, entries fail closed with `PORTFOLIO_UNAVAILABLE`; exits are
  evaluated before this check.

## API / frontend

`GET /api/v1/portfolio/` returns `{summary, positions, closed_trades}` for the authenticated user,
with strategy slug and instance name. `/trades` and `/history` pages display the data; paper-only
labels are present. Paper orders/risk decisions expose strategy/instance attribution.

## Assumptions and limitations

- Average-cost matching, zero fees/brokerage/taxes/slippage.
- Synthetic marks only; not authoritative market valuation.
- This is **not** an accounting ledger and does not reconcile with a broker.
- **Daily-loss enforcement is not implemented.** `max_daily_loss` remains unenforced because a
  correct daily calculation needs day-start equity/marks, fees and position snapshots. See ADR-0023.
- No per-strategy exposure cap; only user-level exposure/open positions plus per-intent limits.
- No admin cross-user portfolio view in this phase.
