import { apiFetch } from "../api/client";

export interface AuditRecord {
  id: string;
  actor_id: number | null;
  user_id: number | null;
  event: string;
  resource_type: string;
  resource_id: string;
  correlation_id: string;
  outcome: string;
  reason: string;
  metadata: Record<string, unknown>;
  created_at: string;
}

export function listAudit(): Promise<AuditRecord[]> {
  return apiFetch<AuditRecord[]>("/api/v1/audit/");
}
