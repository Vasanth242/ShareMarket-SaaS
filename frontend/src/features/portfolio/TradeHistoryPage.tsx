import { useCallback, useMemo, useState } from "react";
import {
  Badge,
  Banner,
  EmptyState,
  ErrorState,
  LoadingRows,
  MetricCard,
  PageHeader,
  Pagination,
  Panel,
  Select,
  Table,
  TableToolbar,
  Td,
  Th,
  useSortedRows,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { getPaperPortfolio } from "../../services/portfolio";
import { formatDateTime, formatMoney, formatQuantity, formatSigned, pnlTone } from "../../lib/format";

const PAGE_SIZE = 25;
type SortKey = "closed_at" | "realized_pnl" | "instrument_id" | "quantity";

export function TradeHistoryPage() {
  const portfolio = useAsync(useCallback(() => getPaperPortfolio(), []));
  const [page, setPage] = useState(1);
  const [strategyFilter, setStrategyFilter] = useState("all");

  const allTrades = portfolio.data?.closed_trades ?? [];
  const summary = portfolio.data?.summary;

  const filtered = useMemo(
    () =>
      strategyFilter === "all"
        ? allTrades
        : allTrades.filter((trade) => trade.strategy_slug === strategyFilter),
    [allTrades, strategyFilter]
  );

  const { rows, sortKey, direction, toggleSort } = useSortedRows(
    filtered,
    "closed_at" as SortKey,
    "desc"
  );

  const totalPages = Math.max(1, Math.ceil(rows.length / PAGE_SIZE));
  const currentPage = Math.min(page, totalPages);
  const pageRows = rows.slice((currentPage - 1) * PAGE_SIZE, currentPage * PAGE_SIZE);

  const strategies = useMemo(
    () => Array.from(new Set(allTrades.map((trade) => trade.strategy_slug))).sort(),
    [allTrades]
  );

  const realizedTotal = filtered.reduce((total, trade) => total + Number(trade.realized_pnl), 0);
  const wins = filtered.filter((trade) => Number(trade.realized_pnl) > 0).length;

  const toneClass = (value: string) => {
    const tone = pnlTone(value);
    return tone === "profit" ? "text-profit" : tone === "loss" ? "text-loss" : "text-muted";
  };

  const sortProps = (key: SortKey) => ({
    onSort: () => toggleSort(key as keyof (typeof rows)[number]),
    sorted: sortKey === key ? direction : null,
  });

  return (
    <div>
      <PageHeader
        title="Trade History"
        subtitle="Closed paper trade cycles, with realized P&L attributed to the originating instance."
        meta={
          <>
            <Badge tone="info" dot={false}>
              Paper
            </Badge>
            <span className="text-xs text-subtle">
              Average cost · zero fees · synthetic marks
            </span>
          </>
        }
      />

      <Banner tone="warn">
        Closed paper trades are simulated. This is not real trading performance.
      </Banner>

      <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <MetricCard
          label="Closed trades"
          value={String(filtered.length)}
          hint={strategyFilter === "all" ? "All strategies" : strategyFilter}
        />
        <MetricCard
          label="Realized (filtered)"
          value={formatMoney(realizedTotal)}
          tone={pnlTone(realizedTotal)}
        />
        <MetricCard
          label="Winning trades"
          value={filtered.length ? `${wins} / ${filtered.length}` : "—"}
          hint={
            filtered.length
              ? `${Math.round((wins / filtered.length) * 100)}% of closed`
              : undefined
          }
        />
        <MetricCard
          label="Realized today"
          value={summary ? formatMoney(summary.realized_today) : "—"}
          tone={pnlTone(summary?.realized_today)}
        />
      </div>

      <div className="mt-4">
        <Panel title="Closed trades" flush>
          <TableToolbar>
            <span className="text-xs text-muted">
              {filtered.length} closed trade{filtered.length === 1 ? "" : "s"}
            </span>
            {strategies.length > 1 && (
              <Select
                aria-label="Filter by strategy"
                value={strategyFilter}
                onChange={(event) => {
                  setStrategyFilter(event.target.value);
                  setPage(1);
                }}
                className="w-44"
              >
                <option value="all">All strategies</option>
                {strategies.map((slug) => (
                  <option key={slug} value={slug}>
                    {slug}
                  </option>
                ))}
              </Select>
            )}
          </TableToolbar>

          {portfolio.loading ? (
            <div className="p-4"><LoadingRows rows={4} /></div>
          ) : portfolio.error ? (
            <div className="p-4"><ErrorState error={portfolio.error} onRetry={portfolio.reload} /></div>
          ) : pageRows.length === 0 ? (
            <div className="p-4">
              <EmptyState
                title="No closed paper trades"
                hint="A trade appears here once its full quantity has been closed."
              />
            </div>
          ) : (
            <>
              <Table caption="Closed paper trades">
                <thead>
                  <tr>
                    <Th {...sortProps("instrument_id")}>Instrument</Th>
                    <Th>Strategy</Th>
                    <Th>Instance</Th>
                    <Th align="right" {...sortProps("quantity")}>Qty</Th>
                    <Th align="right">Entry value</Th>
                    <Th align="right">Exit value</Th>
                    <Th align="right" {...sortProps("realized_pnl")}>Realized</Th>
                    <Th {...sortProps("closed_at")}>Closed</Th>
                  </tr>
                </thead>
                <tbody>
                  {pageRows.map((trade) => (
                    <tr key={`${trade.instance_id}-${trade.instrument_id}-${trade.closed_at}`}>
                      <Td className="num text-xs">{trade.instrument_id}</Td>
                      <Td className="text-muted">{trade.strategy_slug}</Td>
                      <Td className="text-muted">{trade.instance_name}</Td>
                      <Td align="right" className="num">{formatQuantity(trade.quantity)}</Td>
                      <Td align="right" className="num">{formatMoney(trade.entry_value)}</Td>
                      <Td align="right" className="num">{formatMoney(trade.exit_value)}</Td>
                      <Td align="right" className={`num ${toneClass(trade.realized_pnl)}`}>
                        {formatSigned(trade.realized_pnl)}
                      </Td>
                      <Td className="text-xs text-muted">{formatDateTime(trade.closed_at)}</Td>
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
