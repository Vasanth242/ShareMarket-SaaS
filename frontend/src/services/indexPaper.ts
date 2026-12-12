import { apiFetch } from "../api/client";

export interface IndexPaperOverview {
  trading_date: string;
  events_today: number;
  signals_today: number;
  entries_today: number;
  exits_today: number;
  open_positions: number;
  closed_trades_today: number;
  realized_pnl: string | null;
  unrealized_pnl: string | null;
  provenance: string;
  freshness: string;
  last_event_at: string | null;
}

export interface IndexPaperPosition {
  position_id: string;
  symbol: string;
  side: string;
  status: string;
  quantity: string | null;
  remaining_quantity: string | null;
  entry_price: string | null;
  current_price: string | null;
  stop_price: string | null;
  target1: string | null;
  target2: string | null;
  realized_pnl: string | null;
  unrealized_pnl: string | null;
  protection_status: string;
  opened_at: string | null;
  closed_at: string | null;
  provenance: string;
  updated_at: string;
}

export interface IndexPaperTrade {
  trade_id: string;
  symbol: string;
  side: string;
  quantity: string;
  entry_price: string;
  exit_price: string;
  realized_pnl: string;
  exit_reason: string;
  opened_at: string | null;
  closed_at: string;
  provenance: string;
}

export interface IndexPaperEvent {
  event_id: string;
  event_type: string;
  symbol: string;
  side: string;
  status: string;
  timestamp_utc: string;
  order_id: string;
  position_id: string;
  provenance: string;
}

export interface IndexPaperHealth {
  heartbeat: IndexPaperEvent | null;
  heartbeat_age_seconds: number | null;
  heartbeat_freshness: string;
  ingestion: Array<{
    file_name: string;
    offset: number;
    file_size: number;
    events_processed: number;
    events_quarantined: number;
    last_success_at: string | null;
    last_error: string;
    health: string;
  }>;
  server_time: string;
}

export interface IndexPaperRuntime {
  name: string;
  status: string;
  pid: number | null;
  last_started_at: string | null;
  last_stopped_at: string | null;
  last_heartbeat_at: string | null;
  last_error: string;
  recovery_state: string;
  metadata: Record<string, unknown>;
}

export function getIndexPaperRuntime(): Promise<IndexPaperRuntime> {
  return apiFetch("/api/v1/index-paper/runtime/");
}
export function startIndexPaperRuntime(): Promise<IndexPaperRuntime> {
  return apiFetch("/api/v1/index-paper/runtime/start/", {
    method: "POST",
    body: JSON.stringify({ confirm: "START INDEX-AVG PAPER" }),
  });
}
export function stopIndexPaperRuntime(): Promise<IndexPaperRuntime> {
  return apiFetch("/api/v1/index-paper/runtime/stop/", {
    method: "POST",
    body: JSON.stringify({ confirm: "STOP INDEX-AVG PAPER" }),
  });
}

export function getIndexPaperOverview(): Promise<IndexPaperOverview> {
  return apiFetch("/api/v1/index-paper/overview/");
}
export function getIndexPaperPositions(): Promise<{ results: IndexPaperPosition[] }> {
  return apiFetch("/api/v1/index-paper/positions/");
}
export function getIndexPaperTrades(): Promise<{ results: IndexPaperTrade[] }> {
  return apiFetch("/api/v1/index-paper/trades/");
}
export function getIndexPaperEvents(limit = 40): Promise<{ results: IndexPaperEvent[] }> {
  return apiFetch(`/api/v1/index-paper/events/?limit=${limit}`);
}
export function getIndexPaperHealth(): Promise<IndexPaperHealth> {
  return apiFetch("/api/v1/index-paper/health/");
}
