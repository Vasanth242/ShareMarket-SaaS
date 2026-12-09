# Authentication & Authorization — Implementation (Phase 3)

Implements the Phase 1 design in code. See also
`architecture/authentication_authorization.md` (design) and ADR-0015 / ADR-0016.

## Token architecture (JWT)
- **Access token**: short-lived (default 15 min), returned **in the JSON login response** and held
  by the SPA **in memory only** (never localStorage/sessionStorage).
- **Refresh token**: delivered in an **httpOnly, Secure (prod), SameSite=Strict cookie**
  (`cc_refresh`, path `/api/v1/auth/`). Never returned in a response body.
- **Rotation**: every refresh blacklists the presented token and issues a new pair
  (`ROTATE_REFRESH_TOKENS`, `BLACKLIST_AFTER_ROTATION`). Reuse of a rotated token is rejected.
- **Logout**: blacklists the refresh token and clears the cookie.
- **Revocation**: refresh tokens are checked against SimpleJWT's blacklist
  (`rest_framework_simplejwt.token_blacklist`). Access tokens are short-lived; a password change
  does not retroactively revoke outstanding access tokens (documented limitation).
- **Expiry validation**: JWTAuthentication validates signature/exp per request.

## CSRF
Cookie-based endpoints (`refresh`, `logout`) are `csrf_protect`-wrapped and require the
`X-CSRFToken` header matching the `csrftoken` cookie. The login response sets the CSRF cookie
(`ensure_csrf_cookie`); `GET /api/v1/auth/csrf/` is available to (re)issue it. Because DRF views are
CSRF-exempt by default, these two views explicitly re-enable enforcement.

## Endpoints
| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | `/api/v1/auth/register/` | anonymous | gate: `REGISTRATION_ENABLED` |
| POST | `/api/v1/auth/login/` | anonymous | sets refresh + CSRF cookies; throttled |
| POST | `/api/v1/auth/refresh/` | cookie + CSRF | rotates |
| POST | `/api/v1/auth/logout/` | cookie + CSRF | blacklists + clears |
| GET | `/api/v1/auth/csrf/` | anonymous | issues CSRF cookie |
| GET | `/api/v1/auth/me/` | bearer | current user + roles + permissions |
| GET/PATCH | `/api/v1/profile/` | bearer | self profile |
| GET | `/api/v1/profiles/<pk>/` | bearer | object-level: own only (else 404) |
| POST | `/api/v1/profile/password/` | bearer | current-password required |
| GET | `/api/v1/admin/users/` | perm `admin.users.manage` | list |
| GET/PATCH | `/api/v1/admin/users/<pk>/` | perm `admin.users.manage` | role change also needs `admin.roles.manage` |
| GET | `/api/v1/admin/roles/`, `/api/v1/admin/permissions/` | perm `admin.roles.manage` | |
| GET/PATCH | `/api/v1/admin/roles/<pk>/` | perm `admin.roles.manage` | cannot edit super_admin unless superuser |

All authorization is enforced **server-side**. The frontend hides items for UX only.

## RBAC model
`Permission(codename)` ↔ `Role` via `RolePermission`; users ↔ roles via `UserRole`. The central
`apps.permissions.services` resolves effective permissions (cached 5 min, invalidated on
assignment/role changes). Superusers hold all permissions (wildcard).

## Object-level authorization
`apps.permissions.ownership` provides `OwnedModel` (abstract), `user_owns`, `get_owned_object_or_404`
(scoped query → 404, no existence leak), `IsOwner` DRF permission, and `assert_owns`. Future owned
resources (strategy profiles, broker connections, orders, trades, notifications) should subclass
`OwnedModel` / use these helpers. Current demonstration: `GET /profiles/<pk>/` returns 404 for another
user's profile.

## User isolation
Every user-owned query is scoped by the owner. Admin endpoints are gated by RBAC. Tenant/org scoping
is reserved for a later phase (single-user-per-tenant now).

## Login security
- DRF `ScopedRateThrottle` on login (`10/min`) and registration (`20/hour`); global anon/user
  throttles. **Cache backend is LocMem** → per-process; a distributed cache is required for
  multi-process rate limiting (documented limitation).
- Generic `Invalid credentials` for unknown user / bad password (no enumeration).
- Inactive accounts rejected at login and by JWT authentication.
- Password validators: min length 12, similarity, common-password, numeric.
- Registration duplicate returns a generic message.

## Frontend flow
`AuthProvider` (memory token) → on load calls silent refresh (cookie) → `GET /me`. API client attaches
the bearer token, adds `X-CSRFToken` on unsafe methods, and on 401 performs a single silent refresh and
retry; on failure it clears the token and emits `auth:expired`. `ProtectedRoute` redirects anonymous
users to `/login`. Admin navigation is permission-filtered.
