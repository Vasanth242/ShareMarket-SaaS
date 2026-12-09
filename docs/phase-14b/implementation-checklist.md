# Implementation Checklist (future phases)

Ordered tasks. None are executed in 14B. Each block requires approval.

## 14C — Database + ledger (COMPLETE)
- [x] Create `apps/integration` with models from `05` (no behaviour yet).
- [x] Add `IntegrationEndpoint`, `IntegrationHeartbeat`, `IntegrationSnapshot`.
- [x] Add `ExternalPosition`, `ExternalOrder`, `ExecutionEvent`.
- [x] Add `ReconciliationRun`, `ReconciliationIssue`, `RiskEvent`, `ServiceHealth`.
- [x] Constraints/indexes; money as `DecimalField(20,4)`; nullable fills.
- [x] Append-only service design (no update/delete path).
- [x] Idempotent ingest + ledger tests (16 integration tests).
- [x] `notifications.NotificationDelivery` + dedupe service (7 notification tests).
- [x] Migration check (SQLite dev), full suite 474 OK.
- [ ] `TradingAccount`, `StrategyExecutionMode`, `LiveAuthorization` (deferred to 14E/14H).
- [ ] `LivePositionSnapshot`, `TradeFill`, `StopLossProtection`, `TargetExecution` (deferred until
      broker-verified data exists in 14F).
- [ ] Seed `integration.view` / `integration.admin` permissions (14E).

## 14D — Adapter (COMPLETE, local only)
- [x] Scaffold `integration_adapter/` (separate package, no Django import).
- [x] Implement allowlist reader, schema v1, atomic publish, sha256, sequence.
- [x] Implement redaction and exclusion of token paths.
- [x] Add corrupt/partial file handling.
- [x] systemd unit + timer templates documented (not installed).
- [x] Tests: parser, atomic write, permissions, corrupt input, no secrets (15 tests).
- [x] Django bridge + `ingest_st_snapshot` command + observation-only LIVE runtime (28 integration
      tests, 4 ST runtime tests).
- [ ] Telegram notification channel (deferred to 14E/14G).
- [ ] Relationship mapping from `tool_positions_today.json` schema across ST versions (open).

## 14E — Django integration APIs
- [ ] Ingest service (verify schema/hash/sequence/timestamp; single transaction).
- [ ] Normalizer → positions/orders/protection rows.
- [ ] Read endpoints from `08`; auth + entitlements + ownership.
- [ ] Staleness computation and freshness fields.
- [ ] Tests: auth, RBAC, pagination, tenant isolation, stale, duplicate, tamper.
- [ ] Confirm no POST/PUT/PATCH/DELETE endpoints exist.

## 14F — Reconciliation
- [ ] Implement checks from `07` (ingest-time + scheduled).
- [ ] Persist runs/issues; idempotent issue updates.
- [ ] Ownership attribution logic.
- [ ] Tests for every status and the five mandatory scenarios.
- [ ] Verify no repair path exists.

## 14G — Dashboard
- [ ] Add `/live` route + navigation entry.
- [ ] Position table/detail with strategy vs broker SL separation.
- [ ] Risk panel with non-dismissable critical banners.
- [ ] Freshness labels; no stale-as-live rendering.
- [ ] Paper/live separation in `/trades` and `/history`.
- [ ] Typecheck/build; component tests.

## 14H — Security/ops
- [ ] HMAC/mTLS, replay window, rate limits.
- [ ] Log scrubbing + secret scan test.
- [ ] Audit coverage for admin/integration actions.
- [ ] Hardening review; no VAPT claim.

## 14I — Deployment validation
- [ ] Staging deploy; systemd units; nginx TLS.
- [ ] Backup + restore test; reboot test.
- [ ] Resource check on 1 vCPU/1 GB; document limits.
- [ ] Rollback drill.

## 14J — Shadow
- [ ] Run read-only alongside live ST for N sessions.
- [ ] Compare snapshot vs broker vs ST logs manually.
- [ ] Parity/divergence report.

## 14K — Cutover readiness
- [ ] Evidence review; open-risk sign-off.
- [ ] Go/no-go report.

## 14L — Live cutover (only if approved)
- [ ] Explicit written approval; operator present.
- [ ] Flat/EOD handover or reconciled state.
- [ ] No parallel execution; rollback proven.
