# Phase 3 — Authentication Implementation Notes

## New/changed backend
```
apps/accounts/
  models.py       UserProfile (1:1 user, display_name, timezone)
  signals.py      auto-create profile on user creation
  serializers.py  register/login/profile/password/admin
  views.py        register, login, refresh, logout, csrf, me, profile, admin users
  cookies.py      secure refresh-cookie helpers
  urls.py
apps/permissions/
  models.py       Permission, Role, RolePermission, UserRole
  services.py     central authorization + role assignment + cache invalidation
  ownership.py    OwnedModel, get_owned_object_or_404, IsOwner
  permissions.py  HasRequiredPermissions
  views.py/urls   admin roles & permissions
  management/commands/seed_rbac.py
```
Settings: SimpleJWT, auth-required default, throttles, LocMem cache, cookie/registration flags,
password min length 12. Migrations: `accounts.0001`, `permissions.0001`, plus SimpleJWT blacklist.

## Bootstrap
```powershell
cd backend
python manage.py migrate
python manage.py seed_rbac            # permissions + roles (idempotent)
python manage.py createsuperuser      # then re-run seed_rbac to assign super_admin
python manage.py runserver
```
> A superuser is granted the `super_admin` role when `seed_rbac` runs after creation.

## Frontend
```
src/auth/{tokenStore,csrf,AuthContext,ProtectedRoute}.ts
src/services/auth.ts
src/features/auth/{AuthLayout,LoginPage,RegisterPage}.tsx
src/features/profile/ProfilePage.tsx
src/features/security/SecurityPage.tsx
```
`src/api/client.ts` now attaches the bearer token, adds `X-CSRFToken`, performs one silent refresh on
401 and retries, then emits `auth:expired` on failure.

## Configuration
See `backend/.env.example` (ACCESS_TOKEN_MINUTES, REFRESH_TOKEN_DAYS, REGISTRATION_ENABLED,
REFRESH_COOKIE_NAME, REFRESH_COOKIE_SECURE).

## Verification (executed, Windows)
- `manage.py check` (dev + prod skeleton): 0 issues.
- `makemigrations --check`: no changes.
- `manage.py test --settings=config.settings.testing`: **69 tests OK**.
- Frontend `npm run build`: OK (54 modules); `npm run typecheck`: 0 errors.
- CI not executed locally; Linux not executed.
