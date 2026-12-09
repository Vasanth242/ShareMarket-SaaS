import { apiFetch } from "../api/client";

export interface NotificationEvent {
  id: string;
  event_type: string;
  severity: string;
  title: string;
  body: string;
  metadata: Record<string, unknown>;
  is_read: boolean;
  created_at: string;
}

export function listNotifications(): Promise<NotificationEvent[]> {
  return apiFetch<NotificationEvent[]>("/api/v1/notifications/");
}

export function markNotificationRead(id: string): Promise<NotificationEvent> {
  return apiFetch<NotificationEvent>(`/api/v1/notifications/${id}/read/`, {
    method: "POST",
    body: "{}",
  });
}
