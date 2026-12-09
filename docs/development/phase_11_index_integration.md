# Phase 11 — Index-avg Integration Notes

Paper-only integration. Full evidence report: `docs/strategy_analysis/index_avg_parity_report.md`.
Architecture: `docs/strategy_analysis/index_avg_integration.md`,
`docs/architecture/tick_processing.md`.

## What was added

- `apps/strategy_index/`: config schema/defaults, pure parity math, trusted plugin (`index-avg`),
  synthetic `index_fixture` provider, deterministic engine, replay/snapshot API, catalogue seed.
- `apps/marketdata/ticks.py`: tick validation, IST normalization, ordering, de-duplication.
- `StreamEvent` optional `best_bid`/`best_ask`/`sequence`/`source`.
- Additive synthetic NIFTY spot/option instruments in the default fixture provider (so central
  execution validation resolves option metadata).
- Central risk/entitlement exemption for `EXIT`/`STOP_LOSS` intents (ADR-0025).
- Frontend Index tick replay panel + service function.
- Versioned golden tick datasets and 53 Index tests.

## Behavioural mapping

Preserved: strike ceiling, expiry selection, reference midpoint, opening/cross, 09:16–15:15,
500 ms simultaneity skip, 1.05× ask cap, LIMIT entry, 25-point SL, T1→entry, trailing ladder,
15:35 forced exit, max 2 attempts/side, long-only, one active position.

Adapted: platform tick replay instead of websocket/receipt timer; order intents + paper fills
instead of Kite orders; persistent CAS state instead of memory; audit/notifications instead of
Telegram; tick-driven SL/trailing instead of a broker SL-LIMIT order; date-rollover flattening.

## Commands and actual results (Windows)

```text
backend> python manage.py test apps.strategy_index --settings=config.settings.testing
Ran 53 tests in 1.397s
OK

backend> python manage.py test --settings=config.settings.testing
Ran 407 tests in 6.107s
OK

backend> manage.py check --settings=config.settings.development
System check identified no issues (0 silenced).

backend> manage.py makemigrations --check --dry-run --settings=config.settings.testing
No changes detected

frontend> npm run typecheck   → exit 0
frontend> npm run build       → vite build success (71 modules)
```

Production check is run with ephemeral check-only env secrets; it fails closed without them.

## Not done / limitations

- No live broker, authentication, credentials, orders or market data; live mode rejected.
- No websocket/scheduler; replay is manual.
- No daily P&L / `max_daily_loss` enforcement (ADR-0023).
- No broker SL-LIMIT resting order, protection verification or reconciliation.
- Paper fills optimistic; no spread/slippage/gap/liquidity/fees/margin.
- Real NIFTY instrument master/lot/tick/expiry/holiday data unverified.
- Linux/Docker/CI not executed; no claim.
- Original `Index-avg/` unchanged and never executed; no original modules imported.
