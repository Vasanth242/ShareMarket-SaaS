import { apiFetch } from "../api/client";

export interface Pagination {
  page: number;
  page_size: number;
  total: number;
  pages: number;
}

export interface Paginated<T> {
  results: T[];
  pagination: Pagination;
}

export interface StMonitorEvent {
  id: string;
  event_id: string;
  event_type: string;
  source: string;
  symbol: string;
  side: string;
  status: string;
  timestamp_utc: string;
  timestamp_ist: string;
  trading_date: string | null;
  broker_order_id: string;
  position_id: string;
  provenance: string;
  payload: Record<string, unknown>;
}

export interface StMonitorExecution {
  execution_id: string;
  broker_order_id: string;
  position_key: string;
  symbol: string;
  side: string;
  execution_type: "ENTRY" | "EXIT";
  quantity: string | null;
  average_price: string | null;
  executed_at: string;
  provenance: string;
}

export interface StMonitorPosition {
  snapshot_id: string;
  position_key: string;
  symbol: string;
  side: string;
  strategy_quantity: string | null;
  broker_quantity: string | null;
  strategy_entry_price: string | null;
  broker_entry_price: string | null;
  current_price: string | null;
  strategy_sl: string | null;
  target1: string | null;
  target2: string | null;
  remaining_quantity: string | null;
  executed_exit_quantity: string | null;
  unrealized_pnl: string | null;
  strategy_status: string;
  broker_status: string;
  protection_status: string;
  snapshot_at: string;
  provenance: string;
}

export interface StMonitorTrade {
  position_key: string;
  symbol: string;
  side: string;
  status: "OPEN" | "CLOSED";
  entry_quantity: string;
  exit_quantity: string;
  remaining_quantity: string;
  realized_pnl: string;
  realized_pnl_provenance: string;
  opened_at: string;
  closed_at: string | null;
  holding_seconds: number;
  entries: StMonitorExecution[];
  exits: StMonitorExecution[];
}

export interface StMonitorOverview {
  trading_date: string;
  service_state: string;
  event_counts: Record<string, number>;
  today_signals: number;
  today_entries: number;
  open_positions: number;
  executions_today: number;
  realized_pnl_today: string | null;
  realized_pnl_provenance: string;
  unrealized_pnl: string | null;
  unrealized_pnl_provenance: string;
  freshness: { label: string; age_seconds: number | null };
}

export interface StMonitorHealth {
  freshness: { label: string; age_seconds: number | null };
  last_heartbeat: StMonitorEvent | null;
  service: StMonitorEvent | null;
  service_state: string;
  ingestion: Array<{
    file_name: string;
    offset: number;
    file_size: number;
    events_processed: number;
    events_rejected: number;
    events_quarantined: number;
    last_success_at: string | null;
    last_error: string;
    health: string;
  }>;
  ingestion_health: string;
  ingestion_lag_seconds: number | null;
  server_time: string;
}

export interface StMonitorAnalytics {
  total_realized_pnl: string;
  provenance: string;
  winners: number;
  losers: number;
  win_rate: number | null;
  daily_series: Array<{ date: string; realized_pnl: string }>;
  by_symbol: Array<{ symbol: string; realized_pnl: string; trades: number }>;
  position_breakdown: Array<{
    position_key: string;
    side: string;
    realized_pnl: string;
    open_quantity: string;
    unmatched_exit_quantity: string;
  }>;
}

function query(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") search.set(key, String(value));
  }
  const encoded = search.toString();
  return encoded ? `?${encoded}` : "";
}

export function getStMonitorOverview(): Promise<StMonitorOverview> {
  return apiFetch<StMonitorOverview>("/api/v1/integration/st-monitor/overview/");
}

export function getStMonitorEvents(limit = 60): Promise<Paginated<StMonitorEvent>> {
  return apiFetch(`/api/v1/integration/st-monitor/events/${query({ page_size: limit })}`);
}

export function getStMonitorOrders(limit = 60): Promise<Paginated<StMonitorEvent>> {
  return apiFetch(`/api/v1/integration/st-monitor/orders/${query({ page_size: limit })}`);
}

export function getStMonitorPositions(): Promise<{
  results: StMonitorPosition[];
  count: number;
}> {
  return apiFetch("/api/v1/integration/st-monitor/positions/");
}

export function getStMonitorTrades(): Promise<{ results: StMonitorTrade[]; count: number }> {
  return apiFetch("/api/v1/integration/st-monitor/trades/");
}

export function getStMonitorAnalytics(): Promise<StMonitorAnalytics> {
  return apiFetch("/api/v1/integration/st-monitor/analytics/");
}

export function getStMonitorHealth(): Promise<StMonitorHealth> {
  return apiFetch("/api/v1/integration/st-monitor/health/");
}
