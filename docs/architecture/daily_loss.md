# Daily-Loss Guardrail (Phase 13)

## Status

Central, user-scoped, paper-only **entry** guardrail. It is not strategy logic and does not create
exits or liquidate positions. It is not broker-equivalent equity protection.

## Baseline and method

`DailyRiskSnapshot` stores, per user and IST date (`timezone.localdate()`, setting
`TIME_ZONE=Asia/Kolkata`):

- `start_realized`, `start_unrealized`, `baseline_complete`, timestamps; unique
  `(user, trade_date)`.

The baseline is established at the **first paper session/risk evaluation of the day** — the
operational day start for manually driven paper sessions. It persists across restarts. If an open
position has no synthetic mark, the snapshot starts incomplete and is upgraded at the first complete
observation; entries fail closed until complete.

Calculation:

```
daily_pnl = (realized_total_now - start_realized)
          + (unrealized_total_now - start_unrealized)
```

- Realized includes closed cycles and partial-exit realized.
- Unrealized uses the portfolio ledger's synthetic marks.
- Fees/slippage/taxes are zero in the current paper model.
- Limit = `RiskConfiguration.max_daily_loss` when `> 0`; `<= 0` disables enforcement.
- Breach when `daily_pnl <= -limit`.

## Enforcement

- New **entry** instructions are rejected with `DAILY_LOSS_EXCEEDED` after the limit is reached.
- Missing/stale marks or incomplete baseline → `DAILY_LOSS_UNAVAILABLE`; entries fail closed.
- `EXIT`/`STOP_LOSS` instructions are exempt and never blocked by this guardrail.
- The platform never generates an exit or liquidation from this guardrail.
- `DailyRiskSnapshot` persists and survives restart; a new date creates a new baseline.
- `run_paper_session` initializes the snapshot per user before tasks; risk also ensures it for
  entries.
- Risk decisions persist the daily status/P&L snapshot.

API: `GET /api/v1/risk/daily-loss/` returns `OK | BREACHED | UNAVAILABLE | DISABLED |
NOT_INITIALIZED`, limit, daily P&L, remaining, baseline/current realized/unrealized.

## Limitations

- Baseline is the first paper session/evaluation, not midnight equity or broker account equity.
- Mark moves before the first evaluation are not counted.
- Synthetic marks only; zero fees/slippage/taxes.
- No overnight equity snapshot, margin/equity model or broker reconciliation.
- SQLite concurrency limits mean simultaneous risk reads are not fully isolated.
- Do not present this as real-world loss protection.
