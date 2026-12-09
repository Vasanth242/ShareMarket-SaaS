import { apiFetch } from "../api/client";

export interface OrderIntent {
  id: string;
  instance: string | null;
  strategy_slug: string;
  instrument_id: string;
  instrument_type: string;
  side: string;
  quantity: string;
  order_type: string;
  price: string | null;
  trigger_price: string | null;
  reference_price: string | null;
  intent_type: string;
  execution_mode: string;
  idempotency_key: string;
  status: string;
  validation_errors: string[];
  risk_result: Record<string, unknown>;
  created_at: string;
}

export interface PaperOrderEvent {
  status: string;
  message: string;
  created_at: string;
}

export interface PaperOrder {
  id: string;
  intent: string;
  strategy_slug: string;
  intent_type: string;
  instance: string | null;
  instance_name: string | null;
  instrument_id: string;
  side: string;
  quantity: string;
  filled_quantity: string;
  price: string | null;
  order_type: string;
  status: string;
  fill_model: string;
  mode: string;
  events: PaperOrderEvent[];
  created_at: string;
  updated_at: string;
}

export function listPaperOrders(): Promise<PaperOrder[]> {
  return apiFetch<PaperOrder[]>("/api/v1/paper-orders/");
}

export function listOrderIntents(): Promise<OrderIntent[]> {
  return apiFetch<OrderIntent[]>("/api/v1/order-intents/");
}
