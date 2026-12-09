import { apiFetch } from "../api/client";

export interface StrategyInstance {
  id: string;
  name: string;
  strategy_slug: string;
  strategy_name: string;
  plugin_id: string;
  plugin_version: string;
  config: Record<string, unknown>;
  execution_mode: string;
  status: string;
  health: string;
  health_message: string;
  created_at: string;
  updated_at: string;
}

export function listInstances(): Promise<StrategyInstance[]> {
  return apiFetch<StrategyInstance[]>("/api/v1/strategy-instances/");
}

export function createInstance(payload: {
  strategy_slug: string;
  name: string;
  config?: Record<string, unknown>;
}): Promise<StrategyInstance> {
  return apiFetch<StrategyInstance>("/api/v1/strategy-instances/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function instanceAction(
  id: string,
  action: "start" | "stop" | "disable" | "enable"
): Promise<StrategyInstance> {
  return apiFetch<StrategyInstance>(`/api/v1/strategy-instances/${id}/${action}/`, {
    method: "POST",
    body: "{}",
  });
}

export interface StStepResult {
  instance_id: string;
  at: string;
  health: string;
  actions: Array<Record<string, unknown>>;
  live_trades: string[];
  waiting_reclaim: string[];
  waiting_breakout: string[];
}

export function runStStep(id: string, at?: string): Promise<StStepResult> {
  return apiFetch<StStepResult>(`/api/v1/strategy-st/instances/${id}/step/`, {
    method: "POST",
    body: JSON.stringify(at ? { at } : {}),
  });
}

export interface IndexReplayResult {
  instance_id: string;
  clock: string;
  health: string;
  actions: Array<Record<string, unknown>>;
  trade_date: string;
  prepared: boolean;
  prepare_error: string;
  strike: string;
  expiry: string;
  reference: string;
  contracts: Record<string, { instrument_id: string; trading_symbol: string }>;
  attempts: Record<string, number>;
  t1_hit_today: boolean;
  simultaneous_skip: boolean;
  position: Record<string, unknown> | null;
  signal_buffer: number;
  last_event_ts: string;
}

export function runIndexReplay(
  id: string,
  payload: {
    events: Array<Record<string, unknown>>;
    at?: string;
    flush?: boolean;
  }
): Promise<IndexReplayResult> {
  return apiFetch<IndexReplayResult>(
    `/api/v1/strategy-index/instances/${id}/replay/`,
    { method: "POST", body: JSON.stringify(payload) }
  );
}
