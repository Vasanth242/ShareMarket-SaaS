/**
 * Barrel for the design system.
 *
 * Pages import from this module. Keeping every historical export name here means
 * pages can be migrated to the new components incrementally without breaking.
 */
export { cn, Button, IconButton, Badge, StatusChip, ModeBadge, Divider } from "./primitives";
export { Field, TextInput, TextArea, Select, Checkbox } from "./forms";
export {
  Panel,
  PageHeader,
  Section,
  Toolbar,
  MetricCard,
  MetricTile,
  StatDelta,
} from "./layout";
export { Table, Th, Td, EmptyRow, TableToolbar, Pagination, useSortedRows } from "./table";
export { Banner, EmptyState, LoadingRows, ErrorState, ToastProvider, useToast } from "./feedback";
export { Dialog, Drawer, ConfirmDialog, Tooltip } from "./overlay";
export {
  Sparkline,
  BarSeries,
  ColumnChart,
  ProgressMeter,
  ChartCard,
  ChartEmpty,
  LineAreaChart,
  DonutChart,
  ActivityHeatmap,
} from "./charts";
export type { SeriesPoint, DonutSegment } from "./charts";
export { Skeleton } from "./skeleton";
