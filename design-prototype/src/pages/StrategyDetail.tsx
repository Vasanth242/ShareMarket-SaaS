import { Link, useParams } from "react-router-dom";
import {
  PageHeader,
  Panel,
  StatusChip,
  ModeBadge,
  StatusDot,
  RiskMeter,
  Table,
  Th,
  Td,
  PnlCell,
  Banner,
  Field,
  TextInput,
  Toggle,
  Button,
} from "../components/ui";
import { strategies, trades, orders } from "../lib/mock";

export function StrategyDetail() {
  const { id } = useParams();
  const strategy = strategies.find((s) => s.id === id) ?? strategies[0];
  const strategyTrades = trades.filter((t) => t.strategy === strategy.name);
  const strategyOrders = orders.filter((o) => o.strategy === strategy.name);

  return (
    <div>
      <div className="mb-2 text-xs text-muted">
        <Link to="/strategies" className="hover:text-accent">
          Strategies
        </Link>{" "}
        / {strategy.name}
      </div>
      <PageHeader
        title={strategy.name}
        subtitle={`v${strategy.version} · ${strategy.description}`}
        actions={
          <>
            <ModeBadge mode={strategy.mode} />
            <StatusChip status={strategy.status} />
          </>
        }
      />

      <div className="grid gap-4 lg:grid-cols-3">
        <Panel title="Execution status">
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between">
              <dt className="text-muted">Worker</dt>
              <dd>
                <StatusDot health={strategy.health} />
              </dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted">Broker</dt>
              <dd className="text-text">Zerodha · connected</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted">Market</dt>
              <dd className="text-text">Open</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted">Last heartbeat</dt>
              <dd className="num text-text">2s ago</dd>
            </div>
          </dl>
          <div className="mt-4">
            <RiskMeter pct={38} />
          </div>
          <div className="mt-4 flex gap-2">
            <Button variant="primary">Pause</Button>
            <Button variant="secondary">Stop</Button>
          </div>
        </Panel>

        <Panel title="Signals & positions" className="lg:col-span-2">
          <Table caption="Positions">
            <thead>
              <tr>
                <Th>Instrument</Th>
                <Th align="right">Entry</Th>
                <Th align="right">Current</Th>
                <Th align="right">SL</Th>
                <Th align="right">Target</Th>
                <Th align="right">Trailing</Th>
                <Th align="right">P&amp;L</Th>
              </tr>
            </thead>
            <tbody>
              {strategyTrades.map((t) => (
                <tr key={t.id}>
                  <Td>{t.instrument}</Td>
                  <Td align="right" className="num">{t.entry.toFixed(1)}</Td>
                  <Td align="right" className="num">{t.current.toFixed(1)}</Td>
                  <Td align="right" className="num text-muted">{t.sl.toFixed(1)}</Td>
                  <Td align="right" className="num text-muted">{t.target.toFixed(1)}</Td>
                  <Td align="right" className="num text-muted">
                    {t.trailing ? t.trailing.toFixed(1) : "—"}
                  </Td>
                  <Td align="right">
                    <PnlCell value={t.pnl} />
                  </Td>
                </tr>
              ))}
              {strategyTrades.length === 0 && (
                <tr>
                  <Td className="text-muted">No open positions</Td>
                  <Td>{""}</Td><Td>{""}</Td><Td>{""}</Td><Td>{""}</Td><Td>{""}</Td><Td>{""}</Td>
                </tr>
              )}
            </tbody>
          </Table>
          <div className="mt-4">
            <Banner tone="info">
              Signals and orders are simulated in this prototype.
            </Banner>
          </div>
        </Panel>
      </div>

      <div className="mt-6 grid gap-4 lg:grid-cols-2">
        <Panel title="Configuration">
          <div className="space-y-4">
            <Field label="Max positions" hint="Integer, 1–20">
              <TextInput type="number" defaultValue={5} min={1} max={20} className="num" />
            </Field>
            <Field label="Risk per trade (%)" hint="0.1–5.0">
              <TextInput type="number" defaultValue={1.5} step={0.1} className="num" />
            </Field>
            <Field label="Instrument universe" hint="Comma-separated symbols">
              <TextInput defaultValue="NIFTY50, RELIANCE, TCS, INFY" />
            </Field>
            <div className="flex items-center justify-between rounded border border-border px-3 py-2">
              <div>
                <div className="text-sm text-text">Live trading</div>
                <div className="text-xs text-muted">Disabled · requires authorization</div>
              </div>
              <Toggle checked={false} label="Live trading (disabled)" />
            </div>
            <div className="flex gap-2">
              <Button variant="primary">Save configuration</Button>
              <Button variant="ghost">Reset to defaults</Button>
            </div>
          </div>
        </Panel>

        <Panel title="Recent orders">
          <Table caption="Strategy orders">
            <thead>
              <tr>
                <Th>Order</Th>
                <Th>Side</Th>
                <Th>Status</Th>
                <Th align="right">Qty</Th>
              </tr>
            </thead>
            <tbody>
              {strategyOrders.map((o) => (
                <tr key={o.id}>
                  <Td className="num text-xs">{o.id}</Td>
                  <Td className={o.side === "BUY" ? "text-profit" : "text-loss"}>{o.side}</Td>
                  <Td><StatusChip status={o.status} /></Td>
                  <Td align="right" className="num">{o.qty}</Td>
                </tr>
              ))}
            </tbody>
          </Table>
        </Panel>
      </div>
    </div>
  );
}
