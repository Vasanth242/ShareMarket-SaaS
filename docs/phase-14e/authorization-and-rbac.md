# Phase 14E — Authorization and RBAC

## 1. Permissions added

| Codename | Purpose | super_admin | platform_admin | user |
|---|---|---|---|---|
| `integration.view` | Read services, health, snapshots, events, commands (own scope) | yes | yes | yes |
| `integration.manage` | Register services, request/approve/reject commands, create trading accounts | yes | yes | no |
| `live.authorize` | Grant/revoke LIVE authorization, change execution-mode policy to LIVE | yes | **no** | no |

`seed_rbac` was extended; the test fixture `apps/accounts/tests/base.py` was updated to match.
Deployed environments must re-run `python manage.py seed_rbac` to create the three permissions and
extend existing roles.

Superusers implicitly hold every permission (`apps/permissions/services.user_permission_codenames`).

## 2. Endpoint permission matrix

| Endpoint | Method | Permission | Ownership |
|---|---|---|---|
| `integration/services/` | GET | integration.view | own; `integration.manage` sees all |
| `integration/services/` | POST | integration.manage | owner = caller |
| `integration/services/{id}/` | GET | integration.view | scoped queryset |
| `.../health/`, `.../latest-snapshot/`, `.../events/` | GET | integration.view | scoped |
| `integration/commands/` | GET | integration.view | own requests; manager sees all |
| `integration/commands/` | POST | integration.manage | service must be visible |
| `.../approve/`, `.../reject/` | POST | integration.manage | scoped |
| `.../cancel/` | POST | integration.view | requester or manager |
| `integration/trading-accounts/` | GET/POST | view / manage | own accounts only |
| `integration/live-authorizations/` | GET/POST | integration.view | own; `live.authorize` sees all |
| `.../grant/`, `.../revoke/` | POST | live.authorize | any record |
| `integration/execution-modes/` | GET | integration.view | all policies |
| `.../{slug}/change/` | POST | live.authorize | policy service re-validates |

## 3. Object-level rules

- Services and commands use scoped querysets; a foreign object returns **404**, not 403, to avoid
  existence leaks.
- Trading accounts are always filtered to `user=request.user`, even for managers.
- Live authorizations are visible to their beneficiary; approvers with `live.authorize` see all.
- A manager cannot grant a LIVE authorization (lacks the codename); an approver cannot approve
  their own authorization unless superuser.

## 4. LIVE authorization semantics

- Default: **NOT authorized** (no row).
- PENDING, REVOKED and expired rows are unusable.
- `usable_authorization(user, strategy, account)` additionally requires the account to be active
  and environment LIVE.
- Revoked rows cannot be re-granted; a new request is required.
- Authorization belongs to the trading identity (service owner). A LIVE START/RESTART command
  checks the **service owner's** usable authorization, not the operator's.
- The existing running ST service is never assumed authorized.

## 5. Execution-mode enforcement

- `StrategyExecutionMode` is server-side. The API accepts only a `mode` value and re-validates
  support; `index-avg` can never become LIVE.
- Instance creation still rejects `execution_mode=LIVE` (Phase 13 rule unchanged).
- There is no endpoint or UI path that turns a PAPER strategy into LIVE execution.

## 6. Auditability

Every mutation writes an `AuditRecord`:

`integration.execution_mode.changed`, `integration.live_authorization.requested/granted/revoked`,
`integration.service.registered`, `integration.command.requested/approved/rejected/cancelled`.

Sanitisation is inherited from `apps/audit/services._scrub`, which redacts keys containing
password/secret/token/credential.

## 7. Rate limiting

`IntegrationCommandThrottle` — 30 requests/minute per user — is applied to command create,
approve and reject. Global `user` (3000/hour) and `anon` limits still apply.
