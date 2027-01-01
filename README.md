# Multi-Strategy Trading SaaS Platform

Production-oriented, multi-user, multi-strategy trading SaaS. **Phases 0–14D** are complete and the
current migration replaces Index-avg with **Index-ST PAPER** (`index-st-paper`). ShareMarket never
places broker orders. ST Daily Touch executes LIVE in its own external service; ShareMarket monitors
its telemetry read-only.

See `docs/implementation/index_st_v34_monitoring.md` for the current standalone
Index-ST V3.4 read-only journal integration, and
`docs/implementation/index_st_migration.md` for the replacement architecture,
event bridge, legacy cleanup and rollback.

## Status
- **Phase 0** — repository/environment discovery.
- **Phase 1** — deep analysis & architecture design (`docs/`, `design-prototype/`).
- **Phase 2** — project foundation: Django/DRF backend, React/TS frontend, health checks, API layer,
  CI, testing. See `docs/development/phase_2_foundation.md`.
- **Phase 3** — authentication, users & RBAC: JWT (access-in-memory, refresh-in-cookie), profiles,
  roles/permissions, object-level authorization, admin user/role management. See
  `docs/development/phase_3_authentication.md` and `docs/security/phase_3_security_report.md`.
- **Phase 4** — subscriptions & entitlements: plans, subscriptions, entitlements, lifecycle,
  admin plan/subscription management, central entitlement service. See
  `docs/development/phase_4_subscriptions.md`.
- **Phase 5** — strategy plugin system: contract, registry, JSON-Schema config, lifecycle,
  StrategyContext, trusted dummy plugins, catalogue integration. See
  `docs/development/phase_5_plugins.md`.
- **Phase 6** — broker abstraction: BrokerClient contract, capabilities, registry, simulated broker,
  Zerodha skeleton, encrypted broker connections, connection management APIs/UI. See
  `docs/development/phase_6_brokers.md`.
- **Phase 7** — read-only strategy analysis & integration blueprint (STdailytouchzerodha, Index-avg),
  parity baselines, plugin/broker compatibility, risk/execution requirements. See
  `docs/strategy_analysis/`.
- **Phase 8** — strategy integration foundation: market-data contracts + synthetic fixtures, order
  intents, central risk, paper execution + idempotency, strategy instances/state, notifications,
  persistent audit. See `docs/development/phase_8_foundation.md`.
- **Phase 9** — STdailytouchzerodha integrated as a paper-only plugin (`st-daily-touch`), with
  parity math, deterministic engine, intents through risk/paper execution, config/state. See
  `docs/development/phase_9_st_integration.md` and
  `docs/strategy_analysis/ST_integration_parity_report.md`.
- **Phase 10** — ST behavioural parity validation & paper testing: golden fixtures, entry/exit,
  idempotency, crash/restart, reconciliation, multi-instance, health; 354 backend tests OK. See
  `docs/development/phase_10_st_validation.md` and
  `docs/strategy_analysis/phase_10_validation_report.md`.
- **Phase 11** — Index-avg paper-only plugin: synthetic NIFTY option chain, deterministic tick
  replay (opening/cross, 500 ms simultaneity, ask cap, SL/T1/trailing, 15:35 exit), persistent state.
  407 backend tests OK. See `docs/development/phase_11_index_integration.md` and
  `docs/strategy_analysis/index_avg_integration.md`.
- **Phase 12** — multi-strategy paper coexistence: deterministic session runner, derived portfolio
  ledger, user-level open-position/gross-exposure risk, strategy/instance attribution, active-trades
  and history pages. 429 backend tests OK. See `docs/development/phase_12_multi_strategy.md`.
- **Phase 13** — plugin runtime/execution-mode boundary, daily-loss guardrail, partial-fill ledger
  correctness, read-only reconciliation, refresh-token revocation, frontend risk visibility. 455
  backend tests OK. See `docs/development/phase_13_hardening.md`.
- **Phase 14B** — integration architecture specification (adapter, ledger, reconciliation, APIs,
  dashboard, deployment, risks). See `docs/phase-14b/`.
- **Phase 14C** — integration schema + append-only execution ledger + idempotent snapshot ingest +
  notification-delivery dedupe. 474 backend tests OK. See
  `docs/development/phase_14c_integration_foundation.md`.
- **Phase 14D** — read-only ST adapter (separate process, allowlisted sources, atomic hashed
  snapshots) + observation-only LIVE plugin runtime. 490 backend tests OK. See
  `docs/development/phase_14d_st_adapter.md`.
- **Next:** Phase 14E (read-only integration APIs) — awaiting approval.

ShareMarket is **PAPER-only** for strategies it owns: no broker order connection, real orders or
live trading. The only LIVE execution path is ST Daily Touch in its existing external service.

## Layout
```
backend/              Django 5.2 LTS + DRF
frontend/             React + TS + Vite (foundation)
docs/                 architecture, security, strategy_analysis, deployment, development, ui, roadmap
design-prototype/     mockup-only React+TS UI (simulated data, Phase 1 — preserved)
tests/                test plan reference
```

## Quick start
Backend:
```powershell
cd backend
py -m venv .venv; .venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py seed_rbac
python manage.py createsuperuser
python manage.py runserver        # http://127.0.0.1:8000/health/
```
Frontend:
```powershell
cd frontend
npm install
npm run dev                       # http://localhost:5173
```

## Key documents
- `docs/architecture/system_architecture.md` — system overview + diagrams
- `docs/architecture/architecture_decisions/` — ADRs 0001–0028
- `docs/security/threat_model.md` — STRIDE + OWASP mapping
- `docs/strategy_analysis/` — strategy analysis, parity, Phase 10–13 validation reports
- `docs/ui/ui_design.md` + `docs/ui/design_system.md`
- `docs/roadmap/implementation_roadmap.md` — Phases 2–13

## Prototype
```bash
cd design-prototype
npm install
npm run dev   # http://localhost:5174
```

## Safety
Paper trading default; live trading disabled by default; no real orders or credentials used in
development, tests, or the prototype. See `docs/security/`.
