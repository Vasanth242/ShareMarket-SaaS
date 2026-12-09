# Phase 4 — Subscriptions Implementation Notes

## New backend
```
apps/catalog/            Strategy (minimal product registry)
apps/subscriptions/
  models.py              SubscriptionPlan, Subscription, StrategyEntitlement
  services.py            lifecycle, transitions, entitlement sync, sweep
  entitlements.py        central entitlement service (validity from dates)
  serializers.py         plan/subscription/entitlement + create/renew
  views.py / urls.py     user + admin endpoints
  admin.py
  management/commands/sweep_subscriptions.py
  tests/
```
Permissions added to seed: `admin.plans.manage`, `admin.subscriptions.manage` (platform_admin +
super_admin). Roles/permissions total 13.

## New frontend
```
src/services/subscriptions.ts
src/features/subscriptions/SubscriptionsPage.tsx     (user)
src/features/admin/AdminPlansPage.tsx                (admin)
src/features/admin/AdminSubscriptionsPage.tsx        (admin)
src/components/ui.tsx                                (added Select)
```
Navigation: user "Subscriptions" now real; admin "Subscription Mgmt" real + new "Subscription Plans".

## Bootstrap / seeding
```powershell
python manage.py migrate
python manage.py seed_rbac
```
Create a plan via admin UI/API, then assign it to a user (admin subscriptions page, `user_id` +
`plan_id`). Strategies must exist (`apps.catalog.Strategy`) before plans reference them; a plan's
strategy slugs are entered in the admin form.

## Verification (executed, Windows)
- `manage.py check` (dev + prod skeleton): 0 issues.
- `makemigrations --check`: no changes.
- `manage.py test --settings=config.settings.testing`: **124 tests OK**.
- `seed_rbac`: 13 permissions, 3 roles.
- Frontend `npm run typecheck`: 0 errors; `npm run build`: OK.
- CI not executed locally; Linux/Docker not executed.
