# Phase 14E — Data Model

All models live in `apps/integration/models.py`. Migrations: `0002` (models), `0003` (policy
backfill), `0004` (lifecycle event choices). No existing Phase 14C model was duplicated except a
deliberate control-plane heartbeat (see §3).

## 1. TradingAccount

| Field | Type | Notes |
|---|---|---|
| id | UUID | PK |
| user | FK User | Owner |
| name | Char(150) | Display |
| external_ref | Char(100) | Safe identifier (e.g. broker client code) |
| broker | choice | ZERODHA / SIMULATED / OTHER |
| environment | choice | PAPER / LIVE |
| is_active | bool | Default true |
| strategies | M2M Strategy | Which strategies may use the account |
| metadata | JSON | Non-secret operational metadata |
| created_at / updated_at | datetime | |

Constraints: unique `(user, external_ref)`. Index `(user, is_active)`.
**No credential, password, token or secret field exists.** API input never accepts them.

## 2. StrategyExecutionMode

One row per strategy (OneToOne). Fields: `mode` (PAPER/LIVE), `supports_live`, `execution_location`
(INTERNAL/EXTERNAL), `reason`, `updated_by`, timestamps.

Policy is enforced in `authorization.set_strategy_mode`:
- LIVE requires `supports_live` and rejects paper-only slugs (`index-avg`).
- Every change writes an `AuditRecord` and a deduplicated notification.
- Migration 0003 backfills existing strategies; new strategies receive a policy lazily.

## 3. LiveAuthorization

| Field | Type | Notes |
|---|---|---|
| user | FK User | Beneficiary |
| strategy | FK Strategy | PROTECT |
| trading_account | FK TradingAccount | PROTECT |
| status | choice | PENDING / ACTIVE / REVOKED / EXPIRED / DENIED |
| granted_by / granted_at | FK User / datetime | Approver and time |
| expires_at | datetime | Required for authorization to be usable |
| revoked_at / revoked_by | datetime / FK User | |
| reason | Char(255) | |
| metadata | JSON | Non-secret |

Constraints: partial unique `(user, strategy, trading_account)` where status = ACTIVE.
Methods: `effective_status(at)` treats ACTIVE past `expires_at` as EXPIRED; `is_usable(at)`.

Rules enforced in services:
- account must belong to the user, be active, environment LIVE, and be linked to the strategy;
- strategy must support LIVE (never `index-avg`);
- only `live.authorize` holders grant/revoke;
- self-approval rejected unless the approver is a superuser;
- revocation is terminal for that row (a new request is required);
- max expiry 30 days, must be in the future.

## 4. ExternalService

Fields: `owner`, `name`, `strategy`, `trading_account` (nullable), `execution_mode`,
`host_ref` (safe label, no paths), `heartbeat_interval_seconds` (5–3600, default 30),
`adapter_version`, `is_enabled`, `reported_state` (UNKNOWN/RUNNING/STOPPED/DEGRADED/DISCONNECTED),
`endpoint` (nullable FK to Phase 14C `IntegrationEndpoint`), `metadata`, timestamps.

Constraint: unique `(owner, name)`. Index `(owner, is_enabled)`.

## 5. ServiceHeartbeat

Control-plane heartbeat: `service` FK, `sequence`, `captured_at`, `received_at`, `health`
(OK/DEGRADED/STALE/STOPPED/UNKNOWN), `adapter_version`, `diagnostics` JSON.

Constraint: unique `(service, sequence)` — idempotent ingest. Diagnostics are never serialized by
the API.

**Why a second heartbeat model:** `IntegrationHeartbeat` is tied to an ingest endpoint and payload
hash; it answers “did a snapshot arrive?”. `ServiceHeartbeat` answers “is the external process
alive, and what version is it?” without requiring a snapshot. Merging them would couple
process liveness to snapshot delivery and break the “missing heartbeat ≠ stopped” rule.

## 6. ServiceLifecycleEvent

Append-only: `service`, `event_type` (REGISTERED, HEARTBEAT, STARTED, STOPPED, DEGRADED,
DISCONNECTED, HEARTBEAT_STALE, RECOVERED, HEALTH_CHECK, COMMAND_REQUESTED/APPROVED/REJECTED/
CANCELLED/FAILED), `actor`, `occurred_at`, `result`, `correlation_id`, `error_summary`
(sanitized), `metadata`. No update/delete path is exposed.

## 7. ServiceCommand

| Field | Notes |
|---|---|
| service, action | START / STOP / RESTART / HEALTH_CHECK only |
| requested_by, requested_at | Requesting operator |
| expires_at | Default +10 min; 60 s – 60 min |
| state | PENDING, APPROVED, REJECTED, DISPATCHED, ACKNOWLEDGED, RUNNING, SUCCEEDED, FAILED, EXPIRED, CANCELLED |
| approved_by / approved_at | Separation of duties |
| completed_at, rejected_reason, reason | |
| live_authorization | Evidence used for LIVE START/RESTART |
| correlation_id | Unique |
| idempotency_key | Unique per `(service, action, key)` when non-empty |
| result, error_summary | Sanitized; `result` is not exposed by the API |

There is deliberately **no arguments/payload field**: commands cannot carry arbitrary input.

## 8. Data-integrity invariants

1. NULL means unknown; no requested quantity is promoted to a fill.
2. `broker_verified_sl` remains distinct from `strategy_sl`.
3. Snapshot ingestion and execution ledger behaviour is unchanged (Phase 14C/14D).
4. A command row is a request, never proof of execution.
5. A heartbeat row is evidence of liveness, never proof that trading is active.
