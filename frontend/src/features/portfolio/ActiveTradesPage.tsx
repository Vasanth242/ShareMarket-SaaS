import { useCallback, useMemo, useState } from "react";
import {
  Badge,
  Banner,
  EmptyState,
  ErrorState,
  LoadingRows,
  MetricCard,
  PageHeader,
  Panel,
  Select,
  StatusChip,
  Table,
  Td,
  Th,
  useSortedRows,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { getPaperPortfolio, getReconciliation } from "../../services/portfolio";
import { formatMoney, formatQuantity, formatSigned, pnlTone } from "../../lib/format";

type SortKey = "instrument_id" | "quantity" | "average_cost" | "unrealized_pnl" | "strategy_slug";

function toneClass(value: string | null): string {
  const tone = pnlTone(value);
  return tone === "profit" ? "text-profit" : tone === "loss" ? "text-loss" : "text-muted";
}

export function ActiveTradesPage() {
  const portfolio = useAsync(useCallback(() => getPaperPortfolio(), []));
  const recon = useAsync(useCallback(() => getReconciliation(), []));
  const [strategyFilter, setStrategyFilter] = useState("all");

  const allPositions = portfolio.data?.positions ?? [];
  const summary = portfolio.data?.summary;
  const discrepancies = recon.data?.discrepancies ?? [];

  const filtered = useMemo(
    () =>
      strategyFilter === "all"
        ? allPositions
        : allPositions.filter((position) => position.strategy_slug === strategyFilter),
    [allPositions, strategyFilter]
  );

  const { rows, sortKey, direction, toggleSort } = useSortedRows(
    filtered,
    "unrealized_pnl" as SortKey,
    "desc"
  );

  const strategies = useMemo(
    () => Array.from(new Set(allPositions.map((position) => position.strategy_slug))).sort(),
    [allPositions]
  );

  const sortProps = (key: SortKey) => ({
    onSort: () => toggleSort(key as keyof (typeof rows)[number]),
    sorted: sortKey === key ? direction : null,
  });

  return (
    <div>
      <PageHeader
        title="Active Trades"
        subtitle="Open paper positions derived from filled paper orders, attributed by strategy and instance."
        meta={
          <>
            <Badge tone="info" dot={false}>
              Paper
            </Badge>
            <span className="text-xs text-subtle">
              Synthetic marks · average-cost accounting
            </span>
          </>
        }
      />

      <Banner tone="info">
        Paper only. Positions are simulated fills; no broker is contacted and no live position is
        represented here.
      </Banner>

      <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <MetricCard
          label="Open positions"
          value={summary ? String(summary.open_positions) : "—"}
          hint="Across all strategies"
        />
        <MetricCard
          label="Gross exposure"
          value={summary ? formatMoney(summary.gross_exposure) : "—"}
          hint="Cost basis"
        />
        <MetricCard
          label="Realized today"
          value={summary ? formatMoney(summary.realized_today) : "—"}
          tone={pnlTone(summary?.realized_today)}
        />
        <MetricCard
          label="Open P&L"
          value={summary?.priced ? formatSigned(summary.unrealized_pnl) : "—"}
          tone={summary?.priced ? pnlTone(summary?.unrealized_pnl) : "neutral"}
          hint={summary?.priced ? "All positions priced" : "Marks unavailable for some positions"}
        />
      </div>

      <div className="mt-4">
        <Panel
          title="Open positions"
          subtitle="An em dash means the value is unavailable, not zero."
          flush
          actions={
            strategies.length > 1 ? (
              <Select
                aria-label="Filter by strategy"
                value={strategyFilter}
                onChange={(event) => setStrategyFilter(event.target.value)}
                className="w-44"
              >
                <option value="all">All strategies</option>
                {strategies.map((slug) => (
                  <option key={slug} value={slug}>
                    {slug}
                  </option>
                ))}
              </Select>
            ) : null
          }
        >
          {portfolio.loading ? (
            <div className="p-4"><LoadingRows rows={4} /></div>
          ) : portfolio.error ? (
            <div className="p-4"><ErrorState error={portfolio.error} onRetry={portfolio.reload} /></div>
          ) : rows.length === 0 ? (
            <div className="p-4">
              <EmptyState
                title="No open paper positions"
                hint={
                  strategyFilter === "all"
                    ? "Positions appear after a strategy entry is filled."
                    : "No positions for this strategy."
                }
              />
            </div>
          ) : (
            <Table caption="Open paper positions">
              <thead>
                <tr>
                  <Th {...sortProps("instrument_id")}>Instrument</Th>
                  <Th {...sortProps("strategy_slug")}>Strategy</Th>
                  <Th>Instance</Th>
                  <Th align="right" {...sortProps("quantity")}>Qty</Th>
                  <Th align="right" {...sortProps("average_cost")}>Avg cost</Th>
                  <Th align="right">Mark</Th>
                  <Th align="right" {...sortProps("unrealized_pnl")}>Open P&amp;L</Th>
                </tr>
              </thead>
              <tbody>
                {rows.map((position) => (
                  <tr key={`${position.instance_id}-${position.instrument_id}`}>
                    <Td className="num text-xs">{position.instrument_id}</Td>
                    <Td className="text-muted">{position.strategy_slug}</Td>
                    <Td className="text-muted">{position.instance_name}</Td>
                    <Td align="right" className="num">{formatQuantity(position.quantity)}</Td>
                    <Td align="right" className="num">{formatQuantity(position.average_cost)}</Td>
                    <Td align="right" className="num">
                      {position.priced ? formatQuantity(position.mark_price) : "—"}
                    </Td>
                    <Td align="right" className={`num ${toneClass(position.unrealized_pnl)}`}>
                      {position.priced ? formatSigned(position.unrealized_pnl) : "—"}
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </Panel>
      </div>

      <div className="mt-4">
        <Panel title="State ↔ ledger reconciliation">
          {recon.loading ? (
            <LoadingRows rows={2} />
          ) : recon.error ? (
            <ErrorState error={recon.error} onRetry={recon.reload} />
          ) : recon.data?.ok ? (
            <div className="flex flex-wrap items-center gap-2 text-sm text-muted">
              <StatusChip status="OK" label="Matched" />
              <span>
                In agreement across {recon.data.instances_checked} instance(s). Read-only check.
              </span>
            </div>
          ) : (
            <div>
              <Banner tone="warn" title="Discrepancies detected">
                This report is read-only. No fills, quantities or strategy state were changed.
              </Banner>
              <div className="mt-3">
                <Table caption="Reconciliation discrepancies">
                  <thead>
                    <tr>
                      <Th>Type</Th>
                      <Th>Strategy</Th>
                      <Th>Instance</Th>
                      <Th>Instrument</Th>
                      <Th align="right">State qty</Th>
                      <Th align="right">Ledger qty</Th>
                    </tr>
                  </thead>
                  <tbody>
                    {discrepancies.map((item, index) => (
                      <tr key={`${item.instance_id}-${item.instrument_id}-${index}`}>
                        <Td>
                          <StatusChip status="WARN" label={item.type.replace(/_/g, " ")} />
                        </Td>
                        <Td className="text-muted">{item.strategy_slug}</Td>
                        <Td className="text-muted">{item.instance_name}</Td>
                        <Td className="num text-xs">{item.instrument_id}</Td>
                        <Td align="right" className="num">{item.state_quantity ?? "—"}</Td>
                        <Td align="right" className="num">{item.ledger_quantity ?? "—"}</Td>
                      </tr>
                    ))}
                  </tbody>
                </Table>
              </div>
            </div>
          )}
        </Panel>
      </div>
    </div>
  );
}
