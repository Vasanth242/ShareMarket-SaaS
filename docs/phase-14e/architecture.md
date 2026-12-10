# Phase 14E — Architecture

## 1. Position in the platform

```
ST service (Ubuntu, external, LIVE)
        │  read-only snapshot spool (14D)
        ▼
integration_adapter (standalone process)
        │  latest.json + snapshot-<seq>.json
        ▼
Django ingest (14C) ──► IntegrationSnapshot / ExternalPosition / ExecutionEvent
        │
        ├──► control plane (14E): ExternalService, ServiceHeartbeat,
        │                          ServiceLifecycleEvent, ServiceCommand,
        │                          TradingAccount, StrategyExecutionMode,
        │                          LiveAuthorization
        └──► read APIs /api/v1/integration/...
```

ShareMarket never becomes the ST execution engine. It observes, authorizes and (in a later,
separately approved phase) may request allowlisted lifecycle operations.

## 2. Components added

| Component | Responsibility |
|---|---|
| `authorization.py` | Declared execution mode policy; LIVE authorization request/grant/revoke; usability checks |
| `lifecycle.py` | Service registration, heartbeat recording, derived status, lifecycle events, transition sync |
| `commands.py` | Allowlisted command registry, state machine, guards, idempotency, expiry, disabled dispatch |
| `alerts.py` | Deduplicated, sanitized ingestion-failure notifications |
| `serializers.py` | Safe read/create representations (no raw payloads, diagnostics or credentials) |
| `views.py` | RBAC + ownership-scoped REST APIs |
| `urls.py` | `/api/v1/integration/...` routes |
| `throttles.py` | Per-user rate limit for privileged command operations |
| management commands | `expire_service_commands`, `sync_service_health` |
| migrations 0002–0004 | New models, policy backfill, lifecycle event choices |

## 3. Execution-mode boundary

- `StrategyExecutionMode` is a registry-level declaration: `mode`, `supports_live`,
  `execution_location`, `reason`, `updated_by`.
- Backfill: `st-daily-touch` → LIVE / supports_live / EXTERNAL; all others → PAPER / no live.
- Runtime instance mode (`StrategyInstance.execution_mode`) remains the per-instance execution
  boundary from Phase 13; LIVE instance creation is still rejected.
- Changing a policy to LIVE requires `live.authorize`, is audited and notified. `index-avg`
  cannot be changed to LIVE by policy or by API.

## 4. Authorization flow (LIVE)

```
request_live_authorization(user, strategy, account)  → PENDING
        │  permission: live.authorize, approver != beneficiary (unless superuser)
        ▼
grant_live_authorization                             → ACTIVE (+ expiry)
        │
        ├─ usable_authorization(...) true  → LIVE START/RESTART command may be requested
        └─ revoke_live_authorization        → REVOKED (never reusable)
```

Absence of a row, PENDING, REVOKED or expired ⇒ not authorized. Existing running ST service is
not implicitly authorized.

## 5. Command lifecycle (record only)

```
PENDING ──approve──► APPROVED ──(future transport)──► DISPATCHED ──► …
   │                    │
   ├──reject──► REJECTED├──cancel──► CANCELLED
   └──expire──► EXPIRED └──expire──► EXPIRED
```

- `dispatch_command()` always raises `CommandExecutionDisabled`.
- No shell, no HTTP control endpoint on the ST host, no arbitrary arguments.
- Commands are fixed verbs: START, STOP, RESTART, HEALTH_CHECK.
- LIVE START/RESTART requires a usable authorization for the **service owner's** account.

## 6. Service status derivation

```
disabled            → DISABLED
no heartbeat        → UNKNOWN   (explicitly not STOPPED)
age > 3× interval   → DISCONNECTED
age > 1.5× interval → STALE
heartbeat DEGRADED  → DEGRADED
heartbeat STOPPED   → STOPPED
heartbeat OK        → RUNNING
```

`sync_service_health` records HEARTBEAT_STALE / DISCONNECTED / DEGRADED / RECOVERED events with
deduplicated notifications. It never contacts the service.

## 7. Transport decision (designed, not implemented)

**Recommendation for the existing Ubuntu deployment: a restricted, root-owned local command queue
consumed by a small privileged dispatcher, not the snapshot spool.**

- Directory `/var/lib/st-integration/commands` owned by root, mode 0750, Django user in a
  write-only group; one file per command with a fixed JSON schema (`command_id`, `action`,
  `correlation_id`, `expires_at`, HMAC).
- `systemd.path` unit triggers a dispatcher that validates HMAC, allowlist, expiry and
  correlation, then maps the verb to the existing systemd unit. No shell interpolation.
- Alternative on the same host: Unix domain socket with `SO_PEERCRED` peer verification.
- If hosts split: mutual TLS (client certificate pinning) over a private network; never an
  unauthenticated HTTP control endpoint.

The snapshot spool stays read-only. It must not be repurposed as a command channel.

## 8. Data integrity rules preserved

- Broker-confirmed vs strategy-reported values remain separate columns.
- Missing quantities/prices stay NULL; no inference from requested quantities.
- Snapshot absence does not imply stopped; heartbeat absence does not imply stopped.
- Append-only execution ledger and event idempotency unchanged.
