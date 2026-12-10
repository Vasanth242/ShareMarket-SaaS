# Phase 14E — Completion Report

**Scope:** backend control-plane foundation for the externally executed ST Daily Touch strategy.
No production system was contacted, no command was executed, no LIVE trading was activated, and the
frozen frontend was not modified.

---

## 1. Files created and modified

### Created — application

| File | Purpose |
|---|---|
| `backend/apps/integration/authorization.py` | Execution-mode policy, LIVE authorization lifecycle |
| `backend/apps/integration/lifecycle.py` | Service registration, heartbeats, derived status, lifecycle events |
| `backend/apps/integration/commands.py` | Allowlist, state machine, guards, idempotency, expiry, disabled dispatch |
| `backend/apps/integration/alerts.py` | Deduplicated ingestion-failure notifications |
| `backend/apps/integration/serializers.py` | Safe read/create serializers |
| `backend/apps/integration/views.py` | RBAC + ownership-scoped APIs |
| `backend/apps/integration/urls.py` | `/api/v1/integration/...` routes |
| `backend/apps/integration/throttles.py` | Per-user command throttle |
| `backend/apps/integration/migrations/0002_strategyexecutionmode_tradingaccount_and_more.py` | New models |
| `backend/apps/integration/migrations/0003_execution_mode_policy.py` | ST LIVE / others PAPER backfill |
| `backend/apps/integration/migrations/0004_alter_servicelifecycleevent_event_type.py` | Heartbeat-stale event choice |
| `backend/apps/integration/management/commands/expire_service_commands.py` | Expiry sweep |
| `backend/apps/integration/management/commands/sync_service_health.py` | Derived-state sync |
| `backend/apps/integration/tests/test_control_plane.py` | 47 service/model tests |
| `backend/apps/integration/tests/test_api_control.py` | 37 API/RBAC tests |
| `docs/phase-14e/` (11 files) | Audit, architecture, model, auth, command, API, security, notifications, tests, deployment, report |

### Modified

| File | Change |
|---|---|
| `backend/apps/integration/models.py` | Added control-plane models; heartbeat-stale event type |
| `backend/apps/notifications/services.py` | Added `notify_once()` deduplicated helper |
| `backend/apps/permissions/management/commands/seed_rbac.py` | Added 3 permissions and role mappings |
| `backend/config/urls.py` | Included integration routes |
| `backend/config/settings/base.py` | Added `integration_commands` throttle rate |
| `backend/apps/integration/management/commands/ingest_st_snapshot.py` | Notify on ingestion failure |
| `backend/apps/accounts/tests/base.py` | Test RBAC fixture mirrors new permissions |
| `backend/apps/permissions/tests/test_services.py` | Permission-count assertion derives from seed list |

No frontend file changed. No ST, broker, strategy, execution, risk or entitlement **logic** changed.

## 2. Database models and migrations

New: `TradingAccount`, `StrategyExecutionMode`, `LiveAuthorization`, `ExternalService`,
`ServiceHeartbeat`, `ServiceLifecycleEvent`, `ServiceCommand`.

Constraints include: unique trading-account ref per user; one ACTIVE authorization per
user+strategy+account; unique service name per owner; idempotent heartbeat sequence; unique command
correlation; unique `(service, action, idempotency_key)`.

Migrations are additive. `0003` backfills policy; strategies created later get a policy lazily.

## 3. API endpoints implemented

```
GET    /api/v1/integration/services/
POST   /api/v1/integration/services/                    (manage)
GET    /api/v1/integration/services/{id}/
GET    /api/v1/integration/services/{id}/health/
GET    /api/v1/integration/services/{id}/latest-snapshot/
GET    /api/v1/integration/services/{id}/events/
GET    /api/v1/integration/commands/
POST   /api/v1/integration/commands/                    (manage)
GET    /api/v1/integration/commands/{id}/
POST   /api/v1/integration/commands/{id}/approve/       (manage)
POST   /api/v1/integration/commands/{id}/reject/        (manage)
POST   /api/v1/integration/commands/{id}/cancel/
GET    /api/v1/integration/trading-accounts/
POST   /api/v1/integration/trading-accounts/           (manage)
GET    /api/v1/integration/live-authorizations/
POST   /api/v1/integration/live-authorizations/
POST   /api/v1/integration/live-authorizations/{id}/grant/   (live.authorize)
POST   /api/v1/integration/live-authorizations/{id}/revoke/  (live.authorize)
GET    /api/v1/integration/execution-modes/
POST   /api/v1/integration/execution-modes/{slug}/change/    (live.authorize)
```

## 4. RBAC and authorization rules

- `integration.view` — read own services/commands/accounts/authorizations (managers see all).
- `integration.manage` — register services, create accounts, request/approve/reject commands.
- `live.authorize` — grant/revoke LIVE authorization and change mode policy to LIVE.
- Seeded: super_admin all; platform_admin view+manage; user view.
- Object scoping via querysets; foreign ids return 404.
- LIVE is default-deny; expired/revoked are unusable; self-approval blocked for non-superusers.
- Index Average is hard-rejected for LIVE authorization and for LIVE mode policy.

## 5. Command lifecycle behaviour

- Fixed allowlist: START, STOP, RESTART, HEALTH_CHECK. No arguments, no shell.
- PENDING → APPROVED/REJECTED/CANCELLED/EXPIRED. Later states reserved for a future transport.
- Commands expire (default 10 min, max 60); expired commands cannot be approved.
- Idempotency key prevents duplicates; unique correlation per command.
- LIVE START/RESTART requires a usable authorization for the service owner's account.
- Approval and execution are separate; `dispatch_command()` always raises.
- Every transition writes a lifecycle event, an audit record and a deduplicated notification.

## 6. Tests added and results

- **84 new tests** across `test_control_plane.py` (47) and `test_api_control.py` (37).
- Result: `Ran 84 tests — OK`.
- Coverage: policy, LIVE auth expiry/revocation/self-approval, heartbeat thresholds and transitions,
  command guards/idempotency/expiry/separation, API authentication, ownership/cross-user, validation,
  pagination, secret-free responses, endpoint isolation, notification dedupe.

## 7. Existing regression results

```text
python manage.py test --settings=config.settings.testing   Ran 574 tests — OK
python manage.py check                                     No issues
python manage.py makemigrations --check --dry-run          No changes detected
npm run typecheck                                          exit 0
npm run build                                              89 modules — OK
```

Baseline was 490 tests; 84 added, none removed or skipped. One assertion was updated to derive the
expected permission count from the seed list.

## 8. Security findings

Implemented: default-deny LIVE, explicit expiry, revocation, separation of duties, allowlist,
idempotency, expiry, audit, rate limiting, 404 scoping, no credential fields, no raw payloads/paths,
sanitized errors, dispatch disabled.

Open before production (documented in `security-review.md`):
1. Command transport is designed but not implemented (blocked on separate approval).
2. Health/expiry sweeps must be scheduled on the Django host.
3. Throttling uses local-memory cache; production needs a shared cache.
4. Telegram connector is absent.
5. SQLite single-writer limitation; PostgreSQL is the production target.

No VAPT or production security testing was performed or claimed.

## 9. Deferred functionality

- Command dispatch and any production operation.
- Command transport (queue/socket/mTLS) implementation.
- Telegram delivery channel.
- Integration UI (Phase 14G) and reconciliation views (14F).
- Scheduled timer configuration (commands exist, scheduling is deployment work).
- Heartbeat publication from the ST adapter (currently derived from snapshot ingest).

## 10. Production deployment prerequisites

See `deployment-prerequisites.md`. Minimum: migrate, run `seed_rbac`, schedule expiry/health/ingest
commands, register account+service+endpoint, request/grant a short-lived authorization, use a shared
cache, and obtain explicit approval before enabling any transport.

---

## Status classification

| Item | Status |
|---|---|
| Control-plane models, services, APIs, RBAC, tests | **Implemented and tested locally** |
| Command transport, Telegram channel, scheduled timers | **Designed but not implemented** |
| Database migration, RBAC seeding, service registration, timers | **Requires production deployment** |
| Command dispatch, LIVE execution, transport enablement | **Requires explicit approval** |
| Ubuntu/ST/broker/PostgreSQL/multi-worker behaviour | **Not verified** |

**Phase 14E ends here.** No production system was modified. LIVE execution remains external and
inactive from ShareMarket. Phase 14F, deployment and any command execution require explicit approval.
