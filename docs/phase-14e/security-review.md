# Phase 14E — Security Review

Scope: backend control-plane foundation. No production access, no VAPT, no penetration test, no
broker connectivity. This is a design/implementation review of what was added.

## 1. Threat model and mitigations

| Threat | Mitigation | Residual |
|---|---|---|
| Unauthenticated control endpoint on the ST host | No control endpoint exists; only Django REST under existing JWT auth | Transport still to be designed |
| Command injection / arbitrary shell | Fixed action allowlist; no arguments field; no subprocess code; `dispatch_command` always raises | None until a transport is approved |
| Spool repurposed as a command channel | Spool remains read-only ingest; documented prohibition | Operational discipline |
| Privilege escalation to LIVE | Separate `live.authorize`; server-side policy; `index-avg` hard-rejected; self-approval blocked for non-superusers | Superuser may self-grant by design |
| Running service assumed authorized | Authorization is an explicit row with expiry; commands check it | None |
| Replayed / duplicated command | Unique `correlation_id`; idempotency key per service+action; expiry; `select_for_update` on approval | None observed |
| Expired command executed later | Expiry checked at approval; sweep command marks EXPIRED; dispatch disabled | None |
| Cross-tenant data access | Scoped querysets; foreign ids return 404; trading accounts always owner-filtered | None observed |
| Secret leakage in API | Explicit serializer field lists; no raw snapshot, diagnostics, paths, command result; audit scrubber | None observed |
| Credential storage | No credential fields; create serializer ignores unknown fields (tested with `password`/`api_secret`) | None |
| Brute-force / abuse | Per-user throttle 30/min on command create/approve/reject; global limits | No distributed rate limit |
| Error information disclosure | Platform envelope with safe message + request id; unhandled errors logged server-side | None observed |
| Idempotency ledger duplication | Notifications deduplicated through `NotificationDelivery` | None |

## 2. Authorization decisions worth noting

1. **LIVE authorization belongs to the trading identity (service owner).** An operator holding
   `integration.manage` can request START on a service, but only if the owner has a usable
   authorization. This prevents operators from borrowing or bypassing account authority.
2. **Separation of duties** for command approval and LIVE authorization approval: requester cannot
   approve their own record unless they are a superuser.
3. **404 over 403** for foreign objects to avoid existence leaks.
4. **Mode policy is not per-request.** `execution_mode` is derived on service creation; the API
   cannot set it.
5. **Catalog strategy policy is global**, not per user. Per-user LIVE permission is represented by
   `LiveAuthorization`, not by changing the strategy policy.

## 3. Data-integrity protections

- Unknown values remain NULL; no fill inference from requested quantities.
- Broker-verified SL is a separate nullable column and is never populated from `strategy_sl`.
- Missing heartbeat ⇒ UNKNOWN; the API never reports STOPPED without evidence.
- Snapshot absence is reported as `available: false` with a reason.
- Execution ledger remains append-only; `record_event` idempotency unchanged.

## 4. Deliberately disabled

- `dispatch_command()` raises `CommandExecutionDisabled`.
- No `POST /commands/{id}/dispatch/` endpoint.
- No queued file writer, socket client, systemd call or subprocess.
- No Telegram send path.

## 5. Findings requiring attention before production

1. **Transport is unimplemented by design.** Production command execution requires a separately
   approved transport (restricted queue + HMAC dispatcher, or mTLS). Do not enable dispatch before
   that review.
2. **Scheduled health sync is manual.** `sync_service_health` and `expire_service_commands` must be
   scheduled (cron/systemd timer in the Django host) for stale/disconnected notifications to fire
   without manual runs.
3. **Rate limiting uses the local-memory cache** configured for development. Production should use a
   shared cache (Redis) for consistent throttling across workers.
4. **`live.authorize` is intentionally restricted to super_admin**; grant it deliberately to any
   additional operational role.
5. **SQLite** is a single-writer database; command approval concurrency is protected but throughput
   is limited. PostgreSQL is the documented production target.

## 6. Explicit non-claims

- No claim of production readiness, penetration testing, or compliance certification.
- No claim that Telegram delivery works (connector missing).
- No claim that the ST service has been authorized, restarted or contacted.
