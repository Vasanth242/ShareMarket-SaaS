# ADR-0017 — Subscriptions with derived entitlements and date-computed validity

**Status:** Accepted (Phase 4)

## Context
Users must obtain access to individual strategy products; access must expire even if no background
worker runs; the domain must stay independent of strategy execution and future billing.

## Decision
- `SubscriptionPlan` (config) → `Subscription` (user↔plan, status, start/expiry) →
  `StrategyEntitlement` (user↔strategy, derived from the subscription).
- Entitlements are derived and kept in sync by the lifecycle service, never created by users.
- Validity is **computed from dates + subscription flags** by the central entitlement service; a
  background sweep is optional housekeeping only.
- One ACTIVE entitlement per (user, strategy) via a partial unique constraint; conflicts rejected.
- Admin plan/subscription operations are RBAC-gated (`admin.plans.manage`,
  `admin.subscriptions.manage`).

## Consequences
- Correct expiry without Redis/Celery.
- Future modules call one entitlement service (documented, not yet wired).
- Slightly more logic to reconcile stale stored status; handled in the service.
- No payment/billing; plan prices are configuration only.
- Auditing is logger-based until a DB audit table exists.
