import { apiFetch } from "../api/client";

export interface RiskDecision {
  id: string;
  intent_id: string | null;
  instance_id: string | null;
  strategy_slug: string | null;
  instance_name: string | null;
  approved: boolean;
  code: string;
  reasons: string[];
  snapshot: Record<string, unknown>;
  created_at: string;
}

export interface RiskConfiguration {
  is_enabled: boolean;
  max_order_value: string;
  max_quantity: string;
  max_open_positions: number;
  max_daily_loss: string;
  max_gross_exposure: string;
  max_orders_per_minute: number;
  allowed_instrument_types: string[];
  updated_at: string;
}

export function listRiskDecisions(): Promise<RiskDecision[]> {
  return apiFetch<RiskDecision[]>("/api/v1/risk/decisions/");
}

export interface DailyLossStatus {
  trade_date: string;
  status: "OK" | "BREACHED" | "UNAVAILABLE" | "DISABLED" | "NOT_INITIALIZED";
  available: boolean;
  breached: boolean;
  reason: string;
  limit: string;
  daily_pnl?: string;
  remaining?: string;
  baseline_complete?: boolean;
  baseline_created_at?: string;
  start_realized?: string;
  start_unrealized?: string;
  realized_total?: string;
  unrealized_total?: string;
  daily_loss_enforced: boolean;
}

export function getDailyLossStatus(): Promise<DailyLossStatus> {
  return apiFetch<DailyLossStatus>("/api/v1/risk/daily-loss/");
}

export function getRiskConfiguration(): Promise<RiskConfiguration> {
  return apiFetch<RiskConfiguration>("/api/v1/risk/configuration/");
}

export function updateRiskConfiguration(
  payload: Partial<RiskConfiguration>,
): Promise<RiskConfiguration> {
  return apiFetch<RiskConfiguration>("/api/v1/risk/configuration/", {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
