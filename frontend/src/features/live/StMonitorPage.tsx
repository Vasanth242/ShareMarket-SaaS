import { useCallback, useEffect, useRef, useState } from "react";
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
  Td,
  Th,
  Table,
} from "../../components/ui";
import { formatDateTime, formatMoney, formatQuantity, formatSigned, relativeAge } from "../../lib/format";
import {
  getStMonitorAnalytics,
  getStMonitorEvents,
  getStMonitorHealth,
  getStMonitorOrders,
  getStMonitorOverview,
  getStMonitorPositions,
  getStMonitorTrades,
  type StMonitorAnalytics,
  type StMonitorEvent,
  type StMonitorHealth,
  type StMonitorOverview,
  type StMonitorPosition,
  type StMonitorTrade,
} from "../../services/stMonitor";

interface Polled<T> {
  data: T | undefined;
  error: string | null;
  loading: boolean;
  lastUpdated: Date | null;
  refresh: () => Promise<void>;
}

function usePolling<T>(load: () => Promise<T>, intervalMs: number): Polled<T> {
  const [data, setData] = useState<T>();
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const inFlight = useRef(false);
  const active = useRef(true);
  const loadRef = useRef(load);
  loadRef.current = load;

  const refresh = useCallback(async () => {
    if (inFlight.current) return;
    inFlight.current = true;
    try {
      const next = await loadRef.current();
      if (!active.current) return;
      setData(next);
      setError(null);
      setLastUpdated(new Date());
    } catch (caught) {
      if (!active.current) return;
      setError(caught instanceof Error ? caught.message : "Request failed");
    } finally {
      inFlight.current = false;
      if (active.current) setLoading(false);
    }
  }, []);

  useEffect(() => {
    active.current = true;
    let timer: number | undefined;
    const tick = async () => {
      await refresh();
      if (active.current) timer = window.setTimeout(tick, intervalMs);
    };
    void tick();
    return () => {
      active.current = false;
      if (timer) window.clearTimeout(timer);
    };
  }, [intervalMs, refresh]);

  return { data, error, loading, lastUpdated, refresh };
}

function eventLabel(value: string): string {
  return value.replace(/_/g, " ").toLowerCase().replace(/\b\w/g, (char) => char.toUpperCase());
}

function eventTone(event: StMonitorEvent): "loss" | "warn" | "info" | "neutral" | "profit" {
  if (
    event.event_type.includes("CRITICAL") ||
    event.event_type.includes("PROTECTION_FAILED") ||
    event.event_type.includes("UNCERTAIN") ||
    event.event_type.endsWith("_ERROR")
  ) {
    return "loss";
  }
  if (event.provenance === "broker_confirmed") return "profit";
  if (event.provenance === "broker_submitted" || event.event_type.endsWith("_SUBMITTED")) return "info";
  if (event.event_type.startsWith("SERVICE_") || event.event_type === "HEARTBEAT") return "neutral";
  return "warn";
}

function activityCategory(event: StMonitorEvent): string {
  if (
    event.event_type.includes("CRITICAL") ||
    event.event_type.includes("PROTECTION_FAILED") ||
    event.event_type.includes("UNCERTAIN") ||
    event.event_type.endsWith("_ERROR")
  ) {
    return "CRITICAL ALERT";
  }
  if (event.event_type.startsWith("SERVICE_") || event.event_type === "HEARTBEAT") {
    return "SYSTEM EVENT";
  }
  if (event.provenance.startsWith("broker") || event.event_type.includes("STOPLOSS")) {
    return "BROKER EVENT";
  }
  return "STRATEGY EVENT";
}

function provenanceBadge(value: string) {
  const label = value === "broker_confirmed" ? "BROKER CONFIRMED" : eventLabel(value);
  return (
    <Badge tone={value === "broker_confirmed" ? "profit" : value === "broker_unverified" ? "warn" : "neutral"}>
      {label}
    </Badge>
  );
}

function duration(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) return "—";
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor((seconds % 3600) / 60);
  return hours > 0 ? `${hours}h ${minutes}m` : `${minutes}m`;
}

function freshnessBadge(label: string) {
  const tone = label === "LIVE" ? "profit" : label === "DELAYED" ? "warn" : label === "STALE" ? "loss" : "neutral";
  return <Badge tone={tone}>{label}</Badge>;
}

function ScannerPanel({ events }: { events: Polled<{ results: StMonitorEvent[] }> }) {
  const rows = (events.data?.results ?? []).filter((event) =>
    [
      "WATCHLIST",
      "RECLAIM",
      "BREAKOUT",
      "ENTRY_SIGNAL",
      "ENTRY",
      "INVALIDATED",
      "RISK_FILTER",
      "BROKER_MARGIN_SIZING_FAILED",
      "BROKER_MARGIN_SIZING_INVALID",
    ].includes(event.event_type)
  );

  return (
    <Panel
      title="Live scanner"
      subtitle="Strategy-reported signals. None of these is a broker execution."
      className="xl:col-span-2"
      actions={<Badge tone="neutral">{rows.length} recent</Badge>}
    >
      {events.loading ? (
        <LoadingRows rows={4} />
      ) : events.error ? (
        <ErrorState error={new Error(events.error)} onRetry={events.refresh} />
      ) : rows.length === 0 ? (
        <div className="py-8 text-center text-sm text-muted">
          No scanner events received yet. Telemetry may be disabled or the ST service idle.
        </div>
      ) : (
        <Table caption="Live scanner events">
          <thead>
            <tr>
              <Th>Time (IST)</Th>
              <Th>Event</Th>
              <Th>Symbol</Th>
              <Th>Side</Th>
              <Th align="right">Price</Th>
              <Th>State</Th>
              <Th>Reason</Th>
            </tr>
          </thead>
          <tbody>
            {rows.map((event) => {
              const metadata = (event.payload.metadata ?? {}) as Record<string, unknown>;
              const price = (event.payload.price as string | number | null) ?? null;
              return (
                <tr key={event.event_id} className="border-b border-border last:border-0">
                  <Td className="whitespace-nowrap text-muted">{formatDateTime(event.timestamp_utc)}</Td>
                  <Td>
                    <StatusChip status={event.event_type} label={eventLabel(event.event_type)} />
                  </Td>
                  <Td className="font-medium">{event.symbol || "—"}</Td>
                  <Td>{event.side || "—"}</Td>
                  <Td align="right" className="num">{formatMoney(price)}</Td>
                  <Td className="text-muted">{event.status || "—"}</Td>
                  <Td className="max-w-[18rem] truncate text-muted" title={String(event.payload.reason ?? "")}>
                    {String(event.payload.reason ?? metadata.note ?? "—")}
                  </Td>
                </tr>
              );
            })}
          </tbody>
        </Table>
      )}
    </Panel>
  );
}

function OrdersPanel({ orders }: { orders: Polled<{ results: StMonitorEvent[] }> }) {
  return (
    <Panel title="Live orders" subtitle="Submitted is not filled; only broker-confirmed events are fills.">
      {orders.loading ? (
        <LoadingRows rows={4} />
      ) : orders.error ? (
        <ErrorState error={new Error(orders.error)} onRetry={orders.refresh} />
      ) : (orders.data?.results ?? []).length === 0 ? (
        <div className="py-8 text-center text-sm text-muted">No order events received today.</div>
      ) : (
        <Table caption="Live orders">
          <thead>
            <tr>
              <Th>Time (IST)</Th>
              <Th>Order</Th>
              <Th>Symbol / Side</Th>
              <Th>Status</Th>
              <Th align="right">Qty</Th>
              <Th align="right">Fill price</Th>
              <Th>Provenance</Th>
            </tr>
          </thead>
          <tbody>
            {(orders.data?.results ?? []).map((event) => (
              <tr key={event.event_id} className="border-b border-border last:border-0">
                <Td className="whitespace-nowrap text-muted">{formatDateTime(event.timestamp_utc)}</Td>
                <Td className="font-medium">{eventLabel(event.event_type)}</Td>
                <Td>
                  {event.symbol || "—"} {event.side ? `· ${event.side}` : ""}
                </Td>
                <Td><StatusChip status={event.status || "UNKNOWN"} /></Td>
                <Td align="right" className="num">{formatQuantity(event.payload.filled_quantity as string | null)}</Td>
                <Td align="right" className="num">{formatMoney(event.payload.price as string | null)}</Td>
                <Td>{provenanceBadge(event.provenance)}</Td>
              </tr>
            ))}
          </tbody>
        </Table>
      )}
    </Panel>
  );
}

function PositionsPanel({ positions }: { positions: Polled<{ results: StMonitorPosition[]; count: number }> }) {
  const rows = positions.data?.results ?? [];
  return (
    <Panel title="Open positions" subtitle="Strategy and broker values are shown separately and never merged.">
      {positions.loading ? (
        <LoadingRows rows={3} />
      ) : positions.error ? (
        <ErrorState error={new Error(positions.error)} onRetry={positions.refresh} />
      ) : rows.length === 0 ? (
        <div className="py-8 text-center text-sm text-muted">No broker-confirmed open positions.</div>
      ) : (
        <Table caption="Open positions">
          <thead>
            <tr>
              <Th>Symbol</Th>
              <Th>Side</Th>
              <Th align="right">Strategy qty</Th>
              <Th align="right">Broker qty</Th>
              <Th align="right">Strategy entry</Th>
              <Th align="right">Broker entry</Th>
              <Th align="right">SL</Th>
              <Th align="right">T1 / T2</Th>
              <Th align="right">Unrealised</Th>
              <Th>Protection</Th>
            </tr>
          </thead>
          <tbody>
            {rows.map((position) => (
              <tr key={position.snapshot_id} className="border-b border-border last:border-0">
                <Td className="font-medium">{position.symbol}</Td>
                <Td>{position.side || "—"}</Td>
                <Td align="right" className="num">{formatQuantity(position.strategy_quantity)}</Td>
                <Td align="right" className="num">{formatQuantity(position.broker_quantity)}</Td>
                <Td align="right" className="num">{formatMoney(position.strategy_entry_price)}</Td>
                <Td align="right" className="num">{formatMoney(position.broker_entry_price)}</Td>
                <Td align="right" className="num">{formatMoney(position.strategy_sl)}</Td>
                <Td align="right" className="num">
                  {formatMoney(position.target1)} / {formatMoney(position.target2)}
                </Td>
                <Td align="right" className="num">
                  {position.unrealized_pnl ? formatSigned(position.unrealized_pnl) : "UNVERIFIED"}
                </Td>
                <Td><StatusChip status={position.protection_status} /></Td>
              </tr>
            ))}
          </tbody>
        </Table>
      )}
    </Panel>
  );
}

function TradesPanel({ trades }: { trades: Polled<{ results: StMonitorTrade[]; count: number }> }) {
  const rows = trades.data?.results ?? [];
  return (
    <Panel title="Trade history" subtitle="Realised P&L uses broker-confirmed executions only.">
      {trades.loading ? (
        <LoadingRows rows={3} />
      ) : trades.error ? (
        <ErrorState error={new Error(trades.error)} onRetry={trades.refresh} />
      ) : rows.length === 0 ? (
        <div className="py-8 text-center text-sm text-muted">No completed broker-confirmed trades yet.</div>
      ) : (
        <Table caption="Trade history">
          <thead>
            <tr>
              <Th>Opened (IST)</Th>
              <Th>Symbol / Side</Th>
              <Th align="right">Entry qty</Th>
              <Th align="right">Exit qty</Th>
              <Th align="right">Remaining</Th>
              <Th align="right">Realised P&amp;L</Th>
              <Th>Status</Th>
              <Th align="right">Holding</Th>
            </tr>
          </thead>
          <tbody>
            {rows.map((trade) => (
              <tr key={trade.position_key} className="border-b border-border last:border-0">
                <Td className="whitespace-nowrap text-muted">{formatDateTime(trade.opened_at)}</Td>
                <Td>
                  <span className="font-medium">{trade.symbol}</span>{" "}
                  <span className="text-muted">{trade.side}</span>
                </Td>
                <Td align="right" className="num">{formatQuantity(trade.entry_quantity)}</Td>
                <Td align="right" className="num">{formatQuantity(trade.exit_quantity)}</Td>
                <Td align="right" className="num">{formatQuantity(trade.remaining_quantity)}</Td>
                <Td align="right" className="num font-medium">{formatSigned(trade.realized_pnl)}</Td>
                <Td><StatusChip status={trade.status} /></Td>
                <Td align="right" className="num text-muted">{duration(trade.holding_seconds)}</Td>
              </tr>
            ))}
          </tbody>
        </Table>
      )}
    </Panel>
  );
}

function HealthPanel({
  health,
  overview,
}: {
  health: Polled<StMonitorHealth>;
  overview: Polled<StMonitorOverview>;
}) {
  const data = health.data;
  const heartbeatMeta = (data?.last_heartbeat?.payload.metadata ?? {}) as Record<string, unknown>;
  const telemetry = (heartbeatMeta.telemetry ?? {}) as Record<string, unknown>;
  const dropped = Number(telemetry.dropped ?? telemetry.dropped_events ?? 0);

  return (
    <Panel title="Risk & health" subtitle="Freshness and ingestion health, not trading signals.">
      {health.loading ? (
        <LoadingRows rows={3} />
      ) : health.error ? (
        <ErrorState error={new Error(health.error)} onRetry={health.refresh} />
      ) : (
        <div className="space-y-3 text-sm">
          <div className="flex items-center justify-between gap-2">
            <span className="text-muted">Service</span>
            <StatusChip status={data?.service_state ?? "UNKNOWN"} />
          </div>
          <div className="flex items-center justify-between gap-2">
            <span className="text-muted">Heartbeat freshness</span>
            {freshnessBadge(data?.freshness.label ?? "UNKNOWN")}
          </div>
          <div className="flex items-center justify-between gap-2">
            <span className="text-muted">Last heartbeat</span>
            <span>{data?.last_heartbeat ? relativeAge(data.last_heartbeat.timestamp_utc) : "—"}</span>
          </div>
          <div className="flex items-center justify-between gap-2">
            <span className="text-muted">Ingestion</span>
            <StatusChip status={data?.ingestion_health ?? "UNKNOWN"} />
          </div>
          <div className="flex items-center justify-between gap-2">
            <span className="text-muted">Ingestion lag</span>
            <span>
              {data?.ingestion_lag_seconds === null || data?.ingestion_lag_seconds === undefined
                ? "—"
                : `${data.ingestion_lag_seconds}s`}
            </span>
          </div>
          <div className="flex items-center justify-between gap-2">
            <span className="text-muted">Telemetry drops</span>
            <span className={dropped > 0 ? "font-medium text-warn" : ""}>{dropped}</span>
          </div>
          <div className="flex items-center justify-between gap-2">
            <span className="text-muted">Last successful API refresh</span>
            <span>{overview.lastUpdated ? relativeAge(overview.lastUpdated.toISOString()) : "—"}</span>
          </div>
          {(data?.ingestion ?? []).map((state) => (
            <div key={state.file_name} className="rounded-md border border-border p-2 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="truncate font-medium" title={state.file_name}>{state.file_name}</span>
                <StatusChip status={state.health} />
              </div>
              <div className="mt-1 text-muted">
                {state.events_processed} processed · {state.events_quarantined} quarantined ·{" "}
                {state.offset}/{state.file_size} bytes
              </div>
              {state.last_error ? <div className="mt-1 text-loss">{state.last_error}</div> : null}
            </div>
          ))}
          {(data?.freshness.label === "STALE" || data?.freshness.label === "UNKNOWN") && (
            <Banner tone="warn" title="Monitoring data is not fresh">
              Do not treat this screen as live trading state until a fresh heartbeat arrives.
            </Banner>
          )}
        </div>
      )}
    </Panel>
  );
}

function ActivityPanel({ events }: { events: Polled<{ results: StMonitorEvent[] }> }) {
  const rows = (events.data?.results ?? []).slice(0, 30);
  return (
    <Panel title="Activity timeline" subtitle="Strategy, broker and system events in chronological order.">
      {events.loading ? (
        <LoadingRows rows={4} />
      ) : events.error ? (
        <ErrorState error={new Error(events.error)} onRetry={events.refresh} />
      ) : rows.length === 0 ? (
        <div className="py-8 text-center text-sm text-muted">No events received.</div>
      ) : (
        <ol className="space-y-0">
          {rows.map((event) => {
            const category = activityCategory(event);
            const tone = eventTone(event);
            const dot =
              tone === "loss" ? "bg-loss" : tone === "profit" ? "bg-profit" : tone === "info" ? "bg-info" : tone === "warn" ? "bg-warn" : "bg-subtle";
            return (
              <li key={event.event_id} className="flex gap-3 border-b border-border py-2.5 last:border-0">
                <span aria-hidden className={`mt-1.5 h-2 w-2 shrink-0 rounded-full ${dot}`} />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-2xs font-semibold uppercase tracking-wide text-muted">{category}</span>
                    <span className="text-xs text-subtle">{formatDateTime(event.timestamp_utc)}</span>
                    <Badge tone={tone}>{eventLabel(event.event_type)}</Badge>
                  </div>
                  <div className="mt-0.5 text-sm text-text">
                    {event.symbol || "ST service"}
                    {event.side ? ` · ${event.side}` : ""}
                    {event.status ? ` · ${event.status}` : ""}
                  </div>
                  {event.payload.reason ? (
                    <div className="truncate text-xs text-muted" title={String(event.payload.reason)}>
                      {String(event.payload.reason)}
                    </div>
                  ) : null}
                </div>
              </li>
            );
          })}
        </ol>
      )}
    </Panel>
  );
}

function AnalyticsPanel({ analytics }: { analytics: Polled<StMonitorAnalytics> }) {
  const data = analytics.data;
  return (
    <Panel title="Analytics" subtitle="Verified realised P&L only; unmatched exits are excluded.">
      {analytics.loading ? (
        <LoadingRows rows={3} />
      ) : analytics.error ? (
        <ErrorState error={new Error(analytics.error)} onRetry={analytics.refresh} />
      ) : !data ? (
        <div className="py-8 text-center text-sm text-muted">No verified executions yet.</div>
      ) : (
        <div className="space-y-3 text-sm">
          <div className="flex items-center justify-between">
            <span className="text-muted">Verified realised P&amp;L</span>
            <span className="num font-semibold">{formatSigned(data.total_realized_pnl)}</span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-muted">Win rate</span>
            <span className="num">{data.win_rate === null ? "—" : `${data.win_rate}%`}</span>
          </div>
          <div className="flex items-center justify-between">
            <span className="text-muted">Winners / losers</span>
            <span className="num">{data.winners} / {data.losers}</span>
          </div>
          <div className="border-t border-border pt-2">
            <div className="mb-1 text-xs font-medium text-muted">By symbol</div>
            {data.by_symbol.length === 0 ? (
              <div className="text-xs text-subtle">No verified trades.</div>
            ) : (
              data.by_symbol.slice(0, 5).map((row) => (
                <div key={row.symbol} className="flex items-center justify-between py-0.5">
                  <span>{row.symbol}</span>
                  <span className="num">{formatSigned(row.realized_pnl)}</span>
                </div>
              ))
            )}
          </div>
          <div className="border-t border-border pt-2">
            <div className="mb-1 text-xs font-medium text-muted">Daily realised</div>
            {data.daily_series.length === 0 ? (
              <div className="text-xs text-subtle">No closed trades.</div>
            ) : (
              data.daily_series.slice(-5).map((row) => (
                <div key={row.date} className="flex items-center justify-between py-0.5">
                  <span>{row.date}</span>
                  <span className="num">{formatSigned(row.realized_pnl)}</span>
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </Panel>
  );
}

export function StMonitorPage() {
  const overview = usePolling(getStMonitorOverview, 5000);
  const events = usePolling(() => getStMonitorEvents(80), 3000);
  const orders = usePolling(() => getStMonitorOrders(40), 3000);
  const positions = usePolling(getStMonitorPositions, 3000);
  const trades = usePolling(getStMonitorTrades, 10000);
  const health = usePolling(getStMonitorHealth, 5000);
  const analytics = usePolling(getStMonitorAnalytics, 15000);

  const error = overview.error ?? events.error ?? orders.error ?? positions.error ?? health.error;
  const freshness = health.data?.freshness.label ?? overview.data?.freshness.label ?? "UNKNOWN";
  const realized = overview.data?.realized_pnl_today;

  return (
    <div className="space-y-5 overflow-x-hidden">
      <PageHeader
        title="ST Live Monitor"
        subtitle="Real-time read-only observation of the external ST Daily Touch engine. ShareMarket never submits, modifies or cancels an order."
        meta={
          <>
            <ModeBadge mode="LIVE" />
            <Badge tone="neutral">External execution engine</Badge>
            <Badge tone="neutral">Read-only telemetry</Badge>
            {freshnessBadge(freshness)}
          </>
        }
        actions={
          <Button
            variant="secondary"
            size="sm"
            onClick={() => {
              void overview.refresh();
              void events.refresh();
              void orders.refresh();
              void positions.refresh();
              void trades.refresh();
              void health.refresh();
              void analytics.refresh();
            }}
          >
            Refresh
          </Button>
        }
      />

      {error ? <Banner tone="warn" title="Some monitoring endpoints are unavailable">{error}</Banner> : null}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <MetricCard
          label="Service state"
          value={<StatusChip status={health.data?.service_state ?? overview.data?.service_state ?? "UNKNOWN"} />}
          hint={health.data?.last_heartbeat ? `Heartbeat ${relativeAge(health.data.last_heartbeat.timestamp_utc)}` : "No heartbeat received"}
        />
        <MetricCard
          label="Today's signals"
          value={overview.data?.today_signals ?? "—"}
          hint="Strategy-reported scanner signals"
          tone="info"
        />
        <MetricCard
          label="Broker-confirmed entries"
          value={overview.data?.today_entries ?? "—"}
          hint="Only confirmed fills count"
          tone="profit"
        />
        <MetricCard
          label="Open positions"
          value={overview.data?.open_positions ?? "—"}
          hint="Latest broker-confirmed snapshots"
        />
        <MetricCard
          label="Realised P&L today"
          value={realized === null || realized === undefined ? "UNVERIFIED" : formatSigned(realized)}
          hint="Broker-confirmed executions only"
          tone={realized === null || realized === undefined ? "warn" : undefined}
        />
        <MetricCard
          label="Unrealised P&L"
          value={
            overview.data?.unrealized_pnl === null || overview.data?.unrealized_pnl === undefined
              ? "UNVERIFIED"
              : formatSigned(overview.data.unrealized_pnl)
          }
          hint={overview.data?.unrealized_pnl_provenance === "strategy_reported" ? "Strategy-reported mark; not broker-verified" : "No verified marks available"}
          tone="warn"
        />
        <MetricCard
          label="Today's executions"
          value={overview.data?.executions_today ?? "—"}
          hint="Broker-confirmed fills"
        />
        <MetricCard
          label="Data freshness"
          value={freshnessBadge(freshness)}
          hint={overview.lastUpdated ? `Last refresh ${relativeAge(overview.lastUpdated.toISOString())}` : "Waiting for first refresh"}
          tone={freshness === "LIVE" ? "profit" : freshness === "STALE" ? "loss" : "warn"}
        />
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <ScannerPanel events={events} />
        <HealthPanel health={health} overview={overview} />
      </div>

      <OrdersPanel orders={orders} />
      <PositionsPanel positions={positions} />

      <div className="grid gap-4 xl:grid-cols-3">
        <div className="xl:col-span-2">
          <TradesPanel trades={trades} />
        </div>
        <AnalyticsPanel analytics={analytics} />
      </div>

      <ActivityPanel events={events} />
    </div>
  );
}
