# ADR-0028: Plugin runtime ownership and execution-mode routing

Status: **Accepted (Phase 13)**
Related: ADR-0018 (plugin contract), ADR-0019 (broker abstraction), ADR-0020/0021 (execution)

## Context

The platform must not become a second strategy engine. Strategies must own decisions while sharing
execution infrastructure across PAPER and future LIVE modes. Previously, platform views/session
runner imported strategy engines directly, and the engines hardcoded `execution_mode="PAPER"`.
There was no named execution-mode adapter seam.

## Decision

1. Add optional `StrategyRuntime` protocol; ST/Index plugins expose thin runtime adapters delegating
   to their existing engines. Platform views/session runner resolve runtimes through the trusted
   plugin registry.
2. Keep `OrderIntent` as the strategy → platform execution instruction; `PaperOrder` +
   status/risk_result is the result. No duplicate DTO.
3. Add an execution-mode router with PAPER delegating to the existing pipeline and an unavailable
   LIVE adapter that raises; no broker/network/live path.
4. Change only the execution-mode arguments in the two engines to `instance.execution_mode`;
   strategy rules, signals, SL/target/trailing, sizing and state logic are unchanged.
5. Platform risk remains allow/reject guardrails only; it cannot generate or alter strategy
   decisions.

## Consequences

- Strategy logic is not rewritten for a future mode change; the platform routes.
- PAPER behavior remains unchanged (parity tests).
- LIVE remains unavailable and untested; a future approval is required for any live adapter.
- The runtime adapters are intentionally thin; full `StrategyContext` dependency injection and a
  sandbox remain future work.
