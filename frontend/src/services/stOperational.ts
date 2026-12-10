import { apiFetch } from "../api/client";

export interface StLockColumn {
  name: string;
  type: string;
  not_null: boolean;
  primary_key: boolean;
}

export interface StLockRow {
  trading_date: string;
  symbol: string;
  side: string;
  quantity: number;
  status: string;
  created_at: string;
}

export interface StOperationalDatabase {
  available: boolean;
  reason?: string;
  source: {
    label: string;
    file: string;
    exists: boolean;
    last_modified: string | null;
  };
  snapshot: {
    captured_at: string | null;
    age_seconds?: number | null;
    freshness: string;
    journal_mode?: string;
  } | null;
  schema: {
    tables: string[];
    columns: StLockColumn[];
    indexes: { name: string; unique: boolean }[];
    row_count: number;
    latest_trading_date: string | null;
  } | null;
  rows: StLockRow[];
  limitations: string[];
}

export function getStOperationalDatabase(limit = 200): Promise<StOperationalDatabase> {
  return apiFetch<StOperationalDatabase>(
    `/api/v1/integration/st-operational-database/?limit=${limit}`
  );
}
