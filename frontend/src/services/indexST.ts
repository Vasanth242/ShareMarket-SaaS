import { apiFetch } from "../api/client";

export interface IndexSTStatus {
  enabled: boolean;
  strategy: string;
  mode: string;
  owner_configured: boolean;
  notifications_enabled: boolean;
  spool: string;
  ingestion: {
    file_name: string;
    offset: number;
    file_size: number;
    events_processed: number;
    events_quarantined: number;
    health: string;
    last_success_at: string | null;
    last_error: string;
  } | null;
  latest_event: {
    event_id: string;
    event_type: string;
    index_name: string;
    trade_id: string;
    timestamp_utc: string;
    message: string;
  } | null;
}

export interface IndexSTEvent {
  event_id: string;
  event_type: string;
  index_name: string;
  trade_id: string;
  timestamp_utc: string;
  message: string;
  payload: Record<string, unknown>;
}

export function getIndexSTStatus(): Promise<IndexSTStatus> {
  return apiFetch<IndexSTStatus>("/api/v1/index-st/status/");
}

export function listIndexSTEvents(limit = 50): Promise<IndexSTEvent[]> {
  return apiFetch<IndexSTEvent[]>(`/api/v1/index-st/events/?limit=${limit}`);
}
