# Security Testing

All security tests use **simulated brokers** and test data. No real credentials or orders.

## Test matrix
| Area | Test | Expected |
|---|---|---|
| Authentication | invalid login, lockout/rate limit, token expiry, refresh reuse | denied correctly, no enumeration |
| Authorization | user A accesses user B's trade/order/config/instance (IDOR/BOLA) | 403/404, no leak |
| RBAC | user hits admin endpoints | 403 |
| BFLA | role escalation attempts | 403 |
| Entitlement | access strategy without active subscription; expired subscription | denied |
| Tenant isolation | cross-user query injection (`?user_id=`) | ignored/scoped |
| Object ownership | mutate/delete foreign object | denied |
| Input validation | malformed/oversized/typed-wrong payloads | 400, safe |
| XSS | stored/reflected payloads in config/notes | escaped, no execution |
| CSRF | cookie-auth POST without token | rejected |
| SSRF | user-supplied URL fields | blocked by allowlist |
| SQL injection | injection strings in filters | parameterized, no effect |
| Rate limiting | burst calls | throttled |
| Secrets | API responses/logs scanned | no secrets present |
| Live gating | attempt live order w/o authorization/master switch | blocked |
| File upload (if any) | bad type/size/name, traversal | rejected |

## Method
Automated (pytest + DRF APIClient, frontend tests) in CI; manual checks per
`vapt_checklist.md` during Phase 10.

## Reporting
Findings recorded with severity, location, evidence, remediation, status. **No claim of
vulnerability-free status.** Critical/High must be resolved before production readiness (Phase 13).
