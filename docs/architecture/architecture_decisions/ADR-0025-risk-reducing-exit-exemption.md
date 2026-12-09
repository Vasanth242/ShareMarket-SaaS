# ADR-0025: Risk-reducing exit exemption

Status: **Accepted (Phase 11)**
Related: ADR-0008 (execution safety), ADR-0021 (order intents)

## Context

Central execution previously required entitlement and passed every intent through all risk limits.
A subscription lapse, disabled risk config, position/rate cap or order-value limit could therefore
reject a stop-loss, target or forced exit, trapping an open position. Phase 11 explicitly requires
that risk restrictions cannot prevent necessary risk-reducing exits.

## Decision

- `apps/risk/services.py`: for `intent_type` `EXIT` or `STOP_LOSS`, after validating paper execution
  mode and positive quantity/price, approve the intent and bypass config enablement,
  quantity/order-value, instrument allow-list, open-position and rate limits. Snapshot records
  `exit_exempt=True`.
- `apps/execution/services.py`: skip the entitlement check for `EXIT`/`STOP_LOSS` intents. Entry
  intents continue to require entitlement and full risk approval.
- The exemption is central (applies to all strategies), not a strategy-specific bypass.

## Consequences

- Open paper positions can always be closed even after entitlement expiry or entry-limit changes.
- Entries remain gated by entitlement, risk enablement, value/quantity/position/rate/instrument
  limits and paper-only mode.
- Exit intents still require valid instrument metadata, positive quantity/price and valid order
  type; live mode remains rejected.
- Audit/risk decision snapshots expose the exemption for review.
- This is a safety-motivated behavioral change vs Phase 8; documented and regression-tested.
