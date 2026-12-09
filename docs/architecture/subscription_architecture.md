# Subscription & Entitlement Architecture

## Entities
- `SubscriptionPlan` — commercial definition; may include one or many strategies, price, duration.
- `Subscription` — a user's plan subscription; `status`, `start`, `expiry`, `renewal`.
- `StrategyEntitlement` — the effective **access unit**: user may use strategy X. Derived from plan
  or granted administratively. Independent of strategy implementation.
- `SubscriptionStatus` — `PENDING | ACTIVE | EXPIRED | CANCELLED | SUSPENDED`.
- Administrative override + suspension supported.
- Payment/billing entities are **extension points** (not implemented initially).

## Status transitions
`PENDING → ACTIVE → (EXPIRED | CANCELLED | SUSPENDED)`
`SUSPENDED → ACTIVE` (admin restore); `EXPIRED → ACTIVE` (renewal/extend).

## Enforcement (server-side, every access)
1. Authenticate → 2. account active → 3. permission → 4. **entitlement exists** →
5. subscription `ACTIVE` → 6. not expired → 7. strategy `AVAILABLE` → 8. config ownership →
9. broker connection (for execution) → 10. execution permission.

Any failure denies access, even if the UI would have shown the menu. Entitlement checks gate
strategy catalogue visibility, configuration, instance start, and execution.

## Strategy independence
Entitlements reference `plugin_id`/`Strategy`, never implementation internals. Adding a strategy only
adds catalogue + entitlement wiring.

## Diagram E — Subscription / entitlement flow

```mermaid
flowchart LR
    USR["User"] --> PLAN["SubscriptionPlan"]
    PLAN --> SUB["Subscription"]
    SUB --> ENT["StrategyEntitlement(s)"]
    ADMIN["Admin override"] -.-> ENT
    SUB -- status --> ST{"ACTIVE & not expired?"}
    SUB -- suspend --> SUSP["SUSPENDED"]
    ST -- yes --> ACCESS["Strategy access granted"]
    ST -- no --> BLOCK["Access denied"]
    RENEW["Renewal / extend"] -.-> SUB
    EXP["Expiry sweep (Celery)"] -.-> SUB
```

## Future commercial features (extension points only)
Payment gateway, invoices, coupons/promotions, trials, proration. Models designed so these can be
added without changing entitlement enforcement.
