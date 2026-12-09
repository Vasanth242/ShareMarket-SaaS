# Implementation Roadmap (Phases 2–13)

Each phase ends with a report and, where a gate is marked, requires approval before proceeding.
**Live trading stays disabled throughout unless separately approved.**

| Phase | Name | Key deliverables | Gate |
|---|---|---|---|
| 2 | Foundation | Django project, settings modules, logging, error handling, health endpoints, Vite frontend skeleton, initial CI, cross-platform base | yes |
| 3 | Auth / Users / RBAC | JWT auth, profiles, roles/permissions, object-level authz, tenant isolation, security tests | yes |
| 4 | Subscriptions / Entitlements | plans, subscriptions, entitlements, status transitions, admin controls, enforcement tests | yes |
| 5 | Plugin System | StrategyPlugin contract, registry, validation, config schema, lifecycle, dummy-strategy worker integration | yes |
| 6 | Broker Abstraction | BrokerClient, Zerodha adapter, credential encryption, connection mgmt, SimulatedBroker | yes |
| 7 | Strategy Integration | daily → index adapters, plugin impls, **paper only**, regression for parity, change reports | yes |
| 8 | Execution / Orders / Trades / Risk | orchestrator, state machines, idempotency, reconciliation, risk gate, events | yes |
| 9 | Frontend Implementation | real APIs, all screens, permission-aware UI, simulation labeling | yes |
| 10 | Security Hardening | OWASP/API review, threat-model verification, findings, fixes for Critical/High | yes |
| 11 | Testing & Validation | unit/integration/regression/security/frontend/E2E, Windows + Linux | yes |
| 12 | Deployment | Windows, Linux, Docker docs/scripts, env/secrets, monitoring, backup/recovery | yes |
| 13 | Production Readiness Review | full review, evidence, outstanding risks; live remains off absent separate approval | yes |

## Dependencies
2 → 3 → 4 → 5 → 6 → 7 → 8 → 9 → 10 → 11 → 12 → 13. Frontend (9) depends on APIs from 3–8.
Strategy integration (7) **blocked** until original sources are provided.

## Progress log
- **Phase 1** — complete (docs + design prototype).
- **Phase 2** — complete (foundation; see `docs/development/phase_2_foundation.md`).
- **Phase 3** — complete (auth, users, RBAC; see `docs/development/phase_3_authentication.md`).
- **Phase 4** — complete (subscriptions & entitlements; see
  `docs/development/phase_4_subscriptions.md`).
- **Phase 5** — complete (strategy plugin system; see `docs/development/phase_5_plugins.md`).
- **Phase 6** — complete (broker abstraction; see `docs/development/phase_6_brokers.md`).
- **Phase 7** — complete (strategy source analysis & integration blueprint; see
  `docs/strategy_analysis/STdailytouchzerodha_analysis.md`,
  `Index-avg_analysis.md`, `integration_architecture.md`, `future_phase_plan.md`).
- **Phase 8** — complete (market data, order intents, risk, paper execution, instances/state,
  notifications, audit; see `docs/development/phase_8_foundation.md`).
- **Phase 9** — complete (STdailytouchzerodha paper-only plugin integration; see
  `docs/development/phase_9_st_integration.md` and
  `docs/strategy_analysis/ST_integration_parity_report.md`).
- **Phase 10** — complete (ST behavioural parity validation & paper testing; 354 backend tests OK;
  see `docs/development/phase_10_st_validation.md` and
  `docs/strategy_analysis/phase_10_validation_report.md`).
- **Phase 11** — complete (Index-avg paper-only plugin, tick replay, 407 backend tests OK; see
  `docs/development/phase_11_index_integration.md`,
  `docs/strategy_analysis/index_avg_integration.md`, `index_avg_parity_report.md`).
- **Phase 12** — complete (multi-strategy paper coexistence, portfolio ledger/exposure, session
  runner, 429 backend tests OK; see `docs/development/phase_12_multi_strategy.md`,
  `docs/strategy_analysis/phase_12_validation_report.md`).
- **Phase 13** — complete (plugin runtime/execution routing, daily-loss guardrail, ledger/
  reconciliation hardening, token revocation, 455 backend tests OK; see
  `docs/development/phase_13_hardening.md`,
  `docs/strategy_analysis/phase_13_validation_report.md`). Awaiting Phase 14 approval.

## Standing constraints
- Paper default; live off; no real orders/credentials in tests.
- Never modify `strategy_sources/`; adapters + change reports only.
- No unqualified cross-platform or security claims.
