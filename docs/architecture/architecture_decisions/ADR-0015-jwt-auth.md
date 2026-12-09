# ADR-0015 — JWT authentication with refresh-in-cookie

**Status:** Accepted (Phase 3)

## Context
The SPA needs authentication that resists XSS token theft and CSRF, without persistent token storage.

## Decision
- SimpleJWT access token (15 min) held **in memory**; refresh token (7 days) in an
  `httpOnly; Secure; SameSite=Strict` cookie scoped to `/api/v1/auth/`.
- Refresh rotation + blacklist (`token_blacklist`), logout invalidation.
- Cookie-based `refresh`/`logout` are `csrf_protect`-wrapped and require `X-CSRFToken`.
- Refresh/logout accept form/multipart parsers so CSRF can read the request.

## Consequences
- No tokens in JS-readable persistent storage; CSRF protected.
- Requires frontend and API to be **same-site** (dev proxy in development; reverse proxy in prod).
- Password change does not revoke existing access tokens (short TTL mitigates).
- Rate limiting uses LocMem cache (per-process) until a distributed cache is adopted.
