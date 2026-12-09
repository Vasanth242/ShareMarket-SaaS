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
  StatusChip,
  Table,
  TableToolbar,
  Td,
  Th,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { listAudit } from "../../services/audit";
import { formatDateTime } from "../../lib/format";

const PAGE_SIZE = 30;

export function AuditAdminPage() {
  const audit = useAsync(useCallback(() => listAudit(), []));
  const [eventFilter, setEventFilter] = useState("all");
  const [page, setPage] = useState(1);

  const records = audit.data ?? [];

  const events = useMemo(
    () =>
      Array.from(new Set(records.map((record) => record.event.split(".")[0]))).sort(),
    [records]
  );

  const filtered = useMemo(
    () =>
      eventFilter === "all"
        ? records
        : records.filter((record) => record.event.startsWith(eventFilter)),
    [records, eventFilter]
  );

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const currentPage = Math.min(page, totalPages);
  const pageRows = filtered.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);

  return (
    <div>
      <PageHeader
        title="Audit Logs"
        subtitle="Append-only audit trail. Sensitive metadata is redacted before storage."
        meta={
          <Badge tone="neutral" dot={false}>
            Admin only
          </Badge>
        }
      />

      <Banner tone="info">
        Records are written by application services and expose no mutation endpoint. Retention and
        tamper-resistance beyond database controls are documented limitations.
      </Banner>

      <div className="mt-4">
        <Panel title="Audit records" flush>
          <TableToolbar>
            <span className="text-xs text-muted">
              {filtered.length} record{filtered.length === 1 ? "" : "s"}
            </span>
            {events.length > 1 && (
              <Select
                aria-label="Filter by event family"
                value={eventFilter}
                onChange={(event) => {
                  setEventFilter(event.target.value);
                  setPage(1);
                }}
                className="w-48"
              >
                <option value="all">All events</option>
                {events.map((event) => (
                  <option key={event} value={event}>
                    {event}
                  </option>
                ))}
              </Select>
            )}
          </TableToolbar>

          {audit.loading ? (
            <div className="p-4"><LoadingRows rows={6} /></div>
          ) : audit.error ? (
            <div className="p-4"><ErrorState error={audit.error} onRetry={audit.reload} /></div>
          ) : pageRows.length === 0 ? (
            <div className="p-4">
              <EmptyState
                title="No audit records"
                hint={
                  records.length === 0
                    ? "Records appear as users and strategies act on the platform."
                    : "No records match this filter."
                }
              />
            </div>
          ) : (
            <>
              <Table caption="Audit records">
                <thead>
                  <tr>
                    <Th>Event</Th>
                    <Th>Resource</Th>
                    <Th>Outcome</Th>
                    <Th>Reason</Th>
                    <Th align="right">Actor</Th>
                    <Th align="right">When</Th>
                  </tr>
                </thead>
                <tbody>
                  {pageRows.map((record) => (
                    <tr key={record.id}>
                      <Td className="num text-xs">{record.event}</Td>
                      <Td className="text-muted">
                        {record.resource_type || "—"}
                        {record.resource_id ? (
                          <span className="num text-[11px] text-subtle">
                            {" "}/ {record.resource_id.slice(0, 8)}
                          </span>
                        ) : null}
                      </Td>
                      <Td>
                        <StatusChip
                          status={record.outcome === "SUCCESS" ? "OK" : "FAILED"}
                          label={record.outcome}
                        />
                      </Td>
                      <Td className="max-w-[20rem] truncate text-muted" title={record.reason}>
                        {record.reason || "—"}
                      </Td>
                      <Td align="right" className="num text-xs text-muted">
                        {record.actor_id ?? "system"}
                      </Td>
                      <Td align="right" className="text-xs text-muted">
                        {formatDateTime(record.created_at)}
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
