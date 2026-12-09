import {
  PageHeader,
  Panel,
  Table,
  Th,
  Td,
  StatusChip,
  ModeBadge,
  PnlCell,
} from "../components/ui";
import { trades } from "../lib/mock";

export function Trades() {
  return (
    <div>
      <PageHeader
        title="Active Trades"
        subtitle="Open and partially-closed positions across strategies."
      />
      <Panel>
        <Table caption="Active trades">
          <thead>
            <tr>
              <Th>Instrument</Th>
              <Th>Strategy</Th>
              <Th align="right">Entry</Th>
              <Th align="right">Current</Th>
              <Th align="right">Qty</Th>
              <Th align="right">SL</Th>
              <Th align="right">Target</Th>
              <Th align="right">Trailing</Th>
              <Th align="right">P&amp;L</Th>
              <Th>Status</Th>
              <Th>Mode</Th>
            </tr>
          </thead>
          <tbody>
            {trades.map((t) => (
              <tr key={t.id}>
                <Td>{t.instrument}</Td>
                <Td className="text-muted">{t.strategy}</Td>
                <Td align="right" className="num">{t.entry.toFixed(1)}</Td>
                <Td align="right" className="num">{t.current.toFixed(1)}</Td>
                <Td align="right" className="num">{t.qty}</Td>
                <Td align="right" className="num text-muted">{t.sl.toFixed(1)}</Td>
                <Td align="right" className="num text-muted">{t.target.toFixed(1)}</Td>
                <Td align="right" className="num text-muted">
                  {t.trailing ? t.trailing.toFixed(1) : "—"}
                </Td>
                <Td align="right"><PnlCell value={t.pnl} /></Td>
                <Td><StatusChip status={t.status} /></Td>
                <Td><ModeBadge mode={t.mode} /></Td>
              </tr>
            ))}
          </tbody>
        </Table>
      </Panel>
    </div>
  );
}
