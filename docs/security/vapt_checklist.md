# VAPT Checklist (verification aid — not a security guarantee)

> This checklist supports manual verification. Completing it does **not** mean the platform is
> VAPT-proof. Independent assessment is out of scope here.

## Authentication & session
- [ ] Password hashing verified (Argon2/PBKDF2); salt present.
- [ ] Login rate limiting + lockout verified.
- [ ] No user enumeration in login/reset.
- [ ] Access token short TTL; refresh rotation + blacklist verified.
- [ ] Refresh cookie: httpOnly, Secure, SameSite=Strict.
- [ ] Logout invalidates refresh; cookie cleared.
- [ ] Suspended account blocked on existing sessions.

## Authorization
- [ ] Every owned object enforces ownership (trades, orders, configs, instances, brokers,
      notifications, subscriptions, profile, execution records).
- [ ] IDOR/BOLA attempts return 403/404.
- [ ] Admin endpoints require admin roles.
- [ ] Entitlement + subscription expiry enforced server-side.
- [ ] Frontend-only hiding is not the only control.

## Injection & input
- [ ] ORM-only; no interpolated raw SQL.
- [ ] Serializers validate types/ranges/required.
- [ ] Strategy config validated against schema.
- [ ] Broker responses validated; timeouts handled.

## Web protections
- [ ] CSRF on cookie-auth endpoints.
- [ ] XSS: React escaping; no unsafe HTML from user data.
- [ ] CSP + security headers present.
- [ ] SSRF allowlist; internal/metadata blocked.

## Secrets & data
- [ ] Secrets not in repo/logs/API responses.
- [ ] Broker creds encrypted at rest; key separate from DB.
- [ ] Masking verified (display only).
- [ ] No secrets in frontend state beyond masked hints.

## Execution safety
- [ ] Paper default; live disabled by default.
- [ ] Live requires authorization record + master switch.
- [ ] Risk gate enforced centrally.
- [ ] Idempotency + duplicate prevention verified.
- [ ] Broker timeout → UNKNOWN + reconcile (no blind retry).
- [ ] No auto-resume of live after crash.

## Dependencies & config
- [ ] `pip-audit` / `npm audit` clean of known Critical/High (or documented).
- [ ] Debug off in production; CORS restricted; DB not public.
- [ ] HTTPS via reverse proxy.

## Audit & logging
- [ ] Security events audited (auth, admin, subscription, broker, config, live authz, execution).
- [ ] Logs redact secrets.
