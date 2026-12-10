# Phase 14E — Discovery Audit

Date: 2026-12-10. Repository state inspected before any change (no implementation
was started until this audit was complete).

## 1. Existing integration capabilities

| Capability | Where | Reality |
|---|---|---|
| Read-only adapter | `integration_adapter/` | Standalone Python; allowlisted JSON reads; atomic spool publish; no network, no Django, no ST imports |
| Ingestion | `apps/integration/services.py` | `ingest_snapshot` validates schema/size/order/duplicates, applies positions, records heartbeat, append-only |
| Snapshot bridge | `apps/integration/adapter_bridge.py` | Reads `latest.json`, verifies snapshot id/sequence, requires `execution_mode == LIVE`, strategy `st-daily-touch` |
| Read-only status | `apps/integration/observability.py` | Derived integration status; `commands_enabled: False` |
| Ingest command | `ingest_st_snapshot` | Manual pull→ingest; no schedule |
| Models (14C) | `apps/integration/models.py` | Endpoint, snapshot, heartbeat, external positions/orders, execution events, reconciliation, risk events, service health |
| ST plugin | `apps/strategy_st` | Paper engine + read-only external runtime dispatch; never imports ST modules |
| Index plugin | `apps/strategy_index` | PAPER only |

## 2. Missing API capabilities (before this phase)

- No `apps/integration/urls.py`, `views.py` or `serializers.py`.
- No service/health/snapshot/event/command endpoints at all.
- No service ownership or control-plane model.
- No explicit LIVE authorization record; LIVE was only rejected in `instances.services.create_instance`.
- No command model, allowlist, approval, expiry or idempotency.
- No API-level integration permissions.
- No rate limit specific to privileged integration operations.

## 3. Existing service-health information

- `IntegrationHeartbeat` records ingest sequence, captured time, age, health and payload hash.
- `observability.integration_status()` derives snapshot freshness (LIVE/DELAYED/STALE/UNKNOWN).
- `ServiceHealth` is a generic append-only log with no service FK.
- **Gap:** no control-plane heartbeat (adapter version, diagnostics, expected interval), no
  registered service entity, no lifecycle events, no distinction between “no heartbeat” and “stopped”.

## 4. Authorization and permission architecture

- Central RBAC: `Permission` / `Role` / `RolePermission` / `UserRole`.
- `apps/permissions/services.py` is the only permission evaluator (superuser implicit).
- `HasRequiredPermissions` DRF class reads `view.required_permissions`.
- Object ownership via `get_owned_object_or_404` (404 rather than 403 to avoid existence leaks).
- Entitlements via `apps/subscriptions/entitlements.is_entitled`, computed from dates.
- Seeded codenames (before): 13, none integration-related.
- Test fixture `apps/accounts/tests/base.py` duplicated the codename list — updated in this phase.

## 5. Missing lifecycle-management capabilities

- No external service registration/ownership.
- No heartbeat ingestion for service status (only snapshots).
- No lifecycle event history.
- No command request/approval/cancel, no state machine, no expiry.
- No declared execution-mode registry; ST “LIVE” existed only as snapshot `execution_mode` and docs.
- No LIVE authorization (grant/expiry/revocation/audit).

## 6. Security risks identified

| Risk | Severity | Note |
|---|---|---|
| Turning the snapshot spool into a command channel | Critical | Would allow unauthenticated remote command injection |
| Treating a running ST process as “authorized” | High | Running ≠ authorized; explicit records required |
| Missing heartbeat reported as STOPPED | Medium | Misleading operators; must be UNKNOWN |
| Frontend-only mode enforcement | High | Mode must be server-side policy |
| Arbitrary command arguments / shell | Critical | Excluded by design: fixed verbs only, no args field |
| Replayed/duplicated commands | High | Needs idempotency + expiry + unique correlation |
| Secret leakage in API errors or serializers | High | Explicit field lists; no raw payloads/diagnostics |
| Cross-user service/command access | High | Ownership scoping with 404 |

## 7. Proposed implementation plan

1. Models: `TradingAccount`, `StrategyExecutionMode`, `LiveAuthorization`, `ExternalService`,
   `ServiceHeartbeat`, `ServiceLifecycleEvent`, `ServiceCommand` (+ migrations 0002–0004).
2. Services: `authorization.py` (policy, LIVE auth), `lifecycle.py` (heartbeats, status, events),
   `commands.py` (allowlist, state machine, expiry, idempotency, separation of duties).
3. API: `serializers.py`, `views.py`, `urls.py`, `throttles.py` under `/api/v1/integration/`.
4. Permissions: `integration.view`, `integration.manage`, `live.authorize` (seed + test fixture).
5. Notifications: `notify_once` using the existing delivery ledger; service/command/auth/ingest events.
6. Tests: control-plane services, API/RBAC/ownership, notifications, isolation.
7. Docs: this set. No production contact, no command execution.

## 8. Files modified / created

See `phase-14e-completion-report.md` §1 for the authoritative list.

## 9. Explicit non-goals

- No ST import, no broker call, no token access, no SSH, no systemd change, no LIVE activation.
- No frontend change (UI frozen).
- No command transport implementation; design only.

## 10. Audit conclusion

The ingestion/read-model foundation is sound and reusable. The missing layer was ownership,
declared execution mode, explicit LIVE authorization, service lifecycle and a secure command
*record* lifecycle. All were implemented as backend-only additions; execution remains external.
