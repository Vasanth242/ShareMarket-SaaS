# Phase 13 Security Review

## Verified preflight

- Development CSRF: Vite origins (`localhost:5173`, `127.0.0.1:5173`, 5174 equivalents) are in
  `CSRF_TRUSTED_ORIGINS`; production reads the environment list and remains strict. CSRF is not
  disabled.
- Login identifier: email, implemented as `authenticate(username=email)`. The built-in user model
  requires the username to equal the email (lowercase) for frontend login; `RegisterSerializer`
  does this. `createsuperuser` prompts separately, so the operator must set both to the email or
  update the user.
- Registration 400: serializer validation; the frontend now surfaces the first validation detail.
  Passwords require 12+ characters, non-common, non-numeric and not too similar; email must be
  valid/unique.
- CORS: development permissive by design; production strict. Refresh cookie remains
  HttpOnly/SameSite=Strict/path-scoped; CSRF cookie readable for the header.
- IDOR/ownership: API ownership tests continue to return 404 for foreign objects.

## Changes

- Password change revokes all outstanding refresh tokens via SimpleJWT
  `OutstandingToken`/`BlacklistedToken`, clears the refresh cookie, and audits
  `auth.password_changed`.
- Access tokens remain valid until their 15-minute expiry (JWT limitation; documented).
- Daily-loss guardrail persists risk decisions and rejection codes; exits remain exempt.
- No secrets/credentials are logged; audit metadata excludes sensitive values.

## Residual risks (not fixed)

- LocMem throttling is per-process; multi-process deployments need a shared cache.
- Audit retention/tamper resistance is incomplete (append-only DB records, no hash chain/retention
  policy).
- Broker encryption key is co-located with app config in development; external KMS recommended.
- No dependency vulnerability audit/VAPT was performed. `pip check` reports no broken requirements.
- SQLite concurrency limits; no full concurrent risk isolation claim.
- No real broker/live path exists.
