import { Link } from "react-router-dom";
import {
  Panel,
  PageHeader,
  MetricTile,
  StatusChip,
  ModeBadge,
  RiskMeter,
  Table,
  Th,
  Td,
  PnlCell,
  Banner,
} from "../components/ui";
import { Sparkline } from "../components/charts";
import {
  metrics,
  equityCurve,
  strategies,
  trades,
  orders,
  notifications,
} from "../lib/mock";

export function Dashboard() {
  return (
    <div>
      <PageHeader
        title="Dashboard"
        subtitle="Platform status, strategy execution and risk at a glance."
        actions={<ModeBadge mode="PAPER" />}
      />

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6">
        {metrics.map((m) => (
          <MetricTile key={m.label} {...m} />
        ))}
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-3">
        <Panel title="Equity curve (paper)" className="lg:col-span-2">
          <div className="flex items-end justify-between gap-4">
            <div>
              <div className="text-xs text-muted">Equity</div>
              <div className="num text-2xl font-semibold">₹ 2,42,860</div>
              <div className="num text-xs text-profit">▲ 6.8% in 18 sessions</div>
            </div>
            <Sparkline data={equityCurve} width={360} height={72} />
          </div>
        </Panel>

        <Panel title="Risk utilisation">
          <div className="space-y-4">
            <RiskMeter pct={38} />
            <RiskMeter pct={12} />
            <Banner tone="warn">
              Daily loss cap 62% remaining · order-frequency within limits.
            </Banner>
          </div>
        </Panel>
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Panel title="Strategy health">
          <Table caption="Strategies">
            <thead>
              <tr>
                <Th>Strategy</Th>
                <Th>Mode</Th>
                <Th>Status</Th>
                <Th align="right">Instances</Th>
              </tr>
            </thead>
            <tbody>
              {strategies.map((s) => (
                <tr key={s.id}>
                  <Td>
                    <Link to={`/strategies/${s.id}`} className="text-text hover:text-accent">
                      {s.name}
                    </Link>
                    <div className="text-xs text-muted">v{s.version}</div>
                  </Td>
                  <Td>
                    <ModeBadge mode={s.mode} />
                  </Td>
                  <Td>
                    <StatusChip status={s.status} />
                  </Td>
                  <Td align="right" className="num">
                    {s.instances}
                  </Td>
                </tr>
              ))}
            </tbody>
          </Table>
        </Panel>

        <Panel title="Recent notifications">
          <ul className="space-y-2">
            {notifications.slice(0, 4).map((n) => (
              <li key={n.id} className="flex items-start gap-2">
                <StatusChip status={n.severity} label={n.severity} />
                <div className="min-w-0">
                  <div className="text-sm text-text">{n.title}</div>
                  <div className="truncate text-xs text-muted">{n.body}</div>
                </div>
              </li>
            ))}
          </ul>
        </Panel>
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Panel title="Active trades">
          <Table caption="Active trades">
            <thead>
              <tr>
                <Th>Instrument</Th>
                <Th align="right">P&amp;L</Th>
                <Th>Status</Th>
              </tr>
            </thead>
            <tbody>
              {trades.slice(0, 5).map((t) => (
                <tr key={t.id}>
                  <Td>
                    <div className="text-text">{t.instrument}</div>
                    <div className="text-xs text-muted">{t.strategy}</div>
                  </Td>
                  <Td align="right">
                    <PnlCell value={t.pnl} />
                  </Td>
                  <Td>
                    <StatusChip status={t.status} />
                  </Td>
                </tr>
              ))}
            </tbody>
          </Table>
        </Panel>

        <Panel title="Recent orders">
          <Table caption="Recent orders">
            <thead>
              <tr>
                <Th>Order</Th>
                <Th>Side</Th>
                <Th>Status</Th>
              </tr>
            </thead>
            <tbody>
              {orders.slice(0, 5).map((o) => (
                <tr key={o.id}>
                  <Td>
                    <div className="num text-xs text-muted">{o.id}</div>
                    <div className="text-text">{o.instrument}</div>
                  </Td>
                  <Td>
                    <span className={o.side === "BUY" ? "text-profit" : "text-loss"}>
                      {o.side}
                    </span>
                  </Td>
                  <Td>
                    <StatusChip status={o.status} />
                  </Td>
                </tr>
              ))}
            </tbody>
          </Table>
        </Panel>
      </div>
    </div>
  );
}
