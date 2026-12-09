# ADR-0004 — JWT access-in-memory + refresh cookie

**Status:** Accepted

## Context
SPA needs authentication without exposing tokens to XSS via localStorage, and without CSRF
weaknesses.

## Decision
SimpleJWT: short-lived access token held in memory; refresh token in `httpOnly; Secure;
SameSite=Strict` cookie with rotation + blacklist; CSRF protection on the cookie-based refresh
endpoint.

## Consequences
- No long-lived secrets in JS-accessible storage.
- Requires refresh-on-load UX and proper CSRF handling.
- MFA extension point (TOTP) retained.
