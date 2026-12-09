import { apiFetch } from "../api/client";

export interface CredentialField {
  name: string;
  required: boolean;
  secret: boolean;
  hint: boolean;
  type: string;
  description: string;
}

export interface BrokerCapabilities {
  declared: string[];
  implemented: string[];
  enabled: string[];
  market_data_enabled: boolean;
  orders_enabled: boolean;
}

export interface BrokerAdapter {
  broker_id: string;
  name: string;
  description: string;
  adapter_version: string;
  broker_version: string;
  is_simulated: boolean;
  is_operational: boolean;
  real_validation_implemented: boolean;
  capabilities: BrokerCapabilities;
  market_data_enabled: boolean;
  orders_enabled: boolean;
  credential_fields: CredentialField[];
}

export interface BrokerConnection {
  id: string;
  broker_id: string;
  broker_name: string;
  display_name: string;
  status: string;
  credential_status: string;
  credential_hint: string;
  last_validated_at: string | null;
  metadata: Record<string, unknown>;
  is_simulated: boolean;
  real_validation_implemented: boolean;
  created_at: string;
  updated_at: string;
}

export interface ValidationOutcome {
  performed: boolean;
  simulated: boolean;
  real_implemented: boolean;
  status: string;
  message: string;
}

export function listBrokers(): Promise<BrokerAdapter[]> {
  return apiFetch<BrokerAdapter[]>("/api/v1/brokers/");
}

export function listConnections(): Promise<BrokerConnection[]> {
  return apiFetch<BrokerConnection[]>("/api/v1/broker-connections/");
}

export function createConnection(payload: {
  broker_id: string;
  display_name?: string;
  credentials: Record<string, string>;
  metadata?: Record<string, unknown>;
}): Promise<BrokerConnection> {
  return apiFetch<BrokerConnection>("/api/v1/broker-connections/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function updateConnection(
  id: string,
  payload: { display_name?: string; credentials?: Record<string, string>; metadata?: Record<string, unknown> }
): Promise<BrokerConnection> {
  return apiFetch<BrokerConnection>(`/api/v1/broker-connections/${id}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function deleteConnection(id: string): Promise<void> {
  return apiFetch<void>(`/api/v1/broker-connections/${id}/`, { method: "DELETE" });
}

export function validateConnection(
  id: string
): Promise<{ connection: BrokerConnection; validation: ValidationOutcome }> {
  return apiFetch(`/api/v1/broker-connections/${id}/validate/`, {
    method: "POST",
    body: "{}",
  });
}

export function connectionAction(
  id: string,
  action: "disconnect" | "disable" | "enable"
): Promise<BrokerConnection> {
  return apiFetch<BrokerConnection>(`/api/v1/broker-connections/${id}/${action}/`, {
    method: "POST",
    body: "{}",
  });
}
