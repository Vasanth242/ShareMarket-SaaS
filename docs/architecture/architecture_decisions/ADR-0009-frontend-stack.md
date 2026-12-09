# ADR-0009 — Frontend stack

**Status:** Accepted

## Context
Need a maintainable, permission-aware SPA with financial tables/charts and a professional UX.

## Decision
React + TypeScript + Vite + Tailwind CSS; TanStack Query for server state, Zustand for client state;
React Router with auth/permission guards; TanStack Table for financial tables; Recharts for charts;
a custom design-system component layer.

## Consequences
- Strong typing and reusable components.
- Design system maintained in-repo (see `docs/ui/`).
- Avoid heavy UI kits; build tokens/components to the approved direction.
