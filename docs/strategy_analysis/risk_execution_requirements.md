# Risk & Execution Architecture Requirements

Derived from the two strategies' actual behavior. Assesses what the future central risk/execution
layer must provide, and what already exists (Phases 2–6).

## Requirements from the strategies
| Requirement | STdailytouchzerodha | Index-avg |
|---|---|---|
| Trade authorization | entitlement + user + strategy availability + live gate | same |
| Capital/margin sizing | broker MIS margin ≤ ₹10k, even qty, fail-closed | fixed 1 lot |
| Per-trade risk | SL-based risk% ≤ 1.20 | fixed 25 premium points |
| Duplicate signal prevention | daily per-symbol entry lock (SQLite) | in-memory attempts + simultaneity |
| Duplicate order prevention | tool-owned state + daily lock + T1 one-shot | in-memory flags |
| Idempotency | entry/exit reconciliation, no ambiguous retry | none (gap) |
| Order lifecycle | entry→SL→partial→final, modify SL, broker SL detection | buy→SL→trail/force exit |
| Partial fills / partial exits | 50% T1, remaining qty tracking, actual-fill P&L | none |
| Reconciliation | `positions()` after ambiguous exit; SL verification | none (gap) |
| Time windows | 09:30–14:30 entries, 15:10 EOD, 15:20 shutdown | 09:16–15:15, 15:35 force |
| Session/holiday calendar | Linux systemd controller + 2026 holidays | none |
| Failure isolation | critical-protection states, emergency flatten | emergency exit |
| Kill switch / EOD flatten | auto-shutdown only if flat | forced exit |
| Auditability | CSV + JSON + logs | logs only |

## Central controls required
1. **Trade authorization:** entitlement (Phase 4) + RBAC + strategy availability + explicit live
   authorization; paper by default.
2. **Risk gate:** max risk per trade, max position/qty/order value, max concurrent positions,
   max daily loss, order-frequency limit, instrument allowlist, session/window enforcement.
3. **Idempotency & duplicate prevention:** deterministic signal/order idempotency keys, DB unique
   constraints (replacing JSON/SQLite locks), one active position per (instance, symbol) where the
   strategy requires it, T1/partial one-shot flags, ambiguous-outcome reconciliation.
4. **Execution orchestration:** a single engine that turns **intents** into orders, waits for
   confirmed fills, updates order/trade/position state, and never lets plugins call brokers directly.
5. **Reconciliation:** broker order/position snapshots, unknown/timeout states, startup recovery,
   block resumption until verified.
6. **Paper mode:** deterministic simulated broker for all tests/paper execution.
7. **Emergency controls:** flatten/kill switch, manual halt, EOD flatten, critical-protection gating.
8. **Audit:** persistent audit/event log (Phase 3 currently logger-only) for orders, fills, risk
   rejections, state transitions, admin actions.

## What exists today vs missing
| Capability | Status |
|---|---|
| Entitlements | ✅ Phase 4 central service |
| Auth/RBAC/object ownership | ✅ Phase 3 |
| Broker abstraction + encrypted creds | ✅ Phase 6 (no live ops) |
| Plugin contract/registry/context | ✅ Phase 5 (interfaces for execution absent) |
| Background job/worker interfaces | ✅ Phase 2 (`apps.jobs`, `strategy_runtime` stubs; disabled) |
| Execution engine | ❌ not implemented |
| Risk engine | ❌ not implemented |
| Order/Trade/Position models + events | ❌ not implemented |
| Market data layer | ❌ not implemented |
| Strategy instance/profile model | ❌ not implemented |
| Scheduler/session controller (cross-platform) | ❌ not implemented |
| Persistent audit log | ❌ logger only |
| Paper broker | ✅ SimulatedBroker exists, limited to connection simulation |

## Failure scenarios the future engine must fail safe on
Broker unavailable, ambiguous order outcome, SL protection failure, subscription expiry, live
authorization revoked, market data stale/missing, worker crash, duplicate signal, restart with open
positions. Behavior: block new orders, reconcile, alert, never blind-retry, never auto-resume live
without verified state + explicit authorization.
