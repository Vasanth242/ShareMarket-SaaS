# ADR-0006 — Abstract StrategyPlugin contract + registry

**Status:** Accepted

## Context
New strategies must be addable without touching core. Existing strategies must be preserved behind
an adapter.

## Decision
Define an abstract `StrategyPlugin` (metadata + JSON-Schema config + lifecycle + signal/trade hooks
+ health/state) and a registry with trusted-package discovery and validation. Platform services are
injected via `StrategyContext`.

## Consequences
- Core is decoupled from strategy internals.
- Contract must be finalized against real strategy source (currently BLOCKED).
- No arbitrary untrusted plugin execution; deployment is reviewed.
