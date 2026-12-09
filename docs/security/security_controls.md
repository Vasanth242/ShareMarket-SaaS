# Security Controls

## Authentication
- Argon2/PBKDF2 hashing, password strength validation, generic errors (no user enumeration).
- Login + refresh rate limiting; account lockout/backoff policy.
- JWT access (memory, short TTL) + refresh (httpOnly Secure SameSite=Strict, rotation, blacklist).
- CSRF protection on cookie-based endpoints.
- Account status (active/suspended) enforced per request.
- MFA extension point (TOTP), not enabled initially.

## Authorization
- RBAC (Role/Permission/UserRole/RolePermission) via central `PermissionService`.
- Object-level authorization on every user-owned object; user-scoped querysets; no trusting client
  IDs.
- Backend enforcement always; frontend hiding is cosmetic.

## Subscription / entitlement
- Entitlement + subscription status + expiry enforced server-side before strategy access/execution.

## Input validation
- DRF serializers; Pydantic for configs; broker-response validation at adapter boundary; strict
  types; rejects unknown fields where appropriate.

## Output / browser
- React escaping; no unsafe HTML injection; CSP; `X-Frame-Options`; HSTS in production; secure
  cookies.

## SSRF
- No user-controlled server-side fetches; allowlist; block internal ranges + metadata IPs.

## Secrets
- Env/`.env` (not committed); encryption key separate from DB; broker creds encrypted (Fernet);
  masking at display only; never logged/returned/committed.

## Rate limiting
- Auth, refresh, sensitive ops, execution requests, broker connect/test, general API.

## Audit
- Append-only audit of auth events, admin/permission/subscription changes, strategy activation,
  broker connect/disconnect, config updates, live authorization, execution events.

## Logging
- Structured; redaction of secrets/tokens; correlation ids; no sensitive financial credentials.

## Dependencies & CI
- Pinned deps; `pip-audit`, `npm audit`, `bandit`, `ruff`; CI matrix Windows/Linux.

## Database
- ORM-only; parameterized; least-privilege DB user in production; backups protected.

## Deployment
- HTTPS reverse proxy; firewall; DB not publicly exposed; environment-separated settings; secrets in
  environment.
