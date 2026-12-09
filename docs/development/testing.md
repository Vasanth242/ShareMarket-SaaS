# Testing Strategy

Testing is mandatory; a feature is not complete until automated tests pass. CI runs on Windows and
Linux.

## Layers
### Unit
Auth, permissions, subscription logic, config validation, strategy adapters, broker adapters, risk
controls, execution/trade/order state, worker lifecycle, utilities.

### Integration
API, DB, auth, RBAC, subscriptions, broker adapters, strategy plugins, worker integration, execution
orchestration.

### Strategy regression
Deterministic fixtures + recorded broker/market-data responses; compare original vs integrated
behavior for parity. **Requires original source (currently BLOCKED).**

### Broker
Mocks/simulated responses only. **No real orders.**

### Execution
Duplicate prevention, idempotency, partial fills, rejections, cancellations, modifications, timeout
handling, reconciliation, risk rejection.

### Security
Unauthorized access, IDOR/BOLA, cross-user, subscription bypass, RBAC bypass, input validation, XSS,
CSRF, SSRF, rate limiting, secret leakage (see `../security/security_testing.md`).

### Frontend
Auth, routing, permission guards, API error handling, forms, strategy config, tables, navigation,
empty/loading states.

### Cross-platform
Run on Windows and Linux in CI.

### E2E (simulated)
Register → login → subscribe → connect (simulated) broker → configure → paper activate → execute →
monitor trade/order → stop → logout.

## Tooling
- Backend: `pytest` + `pytest-django`; coverage gate.
- Frontend: `vitest` + Testing Library; basic component/route tests.
- E2E: Playwright (optional) against a simulated environment.

## Rules
- Never claim a test passed without running it.
- Never use real credentials or place real orders.
- Report results honestly, including failures and limitations.
