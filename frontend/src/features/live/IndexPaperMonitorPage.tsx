import { useCallback, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import {
  Badge,
  Banner,
  Button,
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
import { formatDateTime, formatMoney, formatQuantity, formatSigned, relativeAge } from "../../lib/format";
import {
  getIndexPaperEvents,
  getIndexPaperHealth,
  getIndexPaperOverview,
  getIndexPaperPositions,
  getIndexPaperRuntime,
  getIndexPaperTrades,
  startIndexPaperRuntime,
  stopIndexPaperRuntime,
  type IndexPaperEvent,
  type IndexPaperHealth,
  type IndexPaperOverview,
  type IndexPaperPosition,
  type IndexPaperRuntime,
  type IndexPaperTrade,
} from "../../services/indexPaper";

function usePolling<T>(load: () => Promise<T>, interval: number) {
  const [data, setData] = useState<T>();
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [updated, setUpdated] = useState<Date | null>(null);
  const active = useRef(true);
  const busy = useRef(false);
  const loadRef = useRef(load);
  loadRef.current = load;

  const refresh = useCallback(async () => {
    if (busy.current) return;
    busy.current = true;
    try {
      const value = await loadRef.current();
      if (active.current) {
        setData(value);
        setError(null);
        setUpdated(new Date());
      }
    } catch (caught) {
      if (active.current) setError(caught instanceof Error ? caught.message : "Request failed");
    } finally {
      busy.current = false;
      if (active.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    active.current = true;
    let timer: number | undefined;
    const tick = async () => {
      await refresh();
      if (active.current) timer = window.setTimeout(tick, interval);
    };
    void tick();
    return () => {
      active.current = false;
      if (timer) window.clearTimeout(timer);
    };
  }, [interval, refresh]);

  return { data, error, loading, updated, refresh };
}

function eventLabel(value: string): string {
  return value.replace(/_/g, " ").toLowerCase().replace(/\b\w/g, (c) => c.toUpperCase());
}

export function IndexPaperMonitorPage() {
  const overview = usePolling(getIndexPaperOverview, 5000);
  const positions = usePolling(getIndexPaperPositions, 3000);
  const trades = usePolling(getIndexPaperTrades, 10000);
  const events = usePolling(() => getIndexPaperEvents(50), 3000);
  const health = usePolling(getIndexPaperHealth, 5000);
  const runtime = usePolling(getIndexPaperRuntime, 5000);
  const [actionBusy, setActionBusy] = useState(false);
  const [actionNotice, setActionNotice] = useState<string | null>(null);
  const runtimeUnavailable = Boolean(runtime.error);
  const error = overview.error ?? positions.error ?? trades.error ?? events.error ?? health.error;
  const freshness = overview.data?.freshness ?? "UNKNOWN";

  async function controlRuntime(action: "start" | "stop") {
    const phrase = action === "start" ? "START INDEX-AVG PAPER" : "STOP INDEX-AVG PAPER";
    if (!window.confirm(`${phrase}? This affects PAPER only.`)) return;
    setActionBusy(true);
    setActionNotice(null);
    try {
      const result = action === "start"
        ? await startIndexPaperRuntime()
        : await stopIndexPaperRuntime();
      setActionNotice(`Runtime ${result.status}.`);
      await runtime.refresh();
    } catch (caught) {
      setActionNotice(caught instanceof Error ? caught.message : "Runtime action failed.");
    } finally {
      setActionBusy(false);
    }
  }

  return (
    <div className="space-y-5 overflow-x-hidden">
      <PageHeader
        title="Index-avg PAPER Monitor"
        subtitle="Original Index-avg decision logic running in an isolated paper runner. No broker order capability is exposed."
        meta={
          <>
            <ModeBadge mode="PAPER" />
            <Badge tone="neutral">Simulated fills only</Badge>
            <Badge tone={freshness === "FRESH" ? "profit" : freshness === "STALE" ? "loss" : "warn"}>
              {freshness}
            </Badge>
            <StatusChip status={runtime.data?.status ?? "UNKNOWN"} />
          </>
        }
        actions={
          <div className="flex items-center gap-2">
            <Button
              variant="primary"
              size="sm"
              disabled={actionBusy || runtimeUnavailable || runtime.data?.status === "RUNNING"}
              onClick={() => void controlRuntime("start")}
            >
              Start PAPER
            </Button>
            <Button
              variant="danger"
              size="sm"
              disabled={actionBusy || runtimeUnavailable || runtime.data?.status !== "RUNNING"}
              onClick={() => void controlRuntime("stop")}
            >
              Stop PAPER
            </Button>
          </div>
        }
      />

      {actionNotice ? <Banner tone="neutral">{actionNotice}</Banner> : null}
      {runtimeUnavailable ? (
        <Banner tone="warn" title="PAPER runtime access restricted">
          This account is not authorized to view or control this PAPER runtime.
        </Banner>
      ) : null}
      {runtime.data?.last_error ? (
        <Banner tone="warn" title="PAPER runtime error">{runtime.data.last_error}</Banner>
      ) : null}

      <Banner tone="info">
        PAPER results are simulated from the isolated runner’s persisted fills. They are never
        broker-confirmed and never enter ST/live accounting.
      </Banner>
      {error ? <Banner tone="warn" title="Paper monitoring endpoint unavailable">{error}</Banner> : null}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard label="Paper positions" value={overview.data?.open_positions ?? "—"} hint="Open or reconciliation-required" />
        <MetricCard label="Signals today" value={overview.data?.signals_today ?? "—"} hint="Original strategy events" tone="info" />
        <MetricCard label="Paper entries" value={overview.data?.entries_today ?? "—"} hint="Simulated fills" />
        <MetricCard
          label="Realised P&L"
          value={overview.data?.realized_pnl == null ? "UNVERIFIED" : formatSigned(overview.data.realized_pnl)}
          hint="Simulated fills only"
          tone={overview.data?.realized_pnl == null ? "warn" : undefined}
        />
        <MetricCard
          label="Unrealised P&L"
          value={overview.data?.unrealized_pnl == null ? "UNVERIFIED" : formatSigned(overview.data.unrealized_pnl)}
          hint="Fresh feed mark required"
          tone="warn"
        />
        <MetricCard label="Closed trades today" value={overview.data?.closed_trades_today ?? "—"} hint="Paper-only accounting" />
        <MetricCard label="Events today" value={overview.data?.events_today ?? "—"} hint="Including signals/errors" />
        <MetricCard
          label="Last event"
          value={overview.data?.last_event_at ? relativeAge(overview.data.last_event_at) : "—"}
          hint={overview.updated ? `API refresh ${relativeAge(overview.updated.toISOString())}` : "No refresh"}
          tone={freshness === "STALE" ? "loss" : "neutral"}
        />
      </div>

      <Panel title="Open paper positions" subtitle="Status RECONCILIATION_REQUIRED blocks further paper actions.">
        {positions.loading ? <LoadingRows rows={3} /> : positions.error ? (
          <ErrorState error={new Error(positions.error)} onRetry={positions.refresh} />
        ) : (positions.data?.results ?? []).length === 0 ? (
          <div className="py-8 text-center text-sm text-muted">No open paper positions.</div>
        ) : (
          <Table caption="Index-avg paper positions">
            <thead><tr>
              <Th>Symbol</Th><Th>Side</Th><Th>Status</Th><Th align="right">Qty</Th>
              <Th align="right">Remaining</Th><Th align="right">Entry</Th><Th align="right">SL</Th>
              <Th align="right">T1 / T2</Th><Th align="right">Unrealised</Th><Th>Protection</Th>
            </tr></thead>
            <tbody>
              {(positions.data?.results ?? []).map((p) => (
                <tr key={p.position_id} className="border-b border-border last:border-0">
                  <Td className="font-medium">{p.symbol}</Td>
                  <Td>{p.side}</Td>
                  <Td><StatusChip status={p.status} /></Td>
                  <Td align="right" className="num">{formatQuantity(p.quantity)}</Td>
                  <Td align="right" className="num">{formatQuantity(p.remaining_quantity)}</Td>
                  <Td align="right" className="num">{formatMoney(p.entry_price)}</Td>
                  <Td align="right" className="num">{formatMoney(p.stop_price)}</Td>
                  <Td align="right" className="num">{formatMoney(p.target1)} / {formatMoney(p.target2)}</Td>
                  <Td align="right" className="num">{p.unrealized_pnl ? formatSigned(p.unrealized_pnl) : "UNVERIFIED"}</Td>
                  <Td><StatusChip status={p.protection_status} /></Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </Panel>

      <div className="grid gap-4 xl:grid-cols-2">
        <Panel title="Paper trades" subtitle="Realised P&L from simulated entry/exit fills.">
          {trades.loading ? <LoadingRows rows={3} /> : (trades.data?.results ?? []).length === 0 ? (
            <div className="py-8 text-center text-sm text-muted">No closed paper trades.</div>
          ) : (
            <Table caption="Paper trades">
              <thead><tr><Th>Closed</Th><Th>Symbol</Th><Th align="right">Qty</Th><Th align="right">P&amp;L</Th><Th>Reason</Th></tr></thead>
              <tbody>
                {(trades.data?.results ?? []).map((t) => (
                  <tr key={t.trade_id} className="border-b border-border last:border-0">
                    <Td className="whitespace-nowrap text-muted">{formatDateTime(t.closed_at)}</Td>
                    <Td>{t.symbol}</Td>
                    <Td align="right" className="num">{formatQuantity(t.quantity)}</Td>
                    <Td align="right" className="num font-medium">{formatSigned(t.realized_pnl)}</Td>
                    <Td className="text-muted">{t.exit_reason || "—"}</Td>
                  </tr>
                ))}
              </tbody>
            </Table>
          )}
        </Panel>
        <Panel title="Runner health" subtitle="Ingestion lag and quarantine are visible.">
          {health.loading ? <LoadingRows rows={3} /> : (
            <div className="space-y-3 text-sm">
              <div className="flex items-center justify-between gap-2">
                <span className="text-muted">Runner heartbeat</span>
                <StatusChip status={health.data?.heartbeat_freshness ?? "UNKNOWN"} />
              </div>
              <div className="flex items-center justify-between gap-2">
                <span className="text-muted">Heartbeat age</span>
                <span>{health.data?.heartbeat_age_seconds == null ? "—" : `${health.data.heartbeat_age_seconds}s`}</span>
              </div>
              {(health.data?.ingestion ?? []).length === 0 ? (
                <div className="text-muted">No ingestion state yet.</div>
              ) : (
                (health.data?.ingestion ?? []).map((s) => (
                  <div key={s.file_name} className="rounded-md border border-border p-2 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="truncate font-medium" title={s.file_name}>{s.file_name}</span>
                      <StatusChip status={s.health} />
                    </div>
                    <div className="mt-1 text-muted">
                      {s.events_processed} processed · {s.events_quarantined} quarantined · {s.offset}/{s.file_size} bytes
                    </div>
                    {s.last_error ? <div className="mt-1 text-loss">{s.last_error}</div> : null}
                  </div>
                ))
              )}
              <div className="text-xs text-muted">Server time: {formatDateTime(health.data?.server_time)}</div>
            </div>
          )}
        </Panel>
      </div>

      <Panel title="Paper event stream" subtitle="Signals, simulated orders, SL events and reconciliation states.">
        {events.loading ? <LoadingRows rows={3} /> : (events.data?.results ?? []).length === 0 ? (
          <div className="py-8 text-center text-sm text-muted">No paper telemetry yet.</div>
        ) : (
          <Table caption="Paper events">
            <thead><tr><Th>Time</Th><Th>Event</Th><Th>Symbol</Th><Th>Status</Th><Th>Order</Th><Th>Provenance</Th></tr></thead>
            <tbody>
              {(events.data?.results ?? []).map((e: IndexPaperEvent) => (
                <tr key={e.event_id} className="border-b border-border last:border-0">
                  <Td className="whitespace-nowrap text-muted">{formatDateTime(e.timestamp_utc)}</Td>
                  <Td>{eventLabel(e.event_type)}</Td>
                  <Td>{e.symbol || "—"}</Td>
                  <Td><StatusChip status={e.status || "UNKNOWN"} /></Td>
                  <Td className="text-muted">{e.order_id || "—"}</Td>
                  <Td><Badge tone={e.provenance === "manual_operator_close" ? "warn" : "neutral"}>{e.provenance}</Badge></Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </Panel>
    </div>
  );
}
