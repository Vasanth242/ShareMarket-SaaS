# Trading Platform — Frontend

React + TypeScript + Vite foundation for the multi-strategy trading SaaS, following the approved
Phase 1 dark-theme-first design system.

## Run

```bash
npm install
npm run dev        # http://localhost:5173 (proxies /api and /health to Django on :8000)
npm run build      # production build
npm run typecheck
```

## What exists (Phase 2)
- App shell: sidebar navigation + topbar, matching the Phase 1 design direction.
- Routing for all primary and admin sections. Unbuilt sections render an explicit placeholder
  stating the phase they arrive in — no fake functionality.
- Centralized API layer (`src/api/client.ts`) with timeouts and a normalized `ApiError` shape.
- Async hook + loading/empty/error states.
- Health integration: the Dashboard calls the backend readiness and liveness endpoints.
- Theme tokens in `src/index.css` + `tailwind.config.js` (same OKLCH palette as `design-prototype`).

## Not present (by design)
- No authentication, RBAC, subscriptions, broker connections, strategy execution or trading.
- The Phase 1 `design-prototype/` is preserved untouched as the approved design reference.
