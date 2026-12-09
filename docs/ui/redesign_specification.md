# ShareMarket — UI/UX Redesign Specification

## 1. Audit (verified before redesign)

| Area | Before |
|---|---|
| Routes | 15 authenticated + 3 admin; 7 nav items were clickable placeholders |
| Theme | Dark only, hardcoded in `:root`; no switcher, no persistence, no `darkMode` config |
| Tokens | Colour only; no spacing/radius/shadow/type scale |
| Components | Single `ui.tsx` + `states.tsx`; no dialog, drawer, toast, pagination, sortable header, chart |
| Shell | Fixed sidebar (no collapse, no mobile nav), fake "Authenticated · API v1" indicator, hardcoded PAPER badge, stale phase banner |
| Dashboard | Six `"—"` placeholder tiles; "Foundation modules" marketing list |
| Charts | None; no dependency |
| Integration API | Not registered — no ST snapshot/position API |

### Problems addressed

1. Misleading dashboard → replaced with live values or honest `—` with a reason.
2. No theme choice → three-way theme with persistence and no flash.
3. Unusable mobile nav → slide-over drawer + hamburger.
4. No pagination/sorting → shared sortable `Th` and `Pagination`.
5. Unconfirmed destructive actions → `ConfirmDialog` on delete/disable/cancel.
6. Silent successes → toast provider.
7. Fake nav destinations → `planned` items render as non-clickable with a "Soon" chip; real routes use `PlannedPage` with a cross-link.
8. Inconsistent status semantics → central `STATUS_TONES` map; explicit `-soft` tokens (Tailwind cannot alpha-blend a `var()` colour).

## 2. Application shell

**Compact top navigation** (superseding the original wide sidebar, per the corrected direction):

- 64px sticky bar on a white surface, `max-width: 1440px` content.
- Left: brand mark + wordmark.
- Centre: pill navigation group (Dashboard, Strategies, Live, Trading, Account, Admin) with a dark
  active pill (`--action`); groups open compact dropdowns.
- Right: theme switcher, notification bell with unread count, user menu (profile, security,
  subscriptions, sign out).
- Below `1024px` the pill group collapses into a hamburger panel listing all groups, with LIVE/PAPER
  tags and non-clickable "Soon" items for unimplemented routes.
- The footer carries the execution-mode reminder: paper by default, ST LIVE runs externally.

## 3. Tokens

Defined twice in `src/styles/tokens.css` — `:root` (light) and `.dark`.

| Group | Tokens |
|---|---|
| Surface | `--bg --surface --surface-2 --surface-3 --overlay` |
| Line | `--border --border-strong` |
| Text | `--text --text-muted --text-subtle --text-inverse` |
| Brand | `--accent --accent-strong --accent-soft --accent-contrast` |
| Status | `--profit/--loss/--warn/--info/--neutral` + `-soft` variants |
| Elevation | `--shadow-xs…lg` |
| Radius | `--radius-sm…full` |
| Layout | `--sidebar-w`, `--sidebar-w-collapsed`, `--header-h`, `--content-max` |
| Type | `--font-sans`, `--font-mono`, size + weight helpers |

Light: soft grey canvas (`oklch(0.972)`), white cards, neutral borders, dark slate text, indigo
accent (`oklch(0.52 0.19 275)`), near-black action colour for primary buttons and the active nav pill.
Dark: `oklch(0.168)` base with elevated `0.208/0.248/0.288`, softened borders, light indigo accent,
and a near-white action colour so primary controls invert correctly.

**Semantic parity:** the same hue family carries the same meaning in both themes; only lightness
inverts. Status colours are never replaced by generic greys in dark mode.

## 4. Typography and density

- Sans for UI, mono + `tabular-nums` for every number (`--font-mono`, class `.num`).
- Page title `20px/600`, panel title `13px/600`, body `13–14px`, meta `11–12px`.
- Table row padding `10px/12px`; metric cards `16px` padding; section gaps `16px`; page blocks `16px`.
- P&L always signed (`+`/`−`) so direction never depends on colour alone.

## 5. Component inventory

| Component | Purpose |
|---|---|
| `Button` / `IconButton` | 5 variants, 2 sizes, min 36–44px targets |
| `Badge` / `StatusChip` / `ModeBadge` | Tone-mapped status; LIVE is the only red filled badge |
| `Field` / `TextInput` / `TextArea` / `Select` / `Checkbox` | Consistent control styling |
| `Panel` / `PageHeader` / `Section` / `Toolbar` | Layout scaffolding |
| `MetricCard` / `MetricTile` / `StatDelta` | KPI presentation |
| `Table` / `Th` (sortable) / `Td` / `EmptyRow` / `TableToolbar` / `Pagination` | Data grids |
| `useSortedRows` | Local sorting for fetched rows |
| `Banner` / `EmptyState` / `LoadingRows` / `ErrorState` | Status messaging |
| `ToastProvider` / `useToast` | Mutation feedback |
| `Dialog` / `Drawer` / `ConfirmDialog` / `Tooltip` | Overlays with focus trap + Escape |
| `LineAreaChart` / `ColumnChart` / `DonutChart` / `ActivityHeatmap` | Financial visuals from real API values; explicit empty states |
| `Sparkline` / `BarSeries` / `ProgressMeter` / `ChartCard` | Compact trends and usage meters |
| `RequirePermission` | Frontend route guard for permission-protected admin pages (server stays authoritative) |

All historical export names remain in `components/ui.tsx` (now a barrel), so no page import broke.

## 6. Page-by-page

| Route | Layout |
|---|---|
| `/login`, `/register` | Split: brand panel + form; theme switcher top-right |
| `/` | Three-column workspace: performance chart + heatmap + top strategies; account summary + ST LIVE + Index PAPER; transactions + notifications + health + risk; lower open positions, recent trades, daily P&L, exposure donut, risk decisions |
| `/strategies` | Catalogue table + plugin drawer (metadata, capabilities, JSON schema) |
| `/instances` | Instance table, create dialog, detail drawer, confirm lifecycle, replay dialog |
| `/live/st` | LIVE badge; service/API/database/instance cards; explicit "not exposed" empty state |
| `/live/index` | PAPER badge; KPIs from paper portfolio; instance table; positions; closed trades |
| `/trades` | KPI row; sortable/filterable positions; reconciliation panel |
| `/paper-orders` | KPIs; daily-loss meter; recent risk decisions; sortable/paginated orders |
| `/history` | KPI row; filterable, sortable, paginated closed trades |
| `/brokers` | Adapter capability table; connection form; connections table; delete confirm |
| `/subscriptions` | Subscription table; entitlement table; plan cards |
| `/notifications` | Filterable activity with unread toggle and pagination |
| `/profile` | Identity form + Appearance (theme) + account facts |
| `/security` | Password form + session facts + MFA placeholder |
| `/admin/plans` | Plan table, create dialog, inline price edit, enable/disable confirm |
| `/admin/subscriptions` | Assign form, filter, lifecycle actions, cancel confirmation |
| `/admin/audit` | Filterable, paginated audit table |
| Planned routes | `PlannedPage` with honest copy and a cross-link to a working page |

## 7. Responsive behaviour

`390` single column. `768` two-column card grids where the page defines them. Below `1024` the pill
navigation collapses into a hamburger panel; the header keeps brand, theme, notifications and avatar.
`1440` full pill navigation and multi-column dashboards.

Tables keep a `720px` minimum width so narrow viewports scroll horizontally instead of compressing
columns into unreadable wrapped cells. Dialogs are centred and inset by 16px; drawers are full width
on mobile.

## 8. Accessibility

Visible focus rings on all interactive elements; dialogs trap focus, close on Escape and restore
focus; sortable headers expose `aria-sort`; theme switch is a `radiogroup`; status conveyed by text
plus icon, not colour alone; reduced-motion honoured globally.

## 9. Honesty rules encoded

- `—` for unknown values everywhere (never `0`).
- ST LIVE page shows no positions/orders because no API exposes them; it says so.
- No chart renders unless real values exist.
- Strategy SL is never labelled broker-verified.
