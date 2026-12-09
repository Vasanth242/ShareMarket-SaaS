import { useCallback, useState } from "react";
import { Link } from "react-router-dom";
import {
  Badge,
  Banner,
  Button,
  EmptyState,
  ErrorState,
  LoadingRows,
  MetricCard,
  ModeBadge,
  PageHeader,
  Panel,
  StatusChip,
  Table,
  Td,
  Th,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { listInstances, runIndexReplay } from "../../services/instances";
import { getPaperPortfolio } from "../../services/portfolio";
import {
  formatDateTime,
  formatMoney,
  formatQuantity,
  formatSigned,
  pnlTone,
} from "../../lib/format";

const IST = "Asia/Kolkata";

function isTodayIst(iso: string): boolean {
  const formatter = new Intl.DateTimeFormat("en-CA", {
    timeZone: IST,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  });
  return formatter.format(new Date(iso)) === formatter.format(new Date());
}

/**
 * Index Average — PAPER.
 * Every figure comes from the paper portfolio API; nothing here is or implies live
 * execution.
 */
export function IndexPaperPage() {
  const instances = useAsync(useCallback(() => listInstances(), []));
  const portfolio = useAsync(useCallback(() => getPaperPortfolio(), []));
  const [replayBusy, setReplayBusy] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);

  const indexInstances = (instances.data ?? []).filter((item) => item.plugin_id === "index-avg");
  const positions = (portfolio.data?.positions ?? []).filter(
    (position) => position.strategy_slug === "index-avg"
  );
  const closed = (portfolio.data?.closed_trades ?? []).filter(
    (trade) => trade.strategy_slug === "index-avg"
  );

  // Index-specific figures only — never reuse portfolio-wide totals on a
  // strategy page, which would misattribute another strategy's exposure.
  const indexExposure = positions.reduce(
    (total, position) => total + Number(position.cost_basis),
    0
  );
  const indexPriced = positions.length > 0 && positions.every((position) => position.priced);
  const indexUnrealized = positions.reduce(
    (total, position) => total + Number(position.unrealized_pnl),
    0
  );
  const indexRealizedToday = closed
    .filter((trade) => isTodayIst(trade.closed_at))
    .reduce((total, trade) => total + Number(trade.realized_pnl), 0);

  async function replay(instanceId: string) {
    setReplayBusy(true);
    setNotice(null);
    try {
      const result = await runIndexReplay(instanceId, { events: [] });
      setNotice(
        `Replay accepted · health ${result.health} · ${result.actions.length} action(s).`
      );
      await instances.reload();
      await portfolio.reload();
    } catch {
      setNotice("Replay request failed. Provide tick events in the instance page to run a step.");
    } finally {
      setReplayBusy(false);
    }
  }

  return (
    <div>
      <PageHeader
        title="Index Average"
        subtitle="Simulated paper trading on NIFTY options. No broker order is ever placed."
        meta={
          <>
            <ModeBadge mode="PAPER" />
            <Badge tone="neutral" dot={false}>
              Simulated fills
            </Badge>
          </>
        }
      />

      <Banner tone="info">
        Paper only. Positions, fills and P&amp;L below are simulated from fixture market data and do
        not represent real trading performance.
      </Banner>

      {notice && (
        <div className="mt-3">
          <Banner tone="neutral">{notice}</Banner>
        </div>
      )}

      <div className="mt-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <MetricCard
          label="Open positions"
          value={String(positions.length)}
          hint="Index strategy only"
        />
        <MetricCard
          label="Realized (today)"
          value={formatMoney(indexRealizedToday)}
          tone={pnlTone(indexRealizedToday)}
          hint="Paper, average cost"
        />
        <MetricCard
          label="Open P&L"
          value={indexPriced ? formatSigned(indexUnrealized) : "—"}
          tone={indexPriced ? pnlTone(indexUnrealized) : "neutral"}
          hint={indexPriced ? "Synthetic marks" : "Marks unavailable"}
        />
        <MetricCard
          label="Gross exposure"
          value={formatMoney(indexExposure)}
          hint="Index cost basis"
        />
      </div>

      <div className="mt-4">
        <Panel title="Strategy instances" flush>
          {instances.loading ? (
            <div className="p-4"><LoadingRows rows={2} /></div>
          ) : instances.error ? (
            <div className="p-4"><ErrorState error={instances.error} onRetry={instances.reload} /></div>
          ) : indexInstances.length === 0 ? (
            <div className="p-4">
              <EmptyState
                title="No Index Average instance"
                hint="Create an instance for the index-avg strategy to begin paper trading."
                action={
                  <Link to="/instances">
                    <Button variant="primary">Create instance</Button>
                  </Link>
                }
              />
            </div>
          ) : (
            <Table caption="Index Average instances">
              <thead>
                <tr>
                  <Th>Instance</Th>
                  <Th>Status</Th>
                  <Th>Health</Th>
                  <Th>Mode</Th>
                  <Th align="right">Actions</Th>
                </tr>
              </thead>
              <tbody>
                {indexInstances.map((instance) => (
                  <tr key={instance.id}>
                    <Td>
                      <div className="text-text">{instance.name}</div>
                      <div className="text-xs text-subtle">{instance.plugin_id}</div>
                    </Td>
                    <Td><StatusChip status={instance.status} /></Td>
                    <Td><StatusChip status={instance.health} /></Td>
                    <Td><ModeBadge mode="PAPER" /></Td>
                    <Td align="right">
                      <Button
                        variant="secondary"
                        size="sm"
                        disabled={replayBusy || instance.status !== "RUNNING"}
                        onClick={() => void replay(instance.id)}
                      >
                        Replay ticks
                      </Button>
                    </Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </Panel>
      </div>

      <div className="mt-4">
        <Panel title="Paper positions" flush>
          {portfolio.loading ? (
            <div className="p-4"><LoadingRows rows={3} /></div>
          ) : portfolio.error ? (
            <div className="p-4"><ErrorState error={portfolio.error} onRetry={portfolio.reload} /></div>
          ) : positions.length === 0 ? (
            <div className="p-4">
              <EmptyState
                title="No open paper positions"
                hint="Positions appear after a paper entry is filled by the strategy."
              />
            </div>
          ) : (
            <Table caption="Paper positions">
              <thead>
                <tr>
                  <Th>Instrument</Th>
                  <Th>Instance</Th>
                  <Th align="right">Qty</Th>
                  <Th align="right">Avg cost</Th>
                  <Th align="right">Mark</Th>
                  <Th align="right">Open P&amp;L</Th>
                </tr>
              </thead>
              <tbody>
                {positions.map((position) => (
                  <tr key={`${position.instance_id}-${position.instrument_id}`}>
                    <Td className="num text-xs">{position.instrument_id}</Td>
                    <Td className="text-muted">{position.instance_name}</Td>
                    <Td align="right" className="num">{formatQuantity(position.quantity)}</Td>
                    <Td align="right" className="num">{formatQuantity(position.average_cost)}</Td>
                    <Td align="right" className="num">
                      {position.priced ? formatQuantity(position.mark_price) : "—"}
                    </Td>
                    <Td
                      align="right"
                      className={`num ${
                        pnlTone(position.unrealized_pnl) === "profit"
                          ? "text-profit"
                          : pnlTone(position.unrealized_pnl) === "loss"
                          ? "text-loss"
                          : "text-muted"
                      }`}
                    >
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
        <Panel title="Closed paper trades" flush>
          {closed.length === 0 ? (
            <div className="p-4">
              <EmptyState title="No closed paper trades yet" />
            </div>
          ) : (
            <Table caption="Closed paper trades">
              <thead>
                <tr>
                  <Th>Instrument</Th>
                  <Th align="right">Qty</Th>
                  <Th align="right">Realized</Th>
                  <Th>Closed</Th>
                </tr>
              </thead>
              <tbody>
                {closed.map((trade) => (
                  <tr key={`${trade.instance_id}-${trade.instrument_id}-${trade.closed_at}`}>
                    <Td className="num text-xs">{trade.instrument_id}</Td>
                    <Td align="right" className="num">{formatQuantity(trade.quantity)}</Td>
                    <Td
                      align="right"
                      className={`num ${
                        pnlTone(trade.realized_pnl) === "profit"
                          ? "text-profit"
                          : pnlTone(trade.realized_pnl) === "loss"
                          ? "text-loss"
                          : "text-muted"
                      }`}
                    >
                      {formatSigned(trade.realized_pnl)}
                    </Td>
                    <Td className="text-muted">{formatDateTime(trade.closed_at)}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </Panel>
      </div>
    </div>
  );
}
