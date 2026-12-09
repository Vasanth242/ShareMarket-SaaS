# Threat Model

**Scope:** the multi-strategy trading SaaS platform (API, workers, broker integration, SPA, DB).
**Method:** STRIDE + OWASP Top 10 (2021) + OWASP API Security Top 10 (2023).
**Note:** This is a living model. It does **not** assert the system is secure or VAPT-proof.

## Assets
User credentials, broker API credentials/tokens, subscription/entitlement data, user strategy
configurations, trades/orders/positions/P&L, audit logs, encryption keys, private keys/secrets.

## Trust boundaries
1. Browser ↔ API (public).
2. API ↔ DB (trusted, internal).
3. API/workers ↔ broker & market-data providers (external, semi-trusted).
4. Worker process ↔ worker process / supervisor.
5. Admin UI ↔ admin endpoints (elevated).

## Threats (STRIDE → mitigations)
| Category | Threat | Mitigation |
|---|---|---|
| Spoofing | Credential stuffing / session theft | rate limiting, Argon2, refresh rotation+blacklist, httpOnly cookie |
| Tampering | Modify another user's order/config | object-level authz, user-scoped querysets, idempotency |
| Repudiation | Deny performing admin/live action | append-only audit log, actor + IP |
| Info disclosure | Leak broker secrets / cross-user P&L | encryption at rest, masking, no secrets in logs/API |
| DoS | Flood auth/execution endpoints | throttling, queue backpressure, worker leases |
| Elevation | Bypass entitlement to trade | server-side entitlement+risk+live gates |
| API1 BOLA | IDOR on trades/orders/instances | ownership checks on every object |
| API2 Auth | Weak token lifecycle | short access TTL, rotation, blacklist |
| API3 Data exposure | Over-broad serializers | explicit serializers, no secret fields |
| API4 Resource | Unbounded queries/pagination | pagination, limits, throttles |
| API5 BFLA | User hits admin endpoint | role checks enforced server-side |
| API8 Misconfig | Debug on, permissive CORS | hardened settings, environment separation |
| API9 Inventory | Unknown endpoints | versioned API inventory |
| API10 Unsafe consume | Malicious broker/MD response | adapter validation, timeouts |

## Key risks & residual risk
- **Live trading misuse** → mitigated by dual gate (authorization record + master switch) + risk
  gate; residual: operator misconfiguration.
- **Broker credential compromise** → encryption + key separation; residual: key custody.
- **SQLite write contention** → operational limitation, documented; migrate to Postgres under load.
- **Third-party SDK trust (kiteconnect)** → pinned, reviewed, isolated to adapters.

## Out of scope (for now)
Physical security, cloud IAM, payment PCI scope (not implemented), advanced market-data integrity.
