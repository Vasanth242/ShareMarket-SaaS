# Component Inventory

Reusable components (all implement idle/hover/active/focus/loading/empty/error/disabled/overflow
where applicable).

## Layout
- `AppShell` (sidebar + topbar + content)
- `Sidebar` / `NavGroup` / `NavItem`
- `Topbar` (page title, user menu, connection/status indicators)
- `PageHeader` (title, actions)
- `Section` (heading + body)

## Data display
- `DataTable` (sortable, paginated, dense; tabular numerals)
- `PnlCell` (signed, color + sign + arrow)
- `StatusChip` (text + icon + color)
- `MetricTile` (label, value, delta, trend)
- `StatusGrid` (health board)
- `EmptyState`, `LoadingRows`, `ErrorState`
- `Sparkline` / `PnlChart` (Recharts)

## Forms
- `Field` (label + control + help + error)
- `TextInput`, `NumberInput` (limits), `Select`, `Toggle`
- `SchemaForm` (renders config from JSON Schema)
- `FormActions` (save/reset)
- `ValidationSummary`

## Feedback
- `Banner` (info/warn/error/success; also the simulation banner)
- `Toast`
- `Modal` (focus trap + restore)
- `ConfirmDialog`

## Domain
- `StrategyCard`, `StrategyStatus`
- `TradeRow`, `OrderRow`, `HistoryRow`
- `BrokerStatus`, `ConnectionBadge`
- `SubscriptionCard`, `EntitlementBadge`
- `HealthIndicator`
- `ModeBadge` (PAPER/LIVE)
- `RiskMeter`

## Admin
- `UserTable`, `RoleMatrix`, `AuditStream`, `WorkerTable`, `SystemHealthBoard`, `SettingsForm`
