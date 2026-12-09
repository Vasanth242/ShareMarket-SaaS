# UI Design

## Direction
Professional trading SaaS. **Product register** — the interface is an instrument, not a marketing
surface. Dark-theme-first, dense but uncluttered, high information density, clear hierarchy.
No decorative gradients, glassmorphism, or generic card grids.

Since no prior "approved direction" existed in-repo, this document *establishes* the direction
(per user choice to use the design skill). Composition follows the work:

| Surface | Composition |
|---|---|
| Dashboard | **Monitor** — status boards, metrics, feeds |
| Trades / Orders / History | **Compare** — dense tables, stable scanning lanes |
| Strategy Config | **Configure** — grouped settings, validation, commit area |
| Admin | **Monitor + Operate** — tables, queues, health |

## Information architecture
Primary nav: Dashboard, Strategies, Active Trades, Orders, Trade History, Broker Connections,
Profiles & Configurations, Subscriptions, Notifications, Security, Profile.
Admin group: User Management, Roles & Permissions, Strategy & Plugin Management, Subscription
Management, Audit Logs, System Monitoring, Platform Settings.

## Screen specs
### Dashboard (Monitor)
- Platform/global status strip; subscribed strategies + execution status; active instances;
  active trades; daily P&L; total P&L; paper vs live status; broker connectivity; recent orders/trades;
  notifications; strategy + execution health; risk indicators.

### Strategy Catalogue
- Strategy name, description, version, status, subscription status, availability, user access,
  execution status, paper/live availability, health.

### Strategy Dashboard
- Status, config summary, execution mode, market status, signals, positions, trades, orders, SL,
  targets, trailing stops, P&L, execution history, alerts, worker health, broker status.

### Strategy Configuration (Configure)
- Schema-driven form (from JSON Schema), validation messages, required/optional, numeric limits,
  preview, save/update/reset, profile selection, paper-safe defaults.

### Active Trades / Orders / Trade History (Compare)
- Financial tables with tabular numerals; status chips with text (+ icon), P&L with sign + color;
  filters; pagination; empty/loading/error states.

### Broker Connections
- Broker, connection status, auth status, credential status (masked), last connection, token expiry,
  test/disconnect/reauthorize. **No secrets ever displayed** (masked only).

### Subscriptions
- Plans, available strategies, status, start/expiry, renewal, access status.

### Security / Profile
- Profile info, password management, MFA extension point, session info, account activity, security
  alerts.

### Admin
- Users, subscriptions, strategies, workers, broker health, execution activity, errors, audit logs,
  resource monitoring, security events, platform settings.

## States (every screen)
Loading, empty, error, success, disabled, overflow — designed, not an afterthought.

## Simulation labeling
The prototype uses **mock data only** and shows a persistent "Simulated data — demo prototype" banner.
No broker connection, no orders, no live trading.

## Verification (Phase 1)
- `design-prototype` production build: **passed** (`vite build`, 51 modules).
- TypeScript check: **passed** (`tsc --noEmit`, 0 errors).
- Design skill `check.mjs`: **0 FAIL, 0 WARN** across token files (12 OKLCH colors, 0 hex).
  **Limitation:** the checker did not measure the 18 `.tsx` component files (utility classes/tokens
  applied in JSX). Those were reviewed manually against the token set; no automated component-level
  contrast measurement was performed. No browser-rendered screenshot verification was done in this
  environment.
