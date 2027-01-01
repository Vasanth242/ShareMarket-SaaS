import { useCallback, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import {
  ActivityHeatmap,
  Badge,
  Banner,
  BarSeries,
  Button,
  ChartCard,
  ChartEmpty,
  ColumnChart,
  DonutChart,
  EmptyState,
  ErrorState,
  LineAreaChart,
  LoadingRows,
  ModeBadge,
  Panel,
  PageHeader,
  ProgressMeter,
  StatusChip,
  Table,
  Td,
  Th,
  cn,
  useToast,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { getLiveness, getReadiness } from "../../services/health";
import { listInstances } from "../../services/instances";
import { getPaperPortfolio, getReconciliation } from "../../services/portfolio";
import { getDailyLossStatus, getRiskConfiguration, listRiskDecisions } from "../../services/risk";
import { listPaperOrders } from "../../services/execution";
import { listNotifications } from "../../services/notifications";
import { listMySubscriptions } from "../../services/subscriptions";
import {
  formatDateTime,
  formatMoney,
  formatQuantity,
  formatSigned,
  pnlTone,
  relativeAge,
} from "../../lib/format";

const IST = "Asia/Kolkata";
const RANGES = [
  { key: "1M", days: 30, label: "1M" },
  { key: "3M", days: 90, label: "3M" },
  { key: "1Y", days: 365, label: "1Y" },
  { key: "ALL", days: 0, label: "All" },
] as const;

type RangeKey = (typeof RANGES)[number]["key"];

const TONES = ["accent", "info", "profit", "warn", "loss"] as const;

function istDayKey(iso: string): string {
  return new Intl.DateTimeFormat("en-CA", {
    timeZone: IST,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).format(new Date(iso));
}

function shortDay(iso: string): string {
  return new Intl.DateTimeFormat("en-IN", {
    timeZone: IST,
    day: "2-digit",
    month: "short",
  }).format(new Date(iso));
}

function istWeekday(iso: string): string {
  return new Intl.DateTimeFormat("en-US", { timeZone: IST, weekday: "short" }).format(
    new Date(iso)
  );
}

function istHour(iso: string): number {
  const parts = new Intl.DateTimeFormat("en-GB", {
    timeZone: IST,
    hour: "2-digit",
    hour12: false,
  }).formatToParts(new Date(iso));
  const value = Number(parts.find((part) => part.type === "hour")?.value ?? "0");
  return value % 24;
}

function toneClass(value: string | number | null | undefined): string {
  const tone = pnlTone(value);
  return tone === "profit" ? "text-profit" : tone === "loss" ? "text-loss" : "text-muted";
}

function Avatar({ label, tone }: { label: string; tone: "buy" | "sell" }) {
  return (
    <span
      className={cn(
        "grid h-9 w-9 shrink-0 place-items-center rounded-full text-[11px] font-bold",
        tone === "buy" ? "bg-profitsoft text-profit" : "bg-losssoft text-loss"
      )}
      aria-hidden
    >
      {label}
    </span>
  );
}

export function DashboardPage() {
  const portfolio = useAsync(useCallback(() => getPaperPortfolio(), []));
  const instances = useAsync(useCallback(() => listInstances(), []));
  const orders = useAsync(useCallback(() => listPaperOrders(), []));
  const decisions = useAsync(useCallback(() => listRiskDecisions(), []));
  const daily = useAsync(useCallback(() => getDailyLossStatus(), []));
  const recon = useAsync(useCallback(() => getReconciliation(), []));
  const readiness = useAsync(useCallback(() => getReadiness(), []));
  const liveness = useAsync(useCallback(() => getLiveness(), []));
  const notifications = useAsync(useCallback(() => listNotifications(), []));
  const subscriptions = useAsync(useCallback(() => listMySubscriptions(), []));
  const riskConfig = useAsync(useCallback(() => getRiskConfiguration(), []));
  const toast = useToast();

  const [range, setRange] = useState<RangeKey>("3M");
  const [syncedAt, setSyncedAt] = useState(() => new Date());

  const positions = portfolio.data?.positions ?? [];
  const closed = portfolio.data?.closed_trades ?? [];
  const allOrders = orders.data ?? [];
  const summary = portfolio.data?.summary;

  /* ---------------------------------------------------------- derived data */

  const cumulative = useMemo(() => {
    const sorted = [...closed].sort(
      (a, b) => new Date(a.closed_at).getTime() - new Date(b.closed_at).getTime()
    );
    let running = 0;
    return sorted.map((trade) => {
      running += Number(trade.realized_pnl);
      return {
        label: shortDay(trade.closed_at),
        value: running,
        ts: new Date(trade.closed_at).getTime(),
      };
    });
  }, [closed]);

  const rangedCumulative = useMemo(() => {
    const days = RANGES.find((item) => item.key === range)?.days ?? 0;
    if (!days) return cumulative;
    const cutoff = Date.now() - days * 24 * 60 * 60 * 1000;
    return cumulative.filter((point) => point.ts >= cutoff);
  }, [cumulative, range]);

  const dailySeries = useMemo(() => {
    const buckets = new Map<string, number>();
    const today = Date.now();
    for (let index = 13; index >= 0; index -= 1) {
      const key = istDayKey(new Date(today - index * 24 * 60 * 60 * 1000).toISOString());
      buckets.set(key, 0);
    }
    for (const trade of closed) {
      const key = istDayKey(trade.closed_at);
      if (buckets.has(key)) {
        buckets.set(key, (buckets.get(key) ?? 0) + Number(trade.realized_pnl));
      }
    }
    return Array.from(buckets.entries()).map(([key, value]) => ({
      label: shortDay(`${key}T12:00:00+05:30`),
      value: Number(value.toFixed(2)),
    }));
  }, [closed]);

  const strategyPerformance = useMemo(() => {
    const totals = new Map<string, number>();
    for (const trade of closed) {
      totals.set(
        trade.strategy_slug,
        (totals.get(trade.strategy_slug) ?? 0) + Number(trade.realized_pnl)
      );
    }
    return Array.from(totals.entries())
      .map(([label, value]) => ({
        label,
        value: Number(value.toFixed(2)),
        tone: value >= 0 ? ("profit" as const) : ("loss" as const),
      }))
      .sort((a, b) => Math.abs(b.value) - Math.abs(a.value))
      .slice(0, 5);
  }, [closed]);

  const allocation = useMemo(() => {
    const totals = new Map<string, number>();
    for (const position of positions) {
      totals.set(
        position.strategy_slug,
        (totals.get(position.strategy_slug) ?? 0) + Number(position.cost_basis)
      );
    }
    const ordered = Array.from(totals.entries()).sort((a, b) => b[1] - a[1]);
    return ordered.map(([label, value], index) => ({
      label,
      value: Number(value.toFixed(2)),
      tone: TONES[index % TONES.length],
    }));
  }, [positions]);

  const allocationTotal = allocation.reduce((total, item) => total + item.value, 0);

  const heatmap = useMemo(() => {
    const rowLabels = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
    const colLabels = [
      "00", "02", "04", "06", "08", "10",
      "12", "14", "16", "18", "20", "22",
    ];
    const matrix = rowLabels.map(() => colLabels.map(() => 0));
    for (const order of allOrders) {
      const row = rowLabels.indexOf(istWeekday(order.created_at));
      const col = Math.min(11, Math.floor(istHour(order.created_at) / 2));
      if (row >= 0) matrix[row][col] += 1;
    }
    return { matrix, rowLabels, colLabels };
  }, [allOrders]);

  const stInstances = (instances.data ?? []).filter((item) => item.plugin_id === "st-daily-touch");
  const indexInstances = (instances.data ?? []).filter((item) => item.plugin_id === "index-st-paper");
  const runningCount = (instances.data ?? []).filter((item) => item.status === "RUNNING").length;

  const indexPositions = positions.filter((position) => position.strategy_slug === "index-st-paper");
  const indexRealized = closed
    .filter((trade) => trade.strategy_slug === "index-st-paper")
    .reduce((total, trade) => total + Number(trade.realized_pnl), 0);

  const activeSubscription = (subscriptions.data ?? []).find(
    (item) => item.status === "ACTIVE"
  );

  const recentOrders = [...allOrders]
    .sort((a, b) => new Date(b.created_at).getTime() - new Date(a.created_at).getTime())
    .slice(0, 5);

  const recentTrades = [...closed]
    .sort((a, b) => new Date(b.closed_at).getTime() - new Date(a.closed_at).getTime())
    .slice(0, 5);

  const unread = (notifications.data ?? []).filter((item) => !item.is_read);
  const rejected = (decisions.data ?? []).filter((decision) => !decision.approved).length;

  const exposure = summary ? Number(summary.gross_exposure) : null;
  const exposureLimit = riskConfig.data ? Number(riskConfig.data.max_gross_exposure) : null;
  const dailyLimit = Number(daily.data?.limit ?? 0);
  const dailyLoss = Math.abs(Math.min(0, Number(daily.data?.daily_pnl ?? 0)));

  const loading = portfolio.loading || instances.loading;
  const lastPoint = rangedCumulative[rangedCumulative.length - 1];

  function refresh() {
    portfolio.reload();
    instances.reload();
    orders.reload();
    decisions.reload();
    daily.reload();
    recon.reload();
    readiness.reload();
    liveness.reload();
    notifications.reload();
    subscriptions.reload();
    riskConfig.reload();
    setSyncedAt(new Date());
    toast.success("Dashboard refreshed.");
  }

  return (
    <div>
      <PageHeader
        title="Dashboard"
        subtitle="Portfolio, strategies and execution health in one workspace."
        meta={
          <>
            <ModeBadge mode="PAPER" />
            <span className="text-xs text-subtle">
              ST Daily Touch executes externally · observed read-only
            </span>
          </>
        }
        actions={
          <div className="flex items-center gap-2">
            <span className="hidden text-xs text-subtle sm:inline">
              Last refresh {syncedAt.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit" })}
            </span>
            <Button variant="secondary" size="sm" onClick={refresh}>
              Refresh
            </Button>
          </div>
        }
      />

      {loading ? (
        <LoadingRows rows={5} />
      ) : (
        <>
          {/* Main three-column workspace */}
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-[1.3fr_1fr_0.9fr]">
            {/* ---------------- left column ---------------- */}
            <div className="space-y-4">
              <ChartCard
                title="Portfolio activity"
                subtitle="Cumulative realized P&L · paper"
                actions={
                  <div className="flex items-center gap-0.5 rounded-full border border-border bg-surface2 p-0.5">
                    {RANGES.map((item) => (
                      <button
                        key={item.key}
                        type="button"
                        onClick={() => setRange(item.key)}
                        aria-pressed={range === item.key}
                        className={cn(
                          "rounded-full px-2.5 py-1 text-[11px] font-medium transition-colors",
                          range === item.key
                            ? "bg-surface text-text shadow-xs"
                            : "text-muted hover:text-text"
                        )}
                      >
                        {item.label}
                      </button>
                    ))}
                  </div>
                }
              >
                <div className="mb-1 flex items-end justify-between gap-3">
                  <div>
                    <div className="text-[11px] uppercase tracking-wide text-subtle">
                      Realized total
                    </div>
                    <div className="num text-2xl font-semibold tracking-tight text-text">
                      {summary ? formatMoney(summary.realized_total) : "—"}
                    </div>
                  </div>
                  {lastPoint && (
                    <Badge tone={lastPoint.value >= 0 ? "profit" : "loss"} dot={false}>
                      {formatSigned(lastPoint.value)}
                    </Badge>
                  )}
                </div>
                {portfolio.error ? (
                  <ErrorState error={portfolio.error} onRetry={portfolio.reload} />
                ) : (
                  <LineAreaChart
                    points={rangedCumulative.map((point) => ({
                      label: point.label,
                      value: point.value,
                    }))}
                    tone={lastPoint && lastPoint.value < 0 ? "loss" : "profit"}
                    height={190}
                    emptyHint="Cumulative realized P&L is plotted once paper trades have closed. No performance history is fabricated."
                    valueFormat={(value) => formatSigned(value)}
                  />
                )}
                <p className="mt-2 text-[11px] text-subtle">
                  Derived from closed paper trades only. Unrealized P&amp;L is excluded from this line.
                </p>
              </ChartCard>

              <Panel
                title="Trading activity"
                subtitle="Paper orders by weekday and two-hour block (IST)"
                flush
              >
                <div className="px-5 pb-5 pt-4">
                  <div className="mb-4 flex items-end gap-3">
                    <span className="num text-3xl font-semibold tracking-tight text-text">
                      {allOrders.length}
                    </span>
                    <span className="pb-1 text-xs text-muted">paper orders recorded</span>
                  </div>
                  <ActivityHeatmap
                    matrix={heatmap.matrix}
                    rowLabels={heatmap.rowLabels}
                    colLabels={heatmap.colLabels}
                  />
                </div>
              </Panel>

              <Panel title="Top strategies" subtitle="By absolute realized P&L" flush>
                <div className="grid gap-3 p-5 sm:grid-cols-2">
                  {strategyPerformance.length === 0 ? (
                    <div className="sm:col-span-2">
                      <EmptyState
                        title="No strategy results yet"
                        hint="Realized results appear after paper trades close."
                      />
                    </div>
                  ) : (
                    strategyPerformance.slice(0, 2).map((item, index) => (
                      <div
                        key={item.label}
                        className="rounded-xl border border-border bg-surface2 p-3.5"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="grid h-8 w-8 place-items-center rounded-full bg-surface text-[11px] font-bold text-muted">
                            {String(index + 1).padStart(2, "0")}
                          </span>
                          <Badge tone={item.value >= 0 ? "profit" : "loss"} dot={false}>
                            {item.value >= 0 ? "Gain" : "Loss"}
                          </Badge>
                        </div>
                        <div className="mt-2 truncate text-sm font-medium text-text">
                          {item.label}
                        </div>
                        <div className={cn("num mt-0.5 text-sm font-semibold", toneClass(item.value))}>
                          {formatSigned(item.value)}
                        </div>
                      </div>
                    ))
                  )}
                </div>
                <div className="px-5 pb-5">
                  <BarSeries
                    items={strategyPerformance}
                    valueFormat={(value) => formatSigned(value)}
                  />
                </div>
              </Panel>
            </div>

            {/* ---------------- centre column ---------------- */}
            <div className="space-y-4">
              <Panel
                title="ShareMarket account"
                actions={<Badge tone="neutral" dot={false}>Paper</Badge>}
                flush
              >
                <div className="px-5 pb-5 pt-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs text-muted">Total portfolio value</span>
                    <span className="text-[10px] text-subtle">broker API not connected</span>
                  </div>
                  <div className="mt-1 flex items-baseline gap-2">
                    <span className="num text-3xl font-semibold tracking-tight text-text">—</span>
                    <span className="text-[11px] text-subtle">not available</span>
                  </div>

                  <div className="mt-3 flex flex-wrap items-center gap-2">
                    <Badge tone={activeSubscription ? "accent" : "neutral"} dot={false}>
                      {activeSubscription ? activeSubscription.plan.name : "No active plan"}
                    </Badge>
                    <Badge tone="neutral" dot={false}>
                      {runningCount} running instance{runningCount === 1 ? "" : "s"}
                    </Badge>
                  </div>

                  <dl className="mt-4 grid grid-cols-2 gap-3">
                    <div className="rounded-xl bg-surface2 p-3">
                      <dt className="text-[11px] text-muted">Realized (total)</dt>
                      <dd className={cn("num mt-0.5 text-sm font-semibold", toneClass(summary?.realized_total))}>
                        {summary ? formatMoney(summary.realized_total) : "—"}
                      </dd>
                    </div>
                    <div className="rounded-xl bg-surface2 p-3">
                      <dt className="text-[11px] text-muted">Realized (today)</dt>
                      <dd className={cn("num mt-0.5 text-sm font-semibold", toneClass(summary?.realized_today))}>
                        {summary ? formatMoney(summary.realized_today) : "—"}
                      </dd>
                    </div>
                    <div className="rounded-xl bg-surface2 p-3">
                      <dt className="text-[11px] text-muted">Unrealized</dt>
                      <dd
                        className={cn(
                          "num mt-0.5 text-sm font-semibold",
                          summary?.priced ? toneClass(summary?.unrealized_pnl) : "text-subtle"
                        )}
                      >
                        {summary?.priced ? formatSigned(summary.unrealized_pnl) : "—"}
                      </dd>
                    </div>
                    <div className="rounded-xl bg-surface2 p-3">
                      <dt className="text-[11px] text-muted">Open positions</dt>
                      <dd className="num mt-0.5 text-sm font-semibold text-text">
                        {summary ? summary.open_positions : "—"}
                      </dd>
                    </div>
                  </dl>

                  <div className="mt-4">
                    <div className="mb-1.5 flex items-center justify-between text-[11px]">
                      <span className="text-muted">Exposure by strategy</span>
                      <span className="num text-subtle">{formatMoney(allocationTotal)}</span>
                    </div>
                    {allocation.length === 0 ? (
                      <div className="rounded-lg border border-dashed border-border px-3 py-4 text-center text-[11px] text-subtle">
                        No open exposure
                      </div>
                    ) : (
                      <>
                        <div className="flex h-2.5 overflow-hidden rounded-full bg-surface2">
                          {allocation.map((segment) => (
                            <span
                              key={segment.label}
                              title={`${segment.label}: ${formatMoney(segment.value)}`}
                              style={{ width: `${(segment.value / allocationTotal) * 100}%` }}
                              className={cn(
                                segment.tone === "accent" && "bg-accent",
                                segment.tone === "info" && "bg-info",
                                segment.tone === "profit" && "bg-profit",
                                segment.tone === "warn" && "bg-warn",
                                segment.tone === "loss" && "bg-loss"
                              )}
                            />
                          ))}
                        </div>
                        <ul className="mt-2 space-y-1">
                          {allocation.map((segment) => (
                            <li key={segment.label} className="flex items-center justify-between text-[11px]">
                              <span className="truncate text-muted">{segment.label}</span>
                              <span className="num text-text">
                                {Math.round((segment.value / allocationTotal) * 100)}%
                              </span>
                            </li>
                          ))}
                        </ul>
                      </>
                    )}
                  </div>
                </div>
              </Panel>

              <Panel
                title="ST Daily Touch"
                actions={<ModeBadge mode="LIVE" />}
                flush
              >
                <div className="px-5 pb-5 pt-3">
                  <div className="grid grid-cols-2 gap-3">
                    <div className="rounded-xl bg-surface2 p-3">
                      <div className="text-[11px] text-muted">Instances</div>
                      <div className="num mt-0.5 text-sm font-semibold text-text">
                        {stInstances.length}
                      </div>
                    </div>
                    <div className="rounded-xl bg-surface2 p-3">
                      <div className="text-[11px] text-muted">Live positions</div>
                      <div className="mt-0.5 text-sm font-semibold text-subtle">—</div>
                    </div>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {stInstances.length === 0 ? (
                      <StatusChip status="UNKNOWN" label="No ST instance" />
                    ) : (
                      stInstances.map((instance) => (
                        <StatusChip
                          key={instance.id}
                          status={instance.health === "OK" ? "OK" : instance.health}
                          label={`${instance.name}: ${instance.status}`}
                        />
                      ))
                    )}
                  </div>
                  <p className="mt-3 text-[11px] leading-relaxed text-subtle">
                    ShareMarket never submits or modifies ST orders. Position and order visibility
                    needs the read-only integration API, which is not exposed yet — nothing is
                    invented here.
                  </p>
                  <Link to="/live/st" className="mt-2 inline-block text-xs font-medium text-accent hover:underline">
                    Open LIVE view →
                  </Link>
                </div>
              </Panel>

              <Panel title="Index Average" actions={<ModeBadge mode="PAPER" />} flush>
                <div className="px-5 pb-5 pt-3">
                  <div className="grid grid-cols-2 gap-3">
                    <div className="rounded-xl bg-surface2 p-3">
                      <div className="text-[11px] text-muted">Paper positions</div>
                      <div className="num mt-0.5 text-sm font-semibold text-text">
                        {indexPositions.length}
                      </div>
                    </div>
                    <div className="rounded-xl bg-surface2 p-3">
                      <div className="text-[11px] text-muted">Realized</div>
                      <div className={cn("num mt-0.5 text-sm font-semibold", toneClass(indexRealized))}>
                        {formatSigned(indexRealized)}
                      </div>
                    </div>
                  </div>
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {indexInstances.length === 0 ? (
                      <StatusChip status="UNKNOWN" label="Index-ST runs in its own service" />
                    ) : (
                      indexInstances.map((instance) => (
                        <StatusChip
                          key={instance.id}
                          status={instance.status}
                          label={`${instance.name}: ${instance.health}`}
                        />
                      ))
                    )}
                  </div>
                  <p className="mt-3 text-[11px] leading-relaxed text-subtle">
                    Index-ST PAPER runs in a separate service. Fills are simulated and never
                    represent a broker order.
                  </p>
                  <Link to="/live/index-st" className="mt-2 inline-block text-xs font-medium text-accent hover:underline">
                    Open Index-ST monitor →
                  </Link>
                </div>
              </Panel>
            </div>

            {/* ---------------- right column ---------------- */}
            <div className="space-y-4">
              <Panel
                title="Transactions"
                subtitle="Most recent paper orders"
                actions={
                  <Link to="/paper-orders" className="text-[11px] text-accent hover:underline">
                    View all
                  </Link>
                }
                flush
              >
                <div className="px-3 pb-3">
                  {orders.loading ? (
                    <div className="p-2"><LoadingRows rows={3} /></div>
                  ) : recentOrders.length === 0 ? (
                    <div className="p-2">
                      <EmptyState title="No paper orders yet" hint="Orders appear after an approved intent executes." />
                    </div>
                  ) : (
                    <ul className="divide-y divide-border">
                      {recentOrders.map((order) => (
                        <li key={order.id} className="flex items-center gap-3 px-2 py-2.5">
                          <Avatar
                            label={order.side === "BUY" ? "B" : "S"}
                            tone={order.side === "BUY" ? "buy" : "sell"}
                          />
                          <div className="min-w-0 flex-1">
                            <div className="truncate text-xs font-medium text-text">
                              {order.instrument_id}
                            </div>
                            <div className="truncate text-[11px] text-subtle">
                              {order.strategy_slug} · {formatQuantity(order.filled_quantity)}/
                              {formatQuantity(order.quantity)} filled
                            </div>
                          </div>
                          <div className="text-right">
                            <div className="num text-xs font-medium text-text">
                              {order.price
                                ? formatMoney(Number(order.price) * Number(order.filled_quantity))
                                : "—"}
                            </div>
                            <div className="text-[10px] text-subtle">
                              {relativeAge(order.created_at)}
                            </div>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </Panel>

              <Panel
                title="Notifications"
                actions={
                  <Link to="/notifications" className="text-[11px] text-accent hover:underline">
                    All
                  </Link>
                }
                flush
              >
                <div className="px-3 pb-3">
                  {notifications.loading ? (
                    <div className="p-2"><LoadingRows rows={2} /></div>
                  ) : unread.length === 0 ? (
                    <div className="p-2">
                      <EmptyState compact title="Nothing unread" hint="You are up to date." />
                    </div>
                  ) : (
                    <ul className="divide-y divide-border">
                      {unread.slice(0, 4).map((item) => (
                        <li key={item.id} className="flex items-start gap-2 px-2 py-2.5">
                          <span
                            aria-hidden
                            className={cn(
                              "mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full",
                              item.severity === "ERROR" ? "bg-loss" : item.severity === "WARN" ? "bg-warn" : "bg-accent"
                            )}
                          />
                          <div className="min-w-0">
                            <div className="truncate text-xs font-medium text-text">{item.title}</div>
                            <div className="text-[10px] text-subtle">{relativeAge(item.created_at)}</div>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </Panel>

              <Panel title="Execution health" flush>
                <div className="space-y-2 px-5 pb-5 pt-3">
                  {[
                    { label: "API liveness", status: liveness.error ? "FAILED" : liveness.data?.status ?? "UNKNOWN" },
                    { label: "Database", status: readiness.data?.checks?.database?.status ?? "UNKNOWN" },
                    {
                      label: "Reconciliation",
                      status: !recon.data
                        ? "UNKNOWN"
                        : recon.data.ok || (recon.data.discrepancies ?? []).length === 0
                        ? "OK"
                        : "WARN",
                    },
                    {
                      label: "Daily guardrail",
                      status: daily.data?.status ?? "UNKNOWN",
                    },
                  ].map((row) => (
                    <div key={row.label} className="flex items-center justify-between gap-2">
                      <span className="text-xs text-muted">{row.label}</span>
                      <StatusChip status={row.status} />
                    </div>
                  ))}
                  <div className="pt-2">
                    <ProgressMeter
                      label="Exposure vs limit"
                      value={exposure}
                      max={exposureLimit}
                      tone={exposure !== null && exposureLimit ? "accent" : "warn"}
                      caption={
                        exposure !== null && exposureLimit
                          ? `${formatMoney(exposure)} of ${formatMoney(exposureLimit)}`
                          : "Exposure limit unavailable"
                      }
                    />
                  </div>
                  {rejected > 0 && (
                    <p className="pt-1 text-[11px] text-warn">
                      {rejected} risk rejection{rejected === 1 ? "" : "s"} recorded.
                    </p>
                  )}
                </div>
              </Panel>

              <Panel title="Risk state" flush>
                <div className="px-5 pb-5 pt-3">
                  <div className="flex items-center justify-between">
                    <span className="text-xs text-muted">Daily loss</span>
                    <StatusChip status={daily.data?.status ?? "UNKNOWN"} />
                  </div>
                  <div className="mt-3">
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
                  </div>
                  <p className="mt-2 text-[11px] text-subtle">
                    Entry-only guardrail. It never creates exits or liquidates positions.
                  </p>
                </div>
              </Panel>
            </div>
          </div>

          {/* Lower workspace */}
          <div className="mt-4 grid gap-4 lg:grid-cols-12">
            <Panel
              title="Open positions"
              subtitle="Paper positions from the portfolio ledger"
              className="lg:col-span-7"
              flush
              actions={
                <Link to="/trades" className="text-[11px] text-accent hover:underline">
                  View all
                </Link>
              }
            >
              {positions.length === 0 ? (
                <div className="p-5">
                  <EmptyState
                    title="No open paper positions"
                    hint="Positions appear after a strategy entry is filled."
                  />
                </div>
              ) : (
                <Table caption="Open paper positions">
                  <thead>
                    <tr>
                      <Th>Instrument</Th>
                      <Th>Strategy</Th>
                      <Th align="right">Qty</Th>
                      <Th align="right">Avg cost</Th>
                      <Th align="right">Open P&amp;L</Th>
                    </tr>
                  </thead>
                  <tbody>
                    {positions.slice(0, 6).map((position) => (
                      <tr key={`${position.instance_id}-${position.instrument_id}`}>
                        <Td className="num text-xs">{position.instrument_id}</Td>
                        <Td className="text-muted">{position.strategy_slug}</Td>
                        <Td align="right" className="num">{formatQuantity(position.quantity)}</Td>
                        <Td align="right" className="num">{formatQuantity(position.average_cost)}</Td>
                        <Td align="right" className={cn("num", toneClass(position.unrealized_pnl))}>
                          {position.priced ? formatSigned(position.unrealized_pnl) : "—"}
                        </Td>
                      </tr>
                    ))}
                  </tbody>
                </Table>
              )}
            </Panel>

            <Panel
              title="Recent trades"
              subtitle="Closed paper cycles"
              className="lg:col-span-5"
              flush
              actions={
                <Link to="/history" className="text-[11px] text-accent hover:underline">
                  History
                </Link>
              }
            >
              {recentTrades.length === 0 ? (
                <div className="p-5">
                  <EmptyState title="No closed trades yet" hint="Completed paper cycles will appear here." />
                </div>
              ) : (
                <ul className="divide-y divide-border">
                  {recentTrades.map((trade) => (
                    <li
                      key={`${trade.instance_id}-${trade.instrument_id}-${trade.closed_at}`}
                      className="flex items-center gap-3 px-5 py-3"
                    >
                      <Avatar label="T" tone={Number(trade.realized_pnl) >= 0 ? "buy" : "sell"} />
                      <div className="min-w-0 flex-1">
                        <div className="truncate text-xs font-medium text-text">{trade.instrument_id}</div>
                        <div className="text-[11px] text-subtle">
                          {trade.strategy_slug} · {formatDateTime(trade.closed_at)}
                        </div>
                      </div>
                      <span className={cn("num text-xs font-medium", toneClass(trade.realized_pnl))}>
                        {formatSigned(trade.realized_pnl)}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>

          <div className="mt-4 grid gap-4 lg:grid-cols-12">
            <ChartCard
              title="Daily realized P&L"
              subtitle="Last 14 days · paper"
              className="lg:col-span-5"
            >
              <ColumnChart points={dailySeries} height={140} valueFormat={(value) => formatSigned(value)} />
            </ChartCard>

            <ChartCard
              title="Exposure allocation"
              subtitle="Cost basis by strategy"
              className="lg:col-span-4"
            >
              <DonutChart
                segments={allocation.map((segment) => ({
                  label: segment.label,
                  value: segment.value,
                  tone: segment.tone,
                }))}
                total={allocationTotal}
                centerLabel="Exposure"
                size={148}
                valueFormat={(value) => formatMoney(value)}
              />
            </ChartCard>

            <Panel title="Recent risk decisions" className="lg:col-span-3" flush>
              {(decisions.data ?? []).length === 0 ? (
                <div className="p-5">
                  <EmptyState
                    compact
                    title="No risk decisions yet"
                    hint="Decisions are recorded when an order intent is evaluated."
                  />
                </div>
              ) : (
                <ul className="divide-y divide-border">
                  {(decisions.data ?? []).slice(0, 5).map((decision) => (
                    <li key={decision.id} className="px-5 py-2.5">
                      <div className="flex items-center justify-between gap-2">
                        <span className="num truncate text-[11px] text-text">{decision.code}</span>
                        <StatusChip
                          status={decision.approved ? "OK" : "FAILED"}
                          label={decision.approved ? "Pass" : "Reject"}
                        />
                      </div>
                      <div className="mt-0.5 truncate text-[10px] text-subtle">
                        {decision.strategy_slug ?? "—"} · {relativeAge(decision.created_at)}
                      </div>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>

          {indexPositions.length === 0 && closed.length === 0 && allOrders.length === 0 ? (
            <div className="mt-4">
              <Banner tone="neutral">
                Your workspace is connected but has no paper activity yet. Create an instance and run
                a paper step or tick replay to populate these widgets with real data.
              </Banner>
            </div>
          ) : null}
        </>
      )}
    </div>
  );
}
