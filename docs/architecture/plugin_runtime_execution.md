# Plugin Runtime & Execution Mode Boundary (Phase 13)

## Ownership

**Strategies decide; the platform routes and guards.** `apps/strategy_st` and
`apps/strategy_index` are plugin-owned strategy runtimes: their signals, entries/exits,
SL/target/trailing, sizing and state belong to the plugin. The platform does not re-interpret those
decisions.

The platform owns plugin/instance lifecycle, auth/RBAC/entitlements, market-data transport, order
persistence, idempotency, execution routing, paper fills, portfolio reporting, reconciliation,
audit, notifications and security.

## Plugin runtime

`apps/plugins/runtime.py` defines an optional `StrategyRuntime` protocol:

```python
run(instance, command: Mapping[str, Any]) -> Mapping[str, Any]
```

- ST command: `{"action": "step", "at": datetime}`
- Index command: `{"action": "replay", "events": [...], "clock": datetime|None, "flush": bool}`

`StrategyPlugin.runtime` defaults to `None`. ST/Index plugin classes expose thin adapters that
delegate to their existing engines; no rule logic moved. Platform views and `run_paper_session`
resolve the runtime from the trusted plugin registry; they no longer import strategy engines
directly for execution.

## Execution instruction

`OrderIntent` is the canonical strategy → platform execution instruction
(instrument, side, quantity, order type, price/trigger, `intent_type`, `execution_mode`,
`idempotency_key`, strategy/instance attribution). Results are `PaperOrder` plus
`OrderIntent.status`/`risk_result`; rejections are persisted and returned to the plugin as
`ExecutionError` codes.

## Execution mode router

`apps/execution/router.py` selects an adapter from `OrderIntent.execution_mode`:

- `PAPER` → existing paper validation/risk/materialization pipeline (operational).
- `LIVE` → `UnavailableLiveAdapter` raises `EXECUTION_MODE_DISABLED`; no broker SDK, auth, network
  or real order path exists.

The integrated engines pass `self.instance.execution_mode` at execution call sites instead of a
literal `"PAPER"`. This is an execution-plumbing change only; no signal, entry, exit, SL, target,
trailing, sizing or state rule changed.

## Guardrails vs decisions

Platform risk can only accept/reject an instruction. It cannot generate signals or alter strategy
logic. It may block entries via entitlement, mode, order integrity, limits, exposure and daily-loss
guardrails. Risk-reducing exits remain exempt. Rejections are persisted (`RiskDecision`,
`OrderIntent.risk_result`, audit) and returned to the runtime.

## Live seam limitations

LIVE is an architectural seam only in Phase 13. Live instances/intents are rejected; the live
adapter is unavailable; no broker authentication, credentials, market data or order placement is
implemented. A future approval is required for any live adapter.
