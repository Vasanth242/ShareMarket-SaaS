# Tests

Suites are implemented across Phases 2–10 (unit, integration, strategy regression, broker
simulation, execution, security, frontend build, strategy parity).

- Strategy/validation: `docs/development/testing.md`,
  `docs/strategy_analysis/phase_10_validation_report.md`
- Security test matrix: `docs/security/security_testing.md`
- Golden datasets: `docs/strategy_analysis/golden_fixtures.md`,
  `docs/strategy_analysis/index_tick_fixtures.md`

Current baseline (Phase 14D): **490 backend tests OK**; adapter **15** (separate `unittest` run);
ST **57**; index-avg **53**; portfolio **21**; strategy-runtime **16**; accounts **46**;
integration **28**; notifications **7**; frontend typecheck/build pass. Linux/Docker/CI execution is
not claimed.

All tests use simulated brokers/fixtures. Never real credentials or orders.
