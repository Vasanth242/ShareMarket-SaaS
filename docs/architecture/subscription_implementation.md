# Subscriptions & Entitlements — Implementation (Phase 4)

Implements the Phase 1 design (`subscription_architecture.md`). Independent of strategy
execution, brokers and trading.

## Domain model
- **Strategy** (`apps.catalog`, minimal product registry): `slug`, `name`, `is_available`. Not
  execution/plugin logic; Phase 5 extends strategy metadata separately.
- **SubscriptionPlan**: `slug`, `name`, `description`, `duration_days`, `price` (Decimal),
  `currency`, `is_enabled`, `strategies` (M2M → Strategy). Pricing is configurable; **no payment
  processing**.
- **Subscription**: `user`, `plan`, `status`, `start_at`, `expires_at`, timestamps. UUID PK.
- **StrategyEntitlement**: `user`, `strategy`, `subscription`, `status`, `effective_from`,
  `effective_until`. UUID PK.

Entitlements are **derived from subscriptions** (one per plan strategy). Administrators assign a
subscription; entitlements follow via the lifecycle service.

## Plan vs entitlement
A plan is configuration (what is sold). An entitlement is a user's actual granted access. They are
separate tables; entitlements are never created directly by users and always reference a source
subscription.

## Lifecycle & transitions
Stored `Subscription.status` ∈ `PENDING, ACTIVE, SUSPENDED, EXPIRED, CANCELLED`.
Allowed transitions (enforced in `apps.subscriptions.services`):

```
PENDING   → ACTIVE, CANCELLED
ACTIVE    → SUSPENDED, CANCELLED, EXPIRED
SUSPENDED → ACTIVE, CANCELLED, EXPIRED
EXPIRED   → ACTIVE            (renewal / administrative reactivation)
CANCELLED → (terminal)
```
`renew` extends `expires_at` (by `extend_days` or explicit `expires_at`) and sets the subscription
ACTIVE when transitioning from EXPIRED/SUSPENDED.

Every transition re-syncs entitlement status: ACTIVE→ACTIVE, SUSPENDED→SUSPENDED,
EXPIRED→EXPIRED, CANCELLED→REVOKED, PENDING→SUSPENDED.

## Effective status vs stored status
`Subscription.effective_status()` and the entitlement service compute the truth from **dates**
(`start_at`, `expires_at`) plus stored flags. Therefore:
- An `ACTIVE` subscription whose `expires_at` has passed is treated as **EXPIRED** even if no sweep
  ran.
- Expiry never depends on a background worker.

An optional `manage.py sweep_subscriptions` command syncs stored status for housekeeping; it is not
required for correctness.

## Central entitlement service (`apps.subscriptions.entitlements`)
Reusable by future modules:
- `is_entitled(user, strategy)` — bool.
- `get_entitlement(user, strategy)` — best matching entitlement.
- `get_entitlement_status(user, strategy)` — `{entitled, status, effective_*}`.
- `assert_entitled(user, strategy)` — raises `EntitlementError`.
- `list_entitlements(user)`.

Effective status values: `ACTIVE, PENDING, SUSPENDED, EXPIRED, REVOKED, UNAVAILABLE (strategy not
available), NONE`.
A user is entitled only when status is ACTIVE (dates valid, subscription active, strategy available).

## Overlap / renewal / continuity rules
- **One ACTIVE entitlement per (user, strategy)** enforced by a partial unique constraint.
- Creating a subscription whose strategy is already actively entitled for the user is rejected
  (`SubscriptionError` → HTTP 400).
- Stale `ACTIVE` entitlement rows (subscription expired/suspended) are downgraded automatically
  before creating a new grant, so renewals/re-grants don't hit the constraint.
- Renewal extends the same subscription (and its entitlements) rather than creating duplicates.
- Cancelled subscriptions are terminal; a new subscription is required.

## Database integrity
UUID PKs; `Decimal` prices; FK `PROTECT` for plan/strategy references; indexes on
`(user, status)`, `(status, expires_at)`, `(user, strategy, status)`; unique
`(subscription, strategy)`; partial unique ACTIVE `(user, strategy)`. Dates validated
(`expires_at > start_at`).

## API endpoints
User (authenticated):
| Method | Path |
|---|---|
| GET | `/api/v1/plans/` (enabled plans) |
| GET | `/api/v1/subscriptions/` (own) |
| GET | `/api/v1/subscriptions/<uuid>/` (own; else 404) |
| GET | `/api/v1/entitlements/` (own) |
| GET | `/api/v1/entitlements/<strategy_slug>/` (own; else 404) |

Admin (RBAC):
| Method | Path | Permission |
|---|---|---|
| GET/POST | `/api/v1/admin/plans/` | `admin.plans.manage` |
| GET/PATCH | `/api/v1/admin/plans/<uuid>/` | `admin.plans.manage` |
| GET/POST | `/api/v1/admin/subscriptions/` | `admin.subscriptions.manage` |
| GET | `/api/v1/admin/subscriptions/<uuid>/` | `admin.subscriptions.manage` |
| GET | `/api/v1/admin/subscriptions/<uuid>/entitlements/` | `admin.subscriptions.manage` |
| POST | `/api/v1/admin/subscriptions/<uuid>/{activate,suspend,cancel,expire,renew}/` | `admin.subscriptions.manage` |

## Workflows
- **User:** view plans, own subscriptions, effective status/validity/expiry, strategy access.
  Activation is administrative (no checkout).
- **Admin:** create/edit/enable/disable plans; assign subscriptions to users; activate, suspend,
  cancel, renew, expire; view entitlements.

## Audit
No persistent audit table exists yet. Administrative actions emit events via
`apps.core.audit.audit()` (structured logger). This is the integration point for a future DB-backed
audit log. Documented limitation.

## Future integrations (not implemented)
Strategy configuration endpoints, instance creation/start/stop, worker supervision and execution
safeguards must call `entitlements.is_entitled/assert_entitled` before acting.
