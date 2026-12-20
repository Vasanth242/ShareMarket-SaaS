import { useCallback, useEffect, useState } from "react";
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
import {
  listNotificationPage,
  markNotificationRead,
  unreadNotificationCount,
} from "../../services/notifications";
import { formatDateTime, relativeAge } from "../../lib/format";

const PAGE_SIZE = 25;

export function NotificationsPage() {
  const toast = useToast();
  const [severity, setSeverity] = useState("all");
  const [strategy, setStrategy] = useState("all");
  const [mode, setMode] = useState("all");
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [unread, setUnread] = useState(0);

  const notifications = useAsync(
    useCallback(
      () =>
        listNotificationPage(
          {
            strategy: strategy === "all" ? undefined : strategy,
            mode: mode === "all" ? undefined : mode,
            severity: severity === "all" ? undefined : severity,
            unread: unreadOnly,
          },
          page,
          PAGE_SIZE
        ),
      [mode, page, severity, strategy, unreadOnly]
    )
  );

  const refreshUnread = useCallback(async () => {
    try {
      const result = await unreadNotificationCount();
      setUnread(result.count);
    } catch {
      setUnread(0);
    }
  }, []);

  useEffect(() => {
    void refreshUnread();
    const timer = window.setInterval(() => {
      void notifications.reload();
      void refreshUnread();
    }, 15_000);
    return () => window.clearInterval(timer);
  }, [notifications.reload, refreshUnread]);

  const data = notifications.data;
  const rows = data?.results ?? [];
  const total = data?.count ?? 0;

  async function onRead(id: string) {
    try {
      await markNotificationRead(id);
      await Promise.all([notifications.reload(), refreshUnread()]);
    } catch {
      toast.error("Could not mark the notification as read.");
    }
  }

  function resetPage<T>(setter: (value: T) => void) {
    return (value: T) => {
      setter(value);
      setPage(1);
    };
  }

  return (
    <div>
      <PageHeader
        title="Notification centre"
        subtitle="Index-ST PAPER and ST Daily Touch LIVE events in one place."
        meta={
          <Badge tone={unread > 0 ? "warn" : "neutral"} dot={false}>
            {unread} unread
          </Badge>
        }
      />

      <Banner tone="info">
        Index-ST is PAPER only. ST Daily Touch executes LIVE in its own service and is
        read-only here. Telegram delivery remains disabled for this verification phase.
      </Banner>

      <div className="mt-4">
        <Panel title="Activity" flush>
          <TableToolbar>
            <span className="text-xs text-muted">{total} matching</span>
            <div className="flex flex-wrap items-center gap-2">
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
              <Select
                aria-label="Filter by strategy"
                value={strategy}
                onChange={(event) => resetPage(setStrategy)(event.target.value)}
                className="w-44"
              >
                <option value="all">All strategies</option>
                <option value="index-st-paper">Index-ST (PAPER)</option>
                <option value="st-daily-touch">ST Daily Touch (LIVE)</option>
              </Select>
              <Select
                aria-label="Filter by trading mode"
                value={mode}
                onChange={(event) => resetPage(setMode)(event.target.value)}
                className="w-32"
              >
                <option value="all">All modes</option>
                <option value="PAPER">PAPER</option>
                <option value="LIVE">LIVE</option>
              </Select>
              <Select
                aria-label="Filter by severity"
                value={severity}
                onChange={(event) => resetPage(setSeverity)(event.target.value)}
                className="w-36"
              >
                <option value="all">All severities</option>
                <option value="INFO">INFO</option>
                <option value="SUCCESS">SUCCESS</option>
                <option value="WARN">WARN</option>
                <option value="ERROR">ERROR</option>
              </Select>
            </div>
          </TableToolbar>

          {notifications.loading && !data ? (
            <div className="p-4"><LoadingRows rows={5} /></div>
          ) : notifications.error ? (
            <div className="p-4">
              <ErrorState error={notifications.error} onRetry={notifications.reload} />
            </div>
          ) : rows.length === 0 ? (
            <div className="p-4">
              <EmptyState
                title={total === 0 ? "No notifications" : "No matching notifications"}
                hint={
                  total === 0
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
                    <Th>Strategy</Th>
                    <Th>Severity</Th>
                    <Th>Notification</Th>
                    <Th>When</Th>
                    <Th align="right">Action</Th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((item) => (
                    <tr key={item.id}>
                      <Td>
                        <div className="flex flex-col gap-1">
                          <span className="text-xs font-medium text-text">
                            {item.strategy_name || "Platform"}
                          </span>
                          <span className="text-[10px] uppercase tracking-wide text-subtle">
                            {item.trading_mode || "SYSTEM"}
                          </span>
                        </div>
                      </Td>
                      <Td><Badge tone={severityTone(item.severity)}>{item.severity}</Badge></Td>
                      <Td>
                        <div className={item.is_read ? "text-muted" : "font-medium text-text"}>
                          {item.title}
                        </div>
                        {item.body && (
                          <div
                            className="mt-0.5 max-w-[24rem] whitespace-pre-line break-words text-xs text-subtle"
                            title={item.body}
                          >
                            {item.body.length > 240 ? `${item.body.slice(0, 240)}…` : item.body}
                          </div>
                        )}
                        <div className="mt-1 text-[10px] text-subtle">{item.event_type}</div>
                      </Td>
                      <Td className="whitespace-nowrap text-xs text-muted" title={formatDateTime(item.created_at)}>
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
                page={page}
                pageSize={PAGE_SIZE}
                total={total}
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
