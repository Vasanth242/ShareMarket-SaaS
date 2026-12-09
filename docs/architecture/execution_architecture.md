# Execution Architecture

## Goal
Execute trading intents safely and observably: subscription- and authorization-checked, risk-gated,
idempotent, paper-by-default, reconcilable, and fully audited.

## Pipeline (per intent)
1. **Authorization & entitlement** — user active, permission, subscription active/unexpired, strategy
   available.
2. **Mode check** — paper vs live. Live requires `LiveTradingAuthorization` + global
   `LIVE_TRADING_ENABLED` switch (default false).
3. **Config validation** — against plugin JSON Schema + semantic checks.
4. **Broker validation** — connection CONNECTED (live) / simulated broker (paper).
5. **Instrument/order validation** — symbol, side, qty, price, order type, tick/lot rules.
6. **Risk gate** — position/exposure/order-value/daily-loss/frequency/duplicate checks.
7. **Idempotency** — derive `idempotency_key` from (instance, signal_hash, instrument, side, qty,
   time-bucket). Reject/return existing on collision.
8. **Submit** — via `BrokerClient` (or simulated). Persist `Order` in `SUBMITTED`.
9. **Track** — order status polling/webhook → `OrderEvent`; update `Trade`/`Position`.
10. **Notify + audit.**

## State machines
**Order:** `DRAFT → SUBMITTED → ACKED → (PARTIALLY_FILLED →) FILLED | REJECTED | CANCELLED | EXPIRED`
plus `UNKNOWN` on timeout (requires reconciliation, never blind retry).

**Trade:** `OPEN → PARTIALLY_CLOSED → CLOSED`, with `SL_UPDATED`, `TRAIL_UPDATED`, `TARGET_HIT`.

**Position:** derived but persisted for reconciliation.

## Idempotency & duplicate prevention
- Unique `idempotency_key` on `ExecutionIntent` and `Order`.
- DB lease per (instance) prevents duplicate workers (see runtime).
- On broker timeout → mark `UNKNOWN`, schedule reconciliation; **never** resubmit blindly.
- API retries return the existing record when the key matches.

## Reconciliation
A periodic sweep (Celery) compares platform orders/positions with broker snapshot; mismatches raise
`ReconciliationEvent` and flag the instance. Recovery after crash does **not** resume live execution
until broker state, orders, positions and authorization are validated (Rule 21).

## Fail-safe matrix
| Condition | Behavior |
|---|---|
| Broker unreachable | halt new orders; mark connection degraded; notify; retry with backoff |
| Config invalid | block execution; surface validation errors |
| Risk fails | reject intent with reason; audit |
| Subscription expired | deny; no order |
| Live not authorized | deny; require explicit authorization |
| Market data unavailable | no new signals; no orders requiring price |
| Worker state inconsistent | stop worker; require manual/validated recovery |
| Order timeout (UNKNOWN) | reconcile; no blind retry |

## Diagram D — Strategy execution flow

```mermaid
flowchart TD
    UA["User action / scheduler tick"] --> SUBV{"Subscription &\nentitlement OK?"}
    SUBV -- no --> DENY["Deny + audit"]
    SUBV -- yes --> MODE{"Mode authorized?\n(paper / live)"}
    MODE -- live unauthorized --> DENY
    MODE -- ok --> CFG{"Config valid?"}
    CFG -- no --> ERR["Validation errors"]
    CFG -- yes --> BRK{"Broker ready?"}
    BRK -- no --> HALT["Halt + notify"]
    BRK -- yes --> RISK{"Risk gate pass?"}
    RISK -- no --> REJ["Reject intent"]
    RISK -- yes --> IDEM{"Idempotency\ncollision?"}
    IDEM -- yes --> EXIST["Return existing"]
    IDEM -- no --> SUBMIT["Submit order (broker/sim)"]
    SUBMIT --> TRACK["Track order → trade → position"]
    TRACK --> NOTE["Notify + audit"]
```
