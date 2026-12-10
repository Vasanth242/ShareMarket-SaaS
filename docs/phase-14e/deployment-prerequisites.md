# Phase 14E — Deployment Prerequisites

This phase was developed and validated **locally only**. Nothing below was executed against the
Ubuntu server, `st-trader.service`, `st-market-session.service`, `auth.py` or any broker.

## 1. Database

1. Apply migrations: `python manage.py migrate` (adds `integration.0002`–`0004`).
   - Additive models only; no destructive change to existing tables.
   - Rollback strategy: deploy the previous application version and leave the new tables in place.
     Dropping them is not required and would discard audit history.
2. Back up the SQLite/PostgreSQL database before migrating.
3. PostgreSQL remains the production target; SQLite should not be used for multi-worker production.

## 2. RBAC

Run `python manage.py seed_rbac` after deployment. It is idempotent and will:
- create `integration.view`, `integration.manage`, `live.authorize`;
- extend `super_admin` (all three), `platform_admin` (`view` + `manage`) and `user` (`view`);
- assign `super_admin` to existing superusers.

Assign `live.authorize` explicitly to any operational role that should approve LIVE access. It is
intentionally not granted to `platform_admin`.

## 3. Scheduled jobs (Django host)

| Job | Command | Suggested cadence | Purpose |
|---|---|---|---|
| Command expiry | `python manage.py expire_service_commands` | every 1–5 min | mark stale PENDING/APPROVED EXPIRED |
| Health sync | `python manage.py sync_service_health` | every 30–60 s | stale/disconnected/recovered events + notifications |
| Snapshot ingest | `python manage.py ingest_st_snapshot` | every 30–60 s | existing 14D read-only ingest |

Use systemd timers or cron on the Django host. These do not contact the ST service.

## 4. Service registration (per environment)

1. Create a `TradingAccount` with `environment=LIVE`, a safe `external_ref`, and the ST strategy
   linked. Do not store credentials.
2. Register the `ExternalService` with `strategy=st-daily-touch`, the trading account, a safe
   `host_ref`, and the heartbeat interval.
3. Link the Phase 14C `IntegrationEndpoint` used by the adapter, so snapshots appear on
   `/latest-snapshot/` and health.
4. Request and grant a `LiveAuthorization` (beneficiary ≠ approver unless superuser) with a short
   expiry.

Registration does not authorize execution and does not start anything.

## 5. Adapter / ST host (unchanged)

- The existing read-only spool directory (`ST_INTEGRATION_SPOOL_DIR`, default
  `/var/lib/st-integration`) and file names must remain as implemented in Phase 14D.
- **Do not** write commands into the spool.
- **Do not** add an HTTP control endpoint on the ST host.
- Heartbeats: a future adapter change may publish a control-plane heartbeat; until then service
  status is derived from snapshot ingest heartbeats and lifecycle events. Missing heartbeat is
  reported as UNKNOWN.

## 6. Command transport (blocked on separate approval)

Before any command execution:
1. Approve a transport (restricted local queue + HMAC dispatcher, or mTLS if hosts split).
2. Create the root-owned directory/socket and a least-privilege dispatcher.
3. Define HMAC key rotation and mTLS certificate management.
4. Add acknowledgement/failure recovery semantics.
5. Implement and test `dispatch_command` with explicit feature flags.

Until then `dispatch_command()` raises by design and there is no endpoint that can invoke it.

## 7. Notifications

- In-app records work with the existing database.
- Telegram requires: bot token in secret storage, a `TelegramNotificationChannel`, per-user chat
  id preferences, and delivery rows for `channel="telegram"`. Not implemented.

## 8. Monitoring and security

- Ship `apps.api` and `apps.notifications` logs to the existing log pipeline.
- Use a shared cache (Redis) for throttling in production; the current local-memory cache is
  per-process.
- Review the `integration.*` audit records and open reconciliation issues regularly.
- Keep `live.authorize` limited to the smallest possible set of users.

## 9. Go-live checklist (for the later LIVE phase, not this one)

- [ ] Migrations applied and verified on a staging copy
- [ ] `seed_rbac` executed; role assignments reviewed
- [ ] Scheduled expiry/health/ingest jobs running and alerting
- [ ] Service + account + authorization registered
- [ ] Snapshot freshness and heartbeat visible in the API
- [ ] Transport approved, implemented, tested and feature-flagged
- [ ] Rollback plan exercised
- [ ] Explicit written approval for LIVE operation
