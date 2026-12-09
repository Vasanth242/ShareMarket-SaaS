# Phase 13 — Plugin-Centric Hardening Notes

Paper-only. Architecture: `docs/architecture/plugin_runtime_execution.md`,
`daily_loss.md`, `reconciliation.md`.

## What changed

- Optional `StrategyRuntime` plugin interface; ST/Index expose thin runtime adapters.
- Platform views and `run_paper_session` resolve runtimes through the trusted plugin registry.
- `apps/execution/router.py`: PAPER delegates to the existing pipeline; LIVE is unavailable and
  raises; no broker/network path.
- Integrated engines use `instance.execution_mode` at intent call sites only; no strategy rule
  changes.
- Daily-loss guardrail: `DailyRiskSnapshot`, central risk enforcement, API/UI, session baseline.
- Ledger includes partially filled/cancelled-with-fill orders; partial entries/exits counted.
- Read-only reconciliation service/API/management command + frontend panel.
- Password change revokes refresh tokens and audits.
- Frontend daily-loss/reconciliation panels; validation error detail surfaced.

## Actual commands/results (Windows)

```text
backend> python manage.py test --settings=config.settings.testing
Ran 455 tests in 18.042s
OK

backend> python manage.py check --settings=config.settings.development
System check identified no issues (0 silenced).

backend> python manage.py check --settings=config.settings.production   # check-only env
System check identified no issues (0 silenced).

backend> python manage.py makemigrations --check --dry-run --settings=config.settings.testing
No changes detected

backend> python -m pip check
No broken requirements found.

backend> python manage.py migrate --settings=config.settings.development
Applying risk.0003_dailyrisksnapshot... OK

frontend> npm run typecheck   → exit 0
frontend> npm run build       → success
```

## Not changed

Strategy rules/parity engines, original strategy repositories, broker/live adapters, production
security settings, Phase 1–12 architecture beyond additive items.

## Limitations

Daily-loss baseline is first paper session/evaluation, not midnight equity; synthetic marks; zero
fees/slippage. No worker/scheduler, no PostgreSQL migration, SQLite concurrency limits, no broker
reconciliation/real market data, no VAPT claim.
