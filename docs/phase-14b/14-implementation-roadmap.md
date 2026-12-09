# 14 — Implementation Roadmap

Each phase requires explicit approval; none begins automatically.

## 14B — Architecture and specification (this phase)
- Objective: documents only.
- Deliverables: `docs/phase-14b/*`.
- Tests: documentation consistency review.
- Acceptance: all 15 docs + README + diagram + checklist; no code changes.
- Approval: required before 14C.

## 14C — Database and execution ledger
- Objective: PostgreSQL models, migrations, append-only ledger, idempotency.
- Files: new app `apps/integration/` (models/services/admin), migrations, tests.
- Depends on: 14B approval.
- DB: additive models; no data migration of ST files.
- Tests: constraints, unique keys, immutability, duplicate handling.
- Acceptance: migrations apply on SQLite (dev) and PostgreSQL (staging); ledger rejects duplicates.
- Rollback: reversible migrations; feature flags off.
- Approval: required.

## 14D — Read-only ST integration adapter
- Objective: separate collector process + snapshot contract.
- Files: new top-level `integration_adapter/` (not under `backend/apps`), systemd unit template,
  tests.
- Depends on: 14C schema.
- Tests: allowlist, redaction, atomic publish, corrupt input, permission denial.
- Acceptance: adapter runs on staging, produces valid snapshots, cannot read tokens.
- Rollback: stop unit; no ST change.
- Approval: required.

## 14E — Django integration APIs
- Objective: read-only ingest + endpoints from `08`.
- Files: `apps/integration/{views,serializers,urls,services}`; permissions seed.
- Tests: auth, RBAC, tenant isolation, schemas, pagination, staleness.
- Acceptance: endpoints work with recorded snapshots; no command endpoints.
- Approval: required.

## 14F — Reconciliation engine
- Objective: read-only checks/statuses from `07`.
- Tests: every issue code, T1/partial/ambiguous/cancel scenarios.
- Acceptance: no repairs; issues persisted; dashboard summary correct.
- Approval: required.

## 14G — React unified dashboard
- Objective: `/live` page + risk panel + freshness labels.
- Files: `frontend/src/features/integration/*`, services, routes.
- Tests: typecheck/build, component tests, empty/error/stale states.
- Acceptance: no stale-as-live rendering; paper/live separation.
- Approval: required.

## 14H — Security and operational hardening
- Objective: mTLS/HMAC, rate limits, audit, secret scanning, log scrubbing.
- Tests: replay, forged snapshot, tenant escape, token-leak assertions.
- Acceptance: security checklist pass; no VAPT claim.
- Approval: required.

## 14I — PostgreSQL and Linux deployment validation
- Objective: staged deployment, backups, restore, reboot, rollback.
- Acceptance: documented evidence; ST untouched.
- Approval: required.

## 14J — Controlled shadow operation
- Objective: run integration alongside live ST read-only for N sessions; compare.
- Acceptance: no divergence unaccounted; parity report.
- Approval: required.

## 14K — Cutover readiness assessment
- Objective: evidence review; open risks; go/no-go.
- Acceptance: signed readiness report; unresolved items listed.
- Approval: required.

## 14L — Separate LIVE cutover approval
- Objective: authority handover (only if ever desired).
- Requires: explicit written approval, operator present, flat-state or reconciled handover.
- Acceptance: no duplicate execution; rollback proven.

## Cross-phase rules

- No phase may enable ShareMarket LIVE before 14L approval.
- No phase may modify ST source or runtime files.
- Every phase keeps PAPER behavior regression-green.
