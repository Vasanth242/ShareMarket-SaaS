import { useCallback } from "react";
import {
  Badge,
  Banner,
  EmptyState,
  ErrorState,
  LoadingRows,
  PageHeader,
  Panel,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { formatDateTime, relativeAge } from "../../lib/format";
import { getIndexSTStatus, listIndexSTEvents } from "../../services/indexST";

export function IndexSTMonitorPage() {
  const status = useAsync(useCallback(() => getIndexSTStatus(), []));
  const events = useAsync(useCallback(() => listIndexSTEvents(50), []));
  const data = status.data;

  return (
    <div className="space-y-4">
      <PageHeader
        title="Index-ST Monitor"
        subtitle="PAPER-only multi-index Supertrend strategy. No broker order capability."
        meta={<Badge tone="info" dot={false}>PAPER</Badge>}
      />

      <Banner tone="info">
        The strategy runs in its own service. This page reads durable telemetry and never
        starts or controls the runner.
      </Banner>

      {status.loading ? (
        <Panel><LoadingRows rows={4} /></Panel>
      ) : status.error ? (
        <ErrorState error={status.error} onRetry={status.reload} />
      ) : data ? (
        <div className="grid gap-4 md:grid-cols-2">
          <Panel title="Runtime integration">
            <dl className="space-y-2 text-sm">
              <Row label="Strategy" value={`${data.strategy} · ${data.mode}`} />
              <Row label="Enabled" value={data.enabled ? "Yes" : "No"} />
              <Row
                label="Notification owner"
                value={data.owner_configured ? "Configured" : "Missing (fail closed)"}
              />
              <Row
                label="Notifications"
                value={data.notifications_enabled ? "Enabled" : "Disabled"}
              />
              <Row label="Spool" value={data.spool || "Not configured"} />
            </dl>
          </Panel>

          <Panel title="Telemetry ingestion">
            {data.ingestion ? (
              <dl className="space-y-2 text-sm">
                <Row label="Health" value={data.ingestion.health} />
                <Row label="File" value={data.ingestion.file_name} />
                <Row
                  label="Offset"
                  value={`${data.ingestion.offset} / ${data.ingestion.file_size}`}
                />
                <Row label="Processed" value={String(data.ingestion.events_processed)} />
                <Row label="Quarantined" value={String(data.ingestion.events_quarantined)} />
                <Row
                  label="Last success"
                  value={
                    data.ingestion.last_success_at
                      ? formatDateTime(data.ingestion.last_success_at)
                      : "Never"
                  }
                />
                {data.ingestion.last_error && (
                  <Row label="Last error" value={data.ingestion.last_error} />
                )}
              </dl>
            ) : (
              <p className="text-sm text-muted">No telemetry file has been ingested yet.</p>
            )}
          </Panel>
        </div>
      ) : null}

      <Panel title="Recent events" flush>
        {events.loading ? (
          <div className="p-4"><LoadingRows rows={5} /></div>
        ) : events.error ? (
          <div className="p-4">
            <ErrorState error={events.error} onRetry={events.reload} />
          </div>
        ) : (events.data ?? []).length === 0 ? (
          <div className="p-4">
            <EmptyState
              title="No Index-ST events"
              hint="Events appear after the PAPER runner writes telemetry and the timer ingests it."
            />
          </div>
        ) : (
          <div className="divide-y divide-border">
            {(events.data ?? []).map((event) => (
              <div key={event.event_id} className="px-4 py-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="text-sm font-medium text-text">
                    {event.event_type} · {event.index_name || "SYSTEM"}
                  </div>
                  <span className="text-xs text-subtle" title={formatDateTime(event.timestamp_utc)}>
                    {relativeAge(event.timestamp_utc)}
                  </span>
                </div>
                <p className="mt-1 whitespace-pre-line break-words text-xs text-muted">
                  {event.message}
                </p>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-start justify-between gap-3">
      <dt className="text-xs text-subtle">{label}</dt>
      <dd className="max-w-[70%] break-words text-right text-xs text-text">{value}</dd>
    </div>
  );
}
