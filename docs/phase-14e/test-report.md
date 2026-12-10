# Phase 14E — Test Report

## 1. Environment

- Windows development host, Python virtualenv in `backend/.venv`.
- Django test settings: `config.settings.testing` (test database created/destroyed per run).
- Frontend: React/TypeScript (`npm run typecheck`, `npm run build`).
- No production server, broker, ST service or real Telegram delivery was contacted.

## 2. Commands executed and results

```text
backend> python manage.py test apps.integration.tests.test_control_plane \
                              apps.integration.tests.test_api_control \
                              --settings=config.settings.testing
Ran 84 tests — OK

backend> python manage.py test --settings=config.settings.testing
Ran 574 tests in 11.608s — OK

backend> python manage.py check
System check identified no issues (0 silenced).

backend> python manage.py makemigrations --check --dry-run
No changes detected

frontend> npm run typecheck
exit code 0 — no errors

frontend> npm run build
✓ 89 modules transformed — built in 2.08s
```

Baseline before this phase was 490 tests; 84 new tests were added, none removed or skipped.
One existing assertion in `apps/permissions/tests/test_services.py` was updated from a hardcoded
permission count (13) to `len(PERMISSIONS)` because three permissions were added. This strengthens
the test against future drift; it does not relax it.

## 3. New test coverage

### Models / services — `test_control_plane.py`

Execution mode:
- ST defaults to LIVE/external/supports-live; index defaults to PAPER/no-live.
- Index cannot be switched to LIVE; unknown mode rejected; changes audited.

LIVE authorization:
- Request is PENDING and unusable by default.
- Paper-only strategy rejected; paper account rejected; unlinked strategy rejected; cross-owner
  account rejected.
- Manager without `live.authorize` cannot grant.
- Grant makes it usable; expired authorization unusable; past expiry rejected at grant.
- Revoked cannot be reused; self-approval blocked for non-superusers.
- Repeated request returns the existing active row; grant audited and notified once.

Lifecycle:
- Missing heartbeat ⇒ UNKNOWN (explicitly not STOPPED).
- Fresh heartbeat ⇒ RUNNING; duplicate sequence idempotent.
- Stale and disconnected thresholds; stopped heartbeat; disabled service.
- Invalid sequence/health rejected.
- Sync records DISCONNECTED once, HEARTBEAT_STALE once, and RECOVERED after recovery, each with one
  notification.
- Ingest failure notification deduplicated per distinct error.

Commands:
- Requires `integration.manage`; rejects non-allowlisted actions and out-of-range TTL.
- HEALTH_CHECK stays PENDING; dispatch raises `CommandExecutionDisabled`.
- LIVE START rejected without authorization, allowed with the service owner's authorization.
- LIVE service without account rejects LIVE actions.
- Idempotent creation returns the same command.
- Self-approval blocked; another approver succeeds.
- Expired approval fails and persists EXPIRED.
- Reject requires a reason; requester can cancel; outsider cannot.
- Sweep expires overdue commands; transitions audited.
- No `arguments`/`payload` attributes exist.

Notifications:
- `notify_once` deduplicates same key; distinct keys create separate events.

### API / RBAC — `test_api_control.py`

- Authentication required; owner sees only own services; manager sees all; cross-user detail 404.
- Health honest with no heartbeat/snapshot; dispatch flag false.
- Snapshot unavailable reason; available snapshot excludes `raw_payload`; unprotected warning.
- Health is scoped to the service's own endpoint (cross-strategy isolation).
- Events paginated (`count`, `limit`, `offset`).
- Service registration requires manage; execution mode derived (ST LIVE, index PAPER).
- Commands: owner forbidden; manager creates; idempotent 200; invalid action/ttl 400; missing
  service 404; LIVE start guards; self-approval 403; approver 200; expired 400 + EXPIRED; reject
  requires reason; cross-user cancel 404; list scoping.
- LIVE authorizations: request PENDING; index rejected; manager cannot grant; approver grants and
  revokes; list scoping.
- Execution modes: list; index→LIVE 400; unauthorized change 403.
- Trading accounts: owner forbidden; manager creates; duplicate 400; own-only listing; secrets in
  request payload ignored; responses contain no password/secret/token/api_key strings.

## 4. Regression coverage

- Existing 490 tests pass unchanged except the permission-count assertion above.
- Snapshot ingestion, adapter bridge, observability, reconciliation, paper execution, risk,
  instances, subscriptions, auth and plugin suites all pass.
- Frontend typecheck and production build pass; the UI was not modified in this phase.

## 5. Not tested / not verifiable locally

- Any real ST service interaction, systemd unit, Ubuntu host, broker API or Telegram message.
- Production PostgreSQL behaviour and multi-worker throttling.
- Command transport (not implemented).
- Load/concurrency beyond the approval `select_for_update` path.
- Security scanning/VAPT; this was a code-level security review only.
