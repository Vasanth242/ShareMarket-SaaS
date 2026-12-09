# Security Architecture

Security is integrated across the lifecycle (OWASP Top 10 + OWASP API Security Top 10). This doc
summarizes controls; detailed threats are in `docs/security/threat_model.md`. **No claim of being
vulnerability-free or VAPT-proof.**

## Identity & access
- Password hashing (Argon2/PBKDF2), strength validation, generic auth errors, login rate limiting.
- JWT access (memory) + refresh (httpOnly cookie, rotation, blacklist), CSRF on cookie endpoints.
- RBAC + object-level authorization + tenant scoping enforced server-side (see
  `authentication_authorization.md`).

## Secrets: masking vs encryption vs hashing
| Technique | Use | Never |
|---|---|---|
| **Hashing** (one-way) | Passwords, non-recoverable secrets | For broker tokens that must be replayed |
| **Encryption at rest** (Fernet, key from env/KMS) | Recoverable broker credentials/tokens | Returning decrypted values to UI |
| **Masking** (display only) | Showing `••••1234` hints | Treating masking as encryption |

- Encryption key **separate** from DB (env/KMS); rotation supported.
- Secrets never logged, never committed, never in API responses/errors, never in frontend state
  beyond masked hints.

## Input validation
- DRF serializers validate all API input; Pydantic validates strategy/config data; broker responses
  validated at adapter boundary.

## Web protections
- **XSS:** React escaping by default; no `dangerouslySetInnerHTML` with user data; CSP header.
- **CSRF:** Django CSRF for cookie-authenticated endpoints; bearer endpoints unaffected.
- **SSRF:** no user-controlled server-side fetching; allowlist for any external URL; block internal
  ranges/metadata endpoints.
- **SQL injection:** ORM-only, parameterized; no raw SQL with interpolation.
- **Clickjacking/headers:** `X-Frame-Options`, `Content-Security-Policy`, HSTS in production.

## Rate limiting
Login, auth refresh, sensitive operations, execution requests, broker connection operations, and
general API endpoints (DRF throttling + targeted limits).

## File uploads
No arbitrary plugin ZIP execution. If uploads are added: type/content/size/filename validation, no
unsafe extraction, path-traversal prevention, safe storage.

## Logging & audit
- Structured logs; **no** passwords, tokens, broker secrets, or sensitive financial credentials.
- Append-only `AuditLog` for login/logout/failures, user/permission/subscription changes, strategy
  activation, broker connect/disconnect, config updates, live authorization, execution events,
  admin actions.

## Dependency security
Pinned dependencies, `pip-audit`, `npm audit`, `bandit`, `ruff`; software inventory + update policy.

## Deployment security
HTTPS via reverse proxy, firewall, DB not exposed publicly, secrets via env, backups protected
(see `deployment/`).
