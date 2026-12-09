import { useCallback, useMemo, useState } from "react";
import {
  Badge,
  Banner,
  Button,
  EmptyState,
  ErrorState,
  LoadingRows,
  PageHeader,
  Pagination,
  Panel,
  Select,
  Table,
  TableToolbar,
  Td,
  Th,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { useToast } from "../../components/ui";
import { listNotifications, markNotificationRead } from "../../services/notifications";
import { formatDateTime, relativeAge } from "../../lib/format";

const PAGE_SIZE = 25;

export function NotificationsPage() {
  const notifications = useAsync(useCallback(() => listNotifications(), []));
  const toast = useToast();
  const [severity, setSeverity] = useState("all");
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [page, setPage] = useState(1);

  const all = notifications.data ?? [];

  const filtered = useMemo(() => {
    let items = all;
    if (severity !== "all") items = items.filter((item) => item.severity === severity);
    if (unreadOnly) items = items.filter((item) => !item.is_read);
    return items;
  }, [all, severity, unreadOnly]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const currentPage = Math.min(page, totalPages);
  const pageRows = filtered.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);

  const unread = all.filter((item) => !item.is_read).length;
  const severities = useMemo(
    () => Array.from(new Set(all.map((item) => item.severity))).sort(),
    [all]
  );

  async function onRead(id: string) {
    try {
      await markNotificationRead(id);
      await notifications.reload();
    } catch {
      toast.error("Could not mark the notification as read.");
    }
  }

  return (
    <div>
      <PageHeader
        title="Notifications"
        subtitle="In-app activity for your account. External providers are not enabled."
        meta={
          <Badge tone={unread > 0 ? "warn" : "neutral"} dot={false}>
            {unread} unread
          </Badge>
        }
      />

      <Banner tone="info">
        Notifications are stored in the platform database. No email or Telegram delivery is
        attempted from this application.
      </Banner>

      <div className="mt-4">
        <Panel title="Activity" flush>
          <TableToolbar>
            <span className="text-xs text-muted">
              {filtered.length} of {all.length}
            </span>
            <div className="flex items-center gap-2">
              <label className="flex items-center gap-1.5 text-xs text-muted">
                <input
                  type="checkbox"
                  checked={unreadOnly}
                  onChange={(event) => {
                    setUnreadOnly(event.target.checked);
                    setPage(1);
                  }}
                  className="h-3.5 w-3.5 rounded border-border accent-[var(--accent)]"
                />
                Unread only
              </label>
              {severities.length > 1 && (
                <Select
                  aria-label="Filter by severity"
                  value={severity}
                  onChange={(event) => {
                    setSeverity(event.target.value);
                    setPage(1);
                  }}
                  className="w-36"
                >
                  <option value="all">All severities</option>
                  {severities.map((item) => (
                    <option key={item} value={item}>
                      {item}
                    </option>
                  ))}
                </Select>
              )}
            </div>
          </TableToolbar>

          {notifications.loading ? (
            <div className="p-4"><LoadingRows rows={5} /></div>
          ) : notifications.error ? (
            <div className="p-4">
              <ErrorState error={notifications.error} onRetry={notifications.reload} />
            </div>
          ) : pageRows.length === 0 ? (
            <div className="p-4">
              <EmptyState
                title={all.length === 0 ? "No notifications" : "No matching notifications"}
                hint={
                  all.length === 0
                    ? "Activity appears here as strategies and instances run."
                    : "Adjust the filters to see more."
                }
              />
            </div>
          ) : (
            <>
              <Table caption="Notifications">
                <thead>
                  <tr>
                    <Th>Severity</Th>
                    <Th>Notification</Th>
                    <Th>Type</Th>
                    <Th>When</Th>
                    <Th align="right">Action</Th>
                  </tr>
                </thead>
                <tbody>
                  {pageRows.map((item) => (
                    <tr key={item.id}>
                      <Td><Badge tone={severityTone(item.severity)}>{item.severity}</Badge></Td>
                      <Td>
                        <div className={item.is_read ? "text-muted" : "font-medium text-text"}>
                          {item.title}
                        </div>
                        {item.body && (
                          <div
                            className="mt-0.5 max-w-[20rem] truncate text-xs text-subtle"
                            title={item.body}
                          >
                            {item.body}
                          </div>
                        )}
                      </Td>
                      <Td className="text-xs text-muted">{item.event_type}</Td>
                      <Td className="text-xs text-muted" title={formatDateTime(item.created_at)}>
                        {relativeAge(item.created_at)}
                      </Td>
                      <Td align="right">
                        {item.is_read ? (
                          <span className="text-xs text-subtle">Read</span>
                        ) : (
                          <Button variant="ghost" size="sm" onClick={() => void onRead(item.id)}>
                            Mark read
                          </Button>
                        )}
                      </Td>
                    </tr>
                  ))}
                </tbody>
              </Table>
              <Pagination
                page={currentPage}
                pageSize={PAGE_SIZE}
                total={filtered.length}
                onPageChange={setPage}
              />
            </>
          )}
        </Panel>
      </div>
    </div>
  );
}

function severityTone(severity: string): "profit" | "loss" | "warn" | "info" | "neutral" {
  switch (severity.toUpperCase()) {
    case "SUCCESS":
      return "profit";
    case "ERROR":
      return "loss";
    case "WARN":
      return "warn";
    case "INFO":
      return "info";
    default:
      return "neutral";
  }
}
