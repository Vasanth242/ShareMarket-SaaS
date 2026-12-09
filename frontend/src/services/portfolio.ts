import { apiFetch } from "../api/client";

export interface PaperPosition {
  strategy_slug: string;
  instance_id: string | null;
  instance_name: string;
  instrument_id: string;
  side: string;
  quantity: string;
  average_cost: string;
  cost_basis: string;
  mark_price: string | null;
  unrealized_pnl: string;
  priced: boolean;
  opened_at: string;
  last_fill_at: string;
}

export interface ClosedPaperTrade {
  strategy_slug: string;
  instance_id: string | null;
  instance_name: string;
  instrument_id: string;
  quantity: string;
  entry_value: string;
  exit_value: string;
  realized_pnl: string;
  opened_at: string;
  closed_at: string;
}

export interface PortfolioSummary {
  realized_total: string;
  realized_today: string;
  unrealized_pnl: string;
  gross_exposure: string;
  open_positions: number;
  closed_trades: number;
  priced: boolean;
  daily_loss_enforced: boolean;
  note: string;
}

export interface PaperPortfolio {
  summary: PortfolioSummary;
  positions: PaperPosition[];
  closed_trades: ClosedPaperTrade[];
}

export interface ReconciliationDiscrepancy {
  type: "STATE_MISSING" | "LEDGER_MISSING" | "QUANTITY_MISMATCH";
  strategy_slug: string;
  plugin_id: string;
  instance_id: string;
  instance_name: string;
  instrument_id: string;
  state_quantity: string | null;
  ledger_quantity: string | null;
}

export interface ReconciliationReport {
  ok: boolean;
  instances_checked: number;
  discrepancies: ReconciliationDiscrepancy[];
  note: string;
}

export function getPaperPortfolio(): Promise<PaperPortfolio> {
  return apiFetch<PaperPortfolio>("/api/v1/portfolio/");
}

export function getReconciliation(): Promise<ReconciliationReport> {
  return apiFetch<ReconciliationReport>("/api/v1/portfolio/reconciliation/");
}
