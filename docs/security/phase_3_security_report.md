# Phase 3 — Security Report

**Scope:** authentication, RBAC, object-level authorization, isolation, login security.
**Important:** This is an internal implementation/security test report. It is **not** a VAPT
assessment and does not claim the system is vulnerability-free.

## Implemented controls
| Control | Status |
|---|---|
| Password hashing (Django default) | Implemented |
| Password validation (min 12, similarity, common, numeric) | Implemented |
| JWT access in memory (SPA), refresh in httpOnly cookie | Implemented |
| Refresh rotation + blacklist + logout invalidation | Implemented |
| Refresh/logout CSRF (`csrf_protect` + `X-CSRFToken`) | Implemented |
| Secure cookie flags (Secure in prod, SameSite=Strict, httpOnly) | Implemented |
| CORS allowlist (credentials) | Implemented |
| RBAC (roles/permissions, server-side) | Implemented |
| Object-level authorization helpers + demo | Implemented |
| Login/registration rate limiting (LocMem) | Implemented (per-process; see limits) |
| Generic auth errors (no enumeration) | Implemented |
| Inactive account rejection | Implemented |
| No secrets/tokens/passwords in logs or API bodies | Implemented + tested |
| Consistent JSON error shape, no traceback leakage | Implemented + tested |

## Automated security tests (executed)
All 69 backend tests pass (`manage.py test --settings=config.settings.testing`). Security-relevant:
- Unauthenticated access to protected endpoints → 401.
- Invalid/expired/invalid-signature token → 401.
- Successful login returns access + sets httpOnly refresh cookie; refresh token absent from body.
- Invalid credentials and unknown user return the same generic 401.
- Inactive user cannot authenticate.
- Refresh rotates the token; reusing a rotated token is rejected; missing cookie rejected.
- Logout clears cookie and blacklists; subsequent refresh rejected.
- CSRF: refresh without `X-CSRFToken` → 403; with valid token → 200.
- RBAC: normal user denied admin endpoints (403); permitted admin allowed (200).
- Role assignment requires `admin.roles.manage`; normal users cannot modify their own roles.
- Non-superuser cannot grant/remove `super_admin`; cannot modify superuser accounts.
- Admin cannot deactivate own account.
- IDOR/BOLA: user cannot fetch another user's profile by id (404); nonexistent id → 404.
- Responses contain no `password`/token/internal fields.
- CORS: allowed origin reflected; disallowed origin has no allow header.
- Security headers present (`X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`).
- Login throttling returns 429 after the configured rate.

## Known limitations / residual risks
- Rate limiting uses **LocMem cache** (per process). Multi-process/prod deployments need a shared
  cache (e.g. Redis) for effective throttling. Documented, not implemented.
- Access tokens are **not** revoked on password change; they remain valid until expiry (15 min by
  default). Mitigated by short TTL. A token-version/denylist mechanism is future work.
- Session/cookie security depends on the SPA and API being **same-site** (dev proxy; reverse proxy in
  production). Cross-site cookie delivery is intentionally not supported.
- No MFA yet (extension point only).
- No audit-log persistence yet (Phase later); auth events are logged, not stored in an audit table.
- No automated dependency scan executed in this phase; `pip-audit`/`npm audit` run in CI config.
- Linux/Docker not executed in this phase; Windows only.
