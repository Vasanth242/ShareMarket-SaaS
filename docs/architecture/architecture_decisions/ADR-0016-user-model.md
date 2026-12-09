# ADR-0016 — Built-in User + UserProfile (custom user model deferred)

**Status:** Accepted (Phase 3)

## Context
Email-based login is desired, but switching `AUTH_USER_MODEL` after migrations were applied is
disruptive and risks existing schema. The database is early and contains no user data, but a custom
user model would require resetting migrations.

## Decision
Use Django's built-in `auth.User` extended by a one-to-one `UserProfile` (display name, timezone).
Email login is implemented by storing a normalized (lowercased) email as the username at registration
and authenticating with `username=email`. Email/username uniqueness is enforced at registration.

## Consequences
- No migration reset; simpler, reversible foundation.
- Users created outside registration (e.g. `createsuperuser`) must use their username to log in unless
  it equals their email.
- A future migration to a custom user model remains possible but is a deliberate, documented change.
