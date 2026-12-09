# Phase 9 — ST Strategy Integration Notes

## New backend app
```
apps/strategy_st/
  config.py    JSON Schema + defaults (from original constants)
  parity.py    pure ATR/SuperTrend/quality/SL-LIMIT/targets/sizing
  plugin.py    StrategyPlugin metadata (st-daily-touch)
  bootstrap.py trusted registration at startup
  engine.py    deterministic paper orchestration (watchlist→reclaim→breakout→manage)
  views.py/urls.py  controlled paper-step + snapshot API
  migrations/0001_seed_strategy.py  catalogue entry
  tests/
```

## Seed / use
The migration creates the `st-daily-touch` catalogue Strategy. Grant a subscription/entitlement,
create a paper instance (defaults), start it, then POST a paper step. No live execution exists.

## Verification (executed, Windows)
- `manage.py check` (dev + prod skeleton): 0 issues.
- `makemigrations --check`: no changes.
- `manage.py test --settings=config.settings.testing`: all tests pass (see completion report).
- Frontend `npm run typecheck` / build: pass.
- CI/Linux/Docker not executed.

## Limitations
Paper-only; manual stepping (no worker); deterministic margin approximation; configured instrument
universe; no broker SL-LIMIT verification/reconciliation; `max_daily_loss` not enforced; Index-avg
not integrated.
