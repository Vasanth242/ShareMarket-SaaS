# Trading Platform — Design Prototype

A **mockup-only** React + TypeScript + Vite prototype of the multi-strategy trading SaaS UI.

> **Simulated data only.** No broker connection, no orders, no live trading, no credentials.
> A banner is shown across the app to make this explicit.

## Run

```bash
npm install
npm run dev      # http://localhost:5174
npm run build    # production build check
npm run typecheck
```

## Scope
Implements representative screens with mock data:
Dashboard, Strategy Catalogue, Strategy Dashboard/Config, Active Trades, Orders, Trade History,
Broker Connections, Profiles & Configurations, Subscriptions, Notifications, Security, Profile, and
the admin set (Users, Roles & Permissions, Strategy & Plugin Mgmt, Subscription Mgmt, Audit Logs,
System Monitoring, Platform Settings).

## Design tokens
Defined in `src/index.css` (CSS custom properties, OKLCH) and `tailwind.config.js`. See
`../docs/ui/design_system.md`.

## Notes / divergences from production
- Uses lightweight inline SVG charts (no external chart lib) to keep the prototype dependency-light;
  the production frontend will use Recharts.
- Routing/state are local; production uses the real API + TanStack Query/Zustand.
- MFA, live trading, and broker actions are visual only.
