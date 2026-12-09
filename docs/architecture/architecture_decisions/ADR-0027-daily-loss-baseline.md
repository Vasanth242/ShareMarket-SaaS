# ADR-0027: Persisted paper daily-loss baseline and entry guardrail

Status: **Accepted (Phase 13)**
Related: ADR-0023 (prior gap), ADR-0026 (paper portfolio ledger)

## Context

`max_daily_loss` was configuration-only. A correct daily-loss control needs a day baseline,
realized/unrealized accounting, mark handling, restart persistence and exit exemption. The platform
is paper-only with synthetic marks and manual/replay sessions; there is no broker equity.

## Decision

1. Add `DailyRiskSnapshot` per user/IST date with start realized/unrealized and completeness.
2. Establish the baseline at the first paper session/risk evaluation of the day (persisted, restart
   safe); upgrade an incomplete baseline at the first complete observation.
3. Compute `daily_pnl = Δrealized + Δunrealized` from the derived paper ledger.
4. Enforce only on new **entry** instructions when `max_daily_loss > 0` and
   `daily_pnl <= -limit`; reject with `DAILY_LOSS_EXCEEDED`.
5. Missing marks/incomplete baseline fail closed for entries (`DAILY_LOSS_UNAVAILABLE`); exits are
   exempt.
6. Never generate exits or liquidate positions; this is a guardrail, not strategy logic.
7. Fees/slippage/taxes are zero; marks are synthetic. Baseline is first session/evaluation, not
   midnight equity.

## Consequences

- Daily-loss protection is operational for paper sessions with the documented baseline semantics.
- It is not broker-equivalent protection and must not be presented as real-world risk control.
- SQLite concurrency and missing marks remain limitations; entries fail closed when status is
  unavailable.
- ADR-0023 is superseded by this implementation.
