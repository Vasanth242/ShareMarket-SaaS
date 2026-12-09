# Phase 5 — Plugin System Implementation Notes

## New backend
```
apps/plugins/
  contract.py        StrategyPlugin ABC, PluginMetadata, PluginHealth
  versioning.py      contract version, semver, compatibility
  config.py          JSON-Schema validation (jsonschema)
  context.py         StrategyContext + future interface Protocols
  registry.py        PluginRegistry + lifecycle state machine
  bootstrap.py       register built-ins -> READY (no trading)
  builtin/           demo-momentum, demo-mean-reversion
  serializers.py / views.py / urls.py
  tests/
apps/catalog/views.py, urls.py, management/commands/seed_demo_catalogue.py
```
Dependency: `jsonschema==4.23.0`.

## New frontend
```
src/services/plugins.ts
src/features/strategies/StrategiesPage.tsx   (catalogue + plugin status/schema)
```
`/strategies` is now a real page; Dashboard reflects Phase 5.

## Bootstrap / demo
```powershell
python manage.py seed_demo_catalogue   # demo Strategy rows for dummy plugins
```
Plugins are registered automatically at startup (trusted built-ins → READY).

## Verification (executed, Windows)
- `manage.py check` (dev + prod skeleton): 0 issues.
- `makemigrations --check`: no changes (no new models).
- `manage.py test --settings=config.settings.testing`: **175 tests OK** (124 prior + 51 new).
- `seed_demo_catalogue`: 2 created on dev DB.
- Frontend `npm run typecheck`: 0 errors; `npm run build`: OK.
- CI not executed locally; Linux/Docker not executed.

## Not implemented (by design)
No strategy execution, instances, brokers, market data, orders, scheduling or trading. No plugin
config profiles. No dynamic plugin loading.
