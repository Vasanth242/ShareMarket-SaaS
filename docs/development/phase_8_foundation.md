# Phase 8 — Foundation Implementation Notes

## New backend apps
```
apps/marketdata/   contracts, normalization, registry, providers/fixture, views, urls, tests
apps/risk/         models(RiskConfiguration,RiskDecision), services, serializers, views, urls, tests
apps/execution/    models(OrderIntent,PaperOrder,PaperOrderEvent), services, serializers, views, urls, tests
apps/instances/    models(StrategyInstance,StrategyInstanceState), services, serializers, views, urls, tests
apps/audit/        model(AuditRecord), services, serializers, views, urls, tests
apps/notifications/ model(NotificationEvent), services(channels), serializers, views, urls, tests
```
`apps/brokers`: additive capability enum + stub methods (no behavior change).
`apps/core/audit.py`: now persists via `apps.audit` (best-effort).
Migrations: audit.0001, notifications.0001, risk.0001, instances.0001, execution.0001/0002.

## New frontend
```
src/services/{instances,execution,risk,audit,notifications}.ts
src/features/instances/StrategyInstancesPage.tsx
src/features/execution/PaperOrdersPage.tsx
src/features/notifications/NotificationsPage.tsx
src/features/audit/AuditAdminPage.tsx
```
Routes/nav: Strategy Instances, Paper Orders, Notifications (real), Admin Audit (real). All paper/
synthetic labeled; no live controls.

## Verification (executed, Windows)
- `manage.py check` (dev + prod skeleton): 0 issues.
- `makemigrations --check`: no changes.
- `manage.py test --settings=config.settings.testing`: **301 tests OK** (226 prior + 75 new).
- Frontend `npm run typecheck`: 0 errors; `npm run build`: OK.
- CI/Linux/Docker not executed.

## Out of scope (by design)
Real market data, broker connectivity, order placement, live execution, worker processes, scheduling,
reconciliation, P&L ledger, daily-loss enforcement, real strategy integration.
