# Phase 4 — Security Report (Subscriptions & Entitlements)

**Not a VAPT assessment.** Internal implementation/security testing only.

## Controls
| Control | Status |
|---|---|
| Server-side subscription/entitlement enforcement | Implemented (services + views) |
| User scoping of subscriptions/entitlements | Implemented (querysets + ownership helper) |
| Object-level access (other user's subscription → 404) | Implemented + tested |
| Admin RBAC for plans/subscriptions | Implemented (`admin.plans.manage`, `admin.subscriptions.manage`) |
| No user-facing create/modify subscription or entitlement endpoints | Implemented + tested |
| Status transitions validated server-side | Implemented + tested |
| Date validation (`expires_at > start_at`) | Implemented + tested |
| Duplicate active entitlement prevention | Implemented (partial unique + service check) + tested |
| Price changes restricted to plan managers | Implemented + tested |
| Strategy availability affects entitlement | Implemented + tested |
| Secrets/internal fields not exposed | Tested |
| Admin actions audited (logger integration point) | Implemented (no DB audit yet) |

## Executed security tests (all pass)
- User subscription isolation; other-user subscription detail → 404 (IDOR/BOLA).
- User entitlement isolation (scoped list).
- Unauthenticated access → 401.
- User cannot create subscriptions/entitlements (405) or call admin endpoints (403).
- User cannot change plan price (403) or extend expiry (403/404).
- Admin RBAC: normal user denied; platform_admin allowed.
- Invalid lifecycle transition rejected (400); invalid dates rejected (400).
- Disabled plan assignment rejected (400); duplicate entitlement rejected (400).
- Expired subscription is not entitled without any sweep.
- Suspended → not entitled; cancelled → revoked; unavailable strategy → not entitled.
- Action on missing subscription → 404.

## Limitations / residual risks
- No persistent audit log (logger only); DB audit planned.
- Overlapping entitlements across plans are rejected rather than merged; documented business rule.
- Plan disabling does not revoke existing subscriptions (only blocks new assignments).
- No payment/billing, no proration, no trials.
- Rate limiting/ auth limitations from Phase 3 remain (LocMem).
- Linux/Docker/CI not executed this phase.
