import { useCallback, useMemo, useState } from "react";
import {
  Badge,
  Banner,
  EmptyState,
  ErrorState,
  LoadingRows,
  MetricCard,
  ModeBadge,
  PageHeader,
  Pagination,
  Panel,
  ProgressMeter,
  Select,
  StatusChip,
  Table,
  TableToolbar,
  Td,
  Th,
  useSortedRows,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { listPaperOrders } from "../../services/execution";
import { getDailyLossStatus, listRiskDecisions } from "../../services/risk";
import { formatDateTime, formatMoney, formatQuantity, formatSigned, pnlTone } from "../../lib/format";

const PAGE_SIZE = 25;
type SortKey = "created_at" | "instrument_id" | "status" | "quantity";

export function PaperOrdersPage() {
  const orders = useAsync(useCallback(() => listPaperOrders(), []));
  const decisions = useAsync(useCallback(() => listRiskDecisions(), []));
  const daily = useAsync(useCallback(() => getDailyLossStatus(), []));

  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("all");

  const allOrders = orders.data ?? [];
  const filtered = useMemo(
    () =>
      statusFilter === "all"
        ? allOrders
        : allOrders.filter((order) => order.status === statusFilter),
    [allOrders, statusFilter]
  );

  const { rows, sortKey, direction, toggleSort } = useSortedRows(
    filtered,
    "created_at" as SortKey,
    "desc"
  );

  const totalPages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  const currentPage = Math.min(page, totalPages);
  const pageRows = rows.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);

  const statuses = useMemo(
    () => Array.from(new Set(allOrders.map((order) => order.status))).sort(),
    [allOrders]
  );

  const filled = allOrders.filter((order) => order.status === "FILLED").length;
  const rejected = (decisions.data ?? []).filter((decision) => !decision.approved).length;
  const dailyLimit = Number(daily.data?.limit ?? 0);
  const dailyLoss = Math.abs(Math.min(0, Number(daily.data?.daily_pnl ?? 0)));

  const sortProps = (key: SortKey) => ({
    onSort: () => toggleSort(key as keyof (typeof rows)[number]),
    sorted: sortKey === key ? direction : null,
  });

  return (
    <div>
      <PageHeader
        title="Paper Orders & Risk"
        subtitle="Simulated executions and central risk decisions. No broker order is ever placed."
        meta={
          <>
            <ModeBadge mode="PAPER" />
            <Badge tone="neutral" dot={false}>
              Fill model: immediate_full
            </Badge>
          </>
        }
      />

      <Banner tone="info">
        Paper only. Fills are an explicit simulation and do not reproduce real broker execution,
        slippage or liquidity.
      </Banner>

      <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <MetricCard
          label="Paper orders"
          value={String(allOrders.length)}
          hint={`${filled} filled`}
        />
        <MetricCard
          label="Risk rejections"
          value={String(rejected)}
          hint="Across all intents"
          tone={rejected > 0 ? "warn" : "neutral"}
        />
        <MetricCard
          label="Daily P&L"
          value={formatSigned(daily.data?.daily_pnl)}
          tone={pnlTone(daily.data?.daily_pnl)}
          hint="Since first evaluation today"
        />
        <MetricCard
          label="Daily loss limit"
          value={formatMoney(daily.data?.limit)}
          hint={
            daily.data?.status === "BREACHED"
              ? "Breached — new entries blocked"
              : daily.data?.status ?? "unknown"
          }
          tone={daily.data?.status === "BREACHED" ? "loss" : "neutral"}
        />
      </div>

      <div className="mt-4 grid gap-4 lg:grid-cols-3">
        <Panel title="Daily loss guardrail" className="lg:col-span-1">
          {daily.loading ? (
            <LoadingRows rows={2} />
          ) : daily.error ? (
            <ErrorState error={daily.error} onRetry={daily.reload} />
          ) : (
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-sm text-muted">Status</span>
                <StatusChip status={daily.data?.status ?? "UNKNOWN"} />
              </div>
              <ProgressMeter
                label="Loss used"
                value={dailyLimit > 0 ? dailyLoss : null}
                max={dailyLimit > 0 ? dailyLimit : null}
                tone={daily.data?.status === "BREACHED" ? "loss" : "warn"}
                caption={
                  dailyLimit > 0
                    ? `${formatMoney(dailyLoss)} of ${formatMoney(dailyLimit)}`
                    : "Loss limit disabled"
                }
              />
              <p className="text-xs text-subtle">{daily.data?.reason}</p>
              <p className="text-xs text-subtle">
                Entry-only paper guardrail. It never creates exits or liquidates positions.
              </p>
            </div>
          )}
        </Panel>

        <Panel title="Recent risk decisions" className="lg:col-span-2" flush>
          {decisions.loading ? (
            <div className="p-4"><LoadingRows rows={3} /></div>
          ) : decisions.error ? (
            <div className="p-4"><ErrorState error={decisions.error} onRetry={decisions.reload} /></div>
          ) : (decisions.data ?? []).length === 0 ? (
            <div className="p-4"><EmptyState title="No risk decisions yet" /></div>
          ) : (
            <Table caption="Risk decisions">
              <thead>
                <tr>
                  <Th>Decision</Th>
                  <Th>Strategy</Th>
                  <Th>Instance</Th>
                  <Th>Reasons</Th>
                  <Th align="right">Time</Th>
                </tr>
              </thead>
              <tbody>
                {(decisions.data ?? []).slice(0, 8).map((decision) => (
                  <tr key={decision.id}>
                    <Td>
                      <div className="flex flex-col gap-1">
                        <StatusChip
                          status={decision.approved ? "ACTIVE" : "FAILED"}
                          label={decision.approved ? "Approved" : "Rejected"}
                        />
                        <span className="num text-[11px] text-subtle">{decision.code}</span>
                      </div>
                    </Td>
                    <Td className="text-muted">{decision.strategy_slug ?? "—"}</Td>
                    <Td className="text-muted">{decision.instance_name ?? "—"}</Td>
                    <Td className="max-w-[22rem] truncate text-muted" title={decision.reasons.join("; ")}>
                      {decision.reasons.join("; ") || "—"}
                    </Td>
                    <Td align="right" className="text-xs text-muted">
                      {formatDateTime(decision.created_at)}
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </Panel>
      </div>

      <div className="mt-4">
        <Panel title="Paper orders" flush>
          <TableToolbar>
            <span className="text-xs text-muted">
              {filtered.length} order{filtered.length === 1 ? "" : "s"}
            </span>
            {statuses.length > 1 && (
              <Select
                aria-label="Filter by status"
                value={statusFilter}
                onChange={(event) => {
                  setStatusFilter(event.target.value);
                  setPage(1);
                }}
                className="w-44"
              >
                <option value="all">All statuses</option>
                {statuses.map((status) => (
                  <option key={status} value={status}>
                    {status}
                  </option>
                ))}
              </Select>
            )}
          </TableToolbar>

          {orders.loading ? (
            <div className="p-4"><LoadingRows rows={4} /></div>
          ) : orders.error ? (
            <div className="p-4"><ErrorState error={orders.error} onRetry={orders.reload} /></div>
          ) : pageRows.length === 0 ? (
            <div className="p-4">
              <EmptyState
                title="No paper orders"
                hint="Orders appear after an approved intent is executed."
              />
            </div>
          ) : (
            <>
              <Table caption="Paper orders">
                <thead>
                  <tr>
                    <Th>Order</Th>
                    <Th {...sortProps("instrument_id")}>Instrument</Th>
                    <Th>Strategy</Th>
                    <Th>Type</Th>
                    <Th>Side</Th>
                    <Th align="right" {...sortProps("quantity")}>Qty</Th>
                    <Th align="right">Filled</Th>
                    <Th align="right">Price</Th>
                    <Th {...sortProps("status")}>Status</Th>
                    <Th {...sortProps("created_at")}>Created</Th>
                  </tr>
                </thead>
                <tbody>
                  {pageRows.map((order) => (
                    <tr key={order.id}>
                      <Td className="num text-[11px] text-subtle">{order.id.slice(0, 8)}</Td>
                      <Td className="num text-xs">{order.instrument_id}</Td>
                      <Td className="text-muted">{order.strategy_slug}</Td>
                      <Td className="text-muted text-xs">{order.intent_type}</Td>
                      <Td className={order.side === "BUY" ? "text-profit" : "text-loss"}>
                        {order.side}
                      </Td>
                      <Td align="right" className="num">{formatQuantity(order.quantity)}</Td>
                      <Td align="right" className="num">{formatQuantity(order.filled_quantity)}</Td>
                      <Td align="right" className="num">
                        {order.price ? formatQuantity(order.price) : "—"}
                      </Td>
                      <Td><StatusChip status={order.status} /></Td>
                      <Td className="text-xs text-muted">{formatDateTime(order.created_at)}</Td>
                    </tr>
                  ))}
                </tbody>
              </Table>
              <Pagination
                page={currentPage}
                pageSize={PAGE_SIZE}
                total={rows.length}
                onPageChange={setPage}
              />
            </>
          )}
        </Panel>
      </div>
    </div>
  );
}
