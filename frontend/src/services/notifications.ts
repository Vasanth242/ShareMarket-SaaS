import { apiFetch } from "../api/client";

export interface NotificationEvent {
  id: string;
  event_type: string;
  strategy_slug: string;
  strategy_name: string;
  trading_mode: string;
  severity: string;
  title: string;
  body: string;
  metadata: Record<string, unknown>;
  is_read: boolean;
  created_at: string;
}

export interface NotificationFilters {
  strategy?: string;
  mode?: string;
  severity?: string;
  eventType?: string;
  unread?: boolean;
}

export interface NotificationPage {
  results: NotificationEvent[];
  count: number;
  unread_count: number;
  page: number;
  page_size: number;
}

function query(params: Record<string, string | number | boolean | undefined>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") search.set(key, String(value));
  });
  const encoded = search.toString();
  return encoded ? `?${encoded}` : "";
}

export function listNotifications(
  filters: NotificationFilters = {}
): Promise<NotificationEvent[]> {
  return apiFetch<NotificationEvent[]>(
    `/api/v1/notifications/${query({
      strategy: filters.strategy,
      mode: filters.mode,
      severity: filters.severity,
      event_type: filters.eventType,
      unread: filters.unread ? "1" : undefined,
    })}`
  );
}

export function listNotificationPage(
  filters: NotificationFilters = {},
  page = 1,
  pageSize = 25
): Promise<NotificationPage> {
  return apiFetch<NotificationPage>(
    `/api/v1/notifications/${query({
      strategy: filters.strategy,
      mode: filters.mode,
      severity: filters.severity,
      event_type: filters.eventType,
      unread: filters.unread ? "1" : undefined,
      page,
      page_size: pageSize,
    })}`
  );
}

export function unreadNotificationCount(): Promise<{ count: number }> {
  return apiFetch<{ count: number }>("/api/v1/notifications/unread-count/");
}

export function markNotificationRead(id: string): Promise<NotificationEvent> {
  return apiFetch<NotificationEvent>(`/api/v1/notifications/${id}/read/`, {
    method: "POST",
    body: "{}",
  });
}
