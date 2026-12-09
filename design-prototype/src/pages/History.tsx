import {
  PageHeader,
  Panel,
  Table,
  Th,
  Td,
  ModeBadge,
  PnlCell,
} from "../components/ui";
import { history } from "../lib/mock";

export function History() {
  return (
    <div>
      <PageHeader
        title="Trade History"
        subtitle="Completed trades with exit reason and duration."
      />
      <Panel>
        <Table caption="Trade history">
          <thead>
            <tr>
              <Th>Trade</Th>
              <Th>Instrument</Th>
              <Th>Strategy</Th>
              <Th align="right">Entry</Th>
              <Th align="right">Exit</Th>
              <Th align="right">Qty</Th>
              <Th align="right">P&amp;L</Th>
              <Th>Duration</Th>
              <Th>Reason</Th>
              <Th>Mode</Th>
            </tr>
          </thead>
          <tbody>
            {history.map((h) => (
              <tr key={h.id}>
                <Td className="num text-xs text-muted">{h.id}</Td>
                <Td>{h.instrument}</Td>
                <Td className="text-muted">{h.strategy}</Td>
                <Td align="right" className="num">{h.entry.toFixed(1)}</Td>
                <Td align="right" className="num">{h.exit.toFixed(1)}</Td>
                <Td align="right" className="num">{h.qty}</Td>
                <Td align="right"><PnlCell value={h.pnl} /></Td>
                <Td className="num text-muted">{h.duration}</Td>
                <Td className="text-muted">{h.reason}</Td>
                <Td><ModeBadge mode={h.mode} /></Td>
              </tr>
            ))}
          </tbody>
        </Table>
      </Panel>
    </div>
  );
}
