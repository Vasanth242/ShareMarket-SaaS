# 09 — Security and RBAC

## 1. Verified existing controls (reuse, do not duplicate)

- JWT access in memory, refresh in HttpOnly/SameSite=Strict cookie, rotation + blacklist.
- `IsAuthenticated` default; central RBAC (`Permission`/`Role`/`UserRole`); wildcard for superuser.
- Object-level ownership helpers returning 404 for foreign objects.
- Central entitlement service with date-derived validity.
- Broker credentials Fernet-encrypted; production key required; never serialized.
- Audit records with key scrubbing; notifications.
- Development CSRF trusted origins; production strict.

## 2. New security requirements

| Requirement | Design |
|---|---|
| Tenant isolation | Every live row carries `account.user`; all queries filter by request user unless scoped role |
| Trading-account access | `TradingAccount.user` + optional `AccountAccess` (future multi-user) |
| Admin access | `integration.admin`, `admin.audit.view`, superuser only |
| Entitlements | Read endpoints require the instance's strategy entitlement for the requesting user |
| Service-to-service auth | mTLS + HMAC body signature + timestamp/replay window; local mode uses filesystem ACL |
| Read-only credentials | Adapter has no broker credentials; Django has none in 14B |
| Secrets | No tokens/passwords in logs, DB payloads, API responses, or frontend |
| Snapshot integrity | SHA-256 of canonical payload; sequence monotonicity; schema version pin |
| Replay protection | Reject snapshot from future (>300 s), duplicate sequence with different hash |
| Rate limiting | DRF throttles on integration reads; separate scope |
| Input validation | Strict schema, max sizes, Decimal parsing, symbol allowlist pattern |
| Admin audit | Every admin/integration config change recorded |
| HTTPS | Nginx TLS only; HSTS in production |
| Local protection | Adapter user cannot read token file; Django never mounts ST directory in 14B/14E |
| XSS/CSRF | Existing protections; read-only UI |

## 3. Threat model additions

| Threat | Impact | Mitigation |
|---|---|---|
| Malicious local process forges snapshot | False positions shown | HMAC + mTLS or filesystem ACL; Django verifies |
| Replay of old snapshot | Stale shown as current | Sequence + timestamp + hash; freshness labels |
| Adapter compromised | Data exfiltration | No secrets in scope; read-only allowlist |
| Django compromised | Could read snapshots | No broker creds/tokens present in Django |
| Privilege escalation via API | Cross-tenant data | Ownership filters + tests |
| Log injection | Audit corruption | Structured logging, escaping, scrub |
| Token leakage via error | Credential exposure | Safe error envelope; adapter never outputs tokens |

## 4. RBAC matrix

| Role | integration.view | trades.view | integration.admin | admin.audit.view |
|---|---|---|---|---|
| Standard user | own | own | no | no |
| Platform admin | yes | yes | no (default) | yes |
| Super admin | yes | yes | yes | yes |

## 5. Non-negotiable rules

1. ShareMarket never stores or reads the ST access token.
2. No endpoint can mutate ST or broker state.
3. Missing data is never rendered as zero or "matched".
4. Live mode is disabled platform-wide in this phase; no code path enables it.
5. All new permissions are seeded explicitly; no implicit grants.

## 6. Residual risks (documented, unresolved)

- Local root compromise defeats file ACLs.
- Snapshot authenticity depends on key custody for push mode.
- No WAF/VAPT performed.
- Audit retention/tamper resistance remains incomplete (append-only DB only).
