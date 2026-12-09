# UI Design Correction — Report

**Trigger:** the first redesign shipped a permanent wide sidebar and a generic
dark administration layout. The reference dashboard supplied afterwards called for a light,
card-based fintech workspace with compact top navigation.

**Scope:** frontend presentation only. No backend, API, auth, RBAC, entitlement, plugin, strategy or
execution code changed.

---

## 1. What the reference established

- Light grey canvas with white, evenly rounded cards.
- Compact single-row navigation: brand left, centred pill tabs with a dark active pill, controls right.
- Three-column workspace: chart + activity left, portfolio summary centre, transactions right.
- Charts and counters embedded in cards, not decorative panels.
- Muted labels, strong numeric hierarchy, restrained borders and shadows.

## 2. Implemented direction

| Reference trait | Implementation |
|---|---|
| Light canvas | `--bg: oklch(0.972 0.005 265)`; light is now the default theme (dark only on explicit choice) |
| White rounded cards | `Panel`/`MetricCard`/`ChartCard` use `rounded-2xl`, `shadow-sm`, 20px padding, `overflow-hidden` |
| Compact top nav | `AppShell` rewritten: 64px sticky bar, brand, centred pill group with dark active pill, theme/bell/avatar, hamburger panel below 1024px |
| Three-column workspace | `xl:grid-cols-[1.3fr_1fr_0.9fr]`; collapses to 2 columns at `md`, single column below |
| Rich widgets | Cumulative realized-P&L area chart, daily realized columns, activity heatmap, strategy bars, exposure donut, transactions, notifications, health, risk |
| Dark parity | Same layout and hierarchy; `--action` inverts to near-white so the active pill and primary button stay legible |

Accent was moved from teal to indigo (`oklch(0.52 0.19 275)`) with a near-black action colour, so the
workspace reads as a product rather than a Django admin theme.

## 3. Dashboard composition (implemented)

**Left column**
1. Portfolio activity — cumulative realized P&L with 1M/3M/1Y/All range pills.
2. Trading activity — 7×12 heatmap of paper orders by weekday and two-hour IST block.
3. Top strategies — ranked cards plus a realized-P&L bar list.

**Centre column**
4. ShareMarket account — total value (honestly unavailable), plan, running instances, realized
   total/today, unrealized, open positions, exposure allocation bar.
5. ST Daily Touch — LIVE badge, instance/health state, explicit "position visibility not exposed".
6. Index Average — PAPER badge, index-only position count, index-only realized P&L.

**Right column**
7. Transactions — recent paper orders with notional value and fill ratio.
8. Notifications — unread only.
9. Execution health — API, database, reconciliation, daily guardrail, exposure meter.
10. Risk state — daily-loss usage.

**Lower row**
11. Open positions 12. Recent trades 13. Daily realized P&L chart 14. Exposure donut
15. Recent risk decisions.

## 4. Defects found during visual review (and fixed)

| # | Defect | Cause | Fix |
|---|---|---|---|
| 1 | Active navigation pill invisible | `bg-action` was not in the generated CSS: the dev server had started before the Tailwind palette was extended | Restarted the dev server and verified `getComputedStyle` returns `oklch(0.235 …)`; also killed a stale Vite process that held port 5173 |
| 2 | Index Average page showed portfolio-wide positions/exposure | Reused `summary` instead of strategy-scoped values | Computes index-only positions, cost basis, realized-today and unrealized |
| 3 | Zero-value daily-P&L bars rendered 2px stubs | `Math.max(2, …)` on every bar | Bar chart now uses a real zero baseline; zero days render nothing |
| 4 | Status chips showed `NOT_INITIALIZED` | Raw enum rendered | `StatusChip` humanises labels (`Not initialized`) |
| 5 | Transaction column showed quantities, not money | Rendered filled/quantity only | Shows notional (`price × filled`) with fill ratio in the sub-line |
| 6 | Strategy/status filters stretched full width | `w-full` in the control base beat the caller's `w-44` | Width helper: full width unless the caller passes a `w-*` utility |
| 7 | Sort indicator looked like a colon | `↕` at 0.7em | `↑ / ↓ / ⇅` at 0.8em |
| 8 | Table header corners escaped rounded cards | `Panel` lacked clipping | `overflow-hidden` on the card |
| 9 | Unrealized P&L displayed `0.00` when marks were missing | API returns `"0"` plus `priced: false` | Shows `—` with "Marks unavailable" when `priced` is false |
| 10 | Two-column form pages had stretched empty cards | grid default `stretch` | `items-start` on broker/admin/security/profile grids |

## 5. Visual verification performed

Browser: **agent-browser 0.45.0** driving headless Chromium, authenticated as a local-only demo user.

| Resolution | Files |
|---|---|
| 1440 desktop | `docs/ui/screenshots/dashboard-1440-light.png`, `dashboard-1440-dark.png` |
| 1024 tablet | `dashboard-1024-light.png` |
| 768 tablet | `dashboard-768-light.png` |
| 390 mobile | `dashboard-390-light.png` |
| Pages (light, 1440) | `strategies-1440-light.png`, `st-live-1440-light.png`, `index-paper-1440-light.png`, `active-trades-1440-light.png`, `trade-history-1440-light.png` |
| Secondary pages (dark) | inspected brokers and admin plans in the browser; layout and tokens matched |

Checks performed while viewing the rendered UI:

- Light and dark themes on the dashboard; theme persisted across reload with no flash.
- Active navigation pill correct on every route tested (dashboard, strategies, live, trading).
- Navigation collapses to a hamburger panel below 1024px; panel groups, LIVE/PAPER tags and
  "Soon" markers all render.
- Tables scroll horizontally on mobile rather than breaking layout.
- No fabricated values: unavailable portfolio value, missing marks and unexposed ST positions show
  `—` with an explicit reason.
- Paper vs LIVE badges remain visually distinct on every trading surface.

## 6. Honest data statement

The screenshots were produced against a **local-only demo dataset** (paper orders, two instances and
an active plan) created through the application's own models. The UI renders only what the API
returned. The demo account is removed after capture; the seed recipe is documented in
`docs/ui/qa_seed_local.py`.

No historical portfolio-value series exists in the backend, so the performance chart plots
**cumulative realized P&L from closed paper trades**, and says so in the subtitle and footnote. Total
portfolio value is shown as unavailable because no broker account API is connected.

## 7. Verification commands (executed)

```text
frontend> npm run typecheck   → no errors
frontend> npm run build       → production build succeeded
browser  > dashboard, catalogue, ST LIVE, Index PAPER, active trades, trade history
           at 1440 / 1024 / 768 / 390, light; dashboard also dark
```

## 8. Limitations

1. The reference image arrived after the first pass, so one correction cycle was required.
2. Metrics use the system font stack (no webfont dependency added).
3. The performance line cannot show total portfolio value or unrealized history — the backend exposes
   neither, and none is invented.
4. Very large tables rely on pagination, not virtualisation.
5. Screenshots are static; interactive states (hover, focus, dropdowns) were checked in the browser
   but are not captured frame-by-frame.
