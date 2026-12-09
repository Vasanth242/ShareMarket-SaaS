# Coding Standards

## General
- Clean, readable, maintainable; avoid duplication; no giant files/functions; no unnecessary
  abstractions; no circular dependencies.
- Meaningful names; explicit types where the stack supports it.
- Comments only where logic isn't self-evident.

## Backend (Python/Django)
- Separation: API (serializers/views) → services (business logic) → models. No business logic in
  views; no strategy logic in platform core.
- ORM only; no interpolated raw SQL.
- All money/quantity as `Decimal`.
- Exceptions: don't swallow; log with context; never leak secrets in errors.
- Every user-owned object access goes through authorization helpers.
- Strategy code only via the plugin contract + injected `StrategyContext`.

## Frontend (React/TS)
- Components small and reusable; feature-based folders; API via a service layer.
- Server state via TanStack Query; client state via Zustand; no `any` where avoidable.
- Follow the design system tokens; implement all 9 component states.
- Accessible: semantic HTML, focus-visible, labels, keyboard paths.

## Config & paths
- Env variables, centralized settings; `pathlib`; no OS-specific paths or shell in logic.

## Security
- Validate at boundaries; never trust client IDs; mask secrets; no secrets in logs/commits.

## Git
- Small, focused commits; descriptive messages; no secrets; review before merge.
