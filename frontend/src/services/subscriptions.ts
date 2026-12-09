import { apiFetch } from "../api/client";

export interface StrategyRef {
  slug: string;
  name: string;
  is_available: boolean;
}

export interface Plan {
  id: string;
  slug: string;
  name: string;
  description: string;
  duration_days: number;
  price: string;
  currency: string;
  is_enabled: boolean;
  strategies: StrategyRef[];
  created_at?: string;
  updated_at?: string;
}

export interface Entitlement {
  id: string;
  strategy: StrategyRef;
  status: string;
  stored_status: string;
  is_valid: boolean;
  effective_from: string;
  effective_until: string;
  subscription_id: string;
}

export interface Subscription {
  id: string;
  user_id: number;
  user_email: string;
  plan: Plan;
  status: string;
  stored_status: string;
  is_valid: boolean;
  start_at: string;
  expires_at: string;
  created_at: string;
  entitlements: Entitlement[];
}

export interface PlanInput {
  slug: string;
  name: string;
  description?: string;
  duration_days: number;
  price: string;
  currency: string;
  is_enabled: boolean;
  strategies: string[];
}

// --- User -------------------------------------------------------------------
export function listPlans(): Promise<Plan[]> {
  return apiFetch<Plan[]>("/api/v1/plans/");
}

export function listMySubscriptions(): Promise<Subscription[]> {
  return apiFetch<Subscription[]>("/api/v1/subscriptions/");
}

export function getMySubscription(id: string): Promise<Subscription> {
  return apiFetch<Subscription>(`/api/v1/subscriptions/${id}/`);
}

export function listMyEntitlements(): Promise<Entitlement[]> {
  return apiFetch<Entitlement[]>("/api/v1/entitlements/");
}

// --- Admin ------------------------------------------------------------------
export function listAdminPlans(): Promise<Plan[]> {
  return apiFetch<Plan[]>("/api/v1/admin/plans/");
}

export function createPlan(payload: PlanInput): Promise<Plan> {
  return apiFetch<Plan>("/api/v1/admin/plans/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updatePlan(id: string, payload: Partial<PlanInput>): Promise<Plan> {
  return apiFetch<Plan>(`/api/v1/admin/plans/${id}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function listAdminSubscriptions(userId?: string): Promise<Subscription[]> {
  const query = userId ? `?user_id=${encodeURIComponent(userId)}` : "";
  return apiFetch<Subscription[]>(`/api/v1/admin/subscriptions/${query}`);
}

export function assignSubscription(payload: {
  user_id: number;
  plan_id: string;
  start_at?: string;
  expires_at?: string;
  status?: string;
}): Promise<Subscription> {
  return apiFetch<Subscription>("/api/v1/admin/subscriptions/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function subscriptionAction(
  id: string,
  action: "activate" | "suspend" | "cancel" | "expire" | "renew",
  payload: Record<string, unknown> = {}
): Promise<Subscription> {
  return apiFetch<Subscription>(`/api/v1/admin/subscriptions/${id}/${action}/`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}
