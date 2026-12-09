# Authentication & Authorization

## Authentication
- **DRF + SimpleJWT.**
- **Access token:** short-lived (~15 min), held **in memory** by the SPA (never localStorage).
- **Refresh token:** `httpOnly; Secure; SameSite=Strict` cookie; rotation enabled; old tokens
  blacklisted.
- **CSRF:** cookie-based refresh endpoint is CSRF-protected; access tokens sent as `Authorization:
  Bearer`, which is immune to CSRF. SameSite=Strict as defense-in-depth.
- **Password security:** hashing via Django's default (PBKDF2/Argon2 recommended); password strength
  validation; login rate limiting; generic error messages (no user enumeration).
- **Session/logout:** logout blacklists refresh token and clears cookie.
- **MFA:** extension point (TOTP via `django-otp`) — architecture ready, not enabled initially.
- **Account status:** active/suspended checked on every authenticated request.

## Authorization model
Explicit entities (no reliance on frontend):
- `Role` (Super Administrator, Administrator, User; extensible)
- `Permission` (granular action codes, e.g. `strategy.start`, `broker.manage`, `admin.users`)
- `UserRole` (user ↔ role)
- `RolePermission` (role ↔ permission)

A central `PermissionService` resolves effective permissions and object policies. DRF permission
classes enforce endpoint access; a shared **object-level** helper enforces per-object ownership.

## Object-level authorization (mandatory)
Every user-owned object is checked before read/update/delete:
`BrokerConnection`, `StrategyConfiguration`, `UserStrategyProfile`, `StrategyInstance`,
`Trade`, `Order`, `Position`, `Notification`, `ExecutionRecord`, `Subscription`, `UserProfile`.

Rule: **never trust a client-supplied object id.** Querysets are scoped to the caller
(`filter(user=request.user)`) and object access re-validated. Prevents IDOR/BOLA and cross-user
data access.

## Tenant isolation
Single-tenant-per-user model initially; all queries scoped by `user_id` (and `tenant_id` reserved for
future orgs). Isolation validated by security tests (Phase 3/10/11).

## Backend-only enforcement
Frontend hides menus; backend **always** re-checks permission + entitlement + ownership.

## Diagram C — AuthN / AuthZ flow

```mermaid
sequenceDiagram
    participant U as User (SPA)
    participant API as DRF API
    participant AUTH as Auth (JWT)
    participant PERM as PermissionService
    participant SUB as Entitlements
    participant OBJ as Object Policy
    U->>API: POST /auth/login (email, password)
    API->>AUTH: verify credentials (rate-limited)
    AUTH-->>U: access (memory) + refresh (httpOnly cookie)
    U->>API: GET /strategies/{id} (Bearer)
    API->>AUTH: validate token, load user, check active
    API->>PERM: has permission strategy.view
    API->>SUB: has active entitlement for strategy
    API->>OBJ: owns config/instance? (object scope)
    alt all pass
      API-->>U: 200 resource
    else any fail
      API-->>U: 403 / 404 (no leak)
    end
    Note over API: Every failure is audited.
```
