import {
  PageHeader,
  Panel,
  Table,
  Th,
  Td,
  StatusChip,
  ModeBadge,
} from "../components/ui";
import { orders } from "../lib/mock";

export function Orders() {
  return (
    <div>
      <PageHeader
        title="Orders"
        subtitle="Order activity with broker, status and execution mode."
      />
      <Panel>
        <Table caption="Orders">
          <thead>
            <tr>
              <Th>Order ID</Th>
              <Th>Strategy</Th>
              <Th>Instrument</Th>
              <Th>Side</Th>
              <Th align="right">Qty</Th>
              <Th align="right">Price</Th>
              <Th>Type</Th>
              <Th>Status</Th>
              <Th>Broker</Th>
              <Th>Time</Th>
              <Th>Mode</Th>
            </tr>
          </thead>
          <tbody>
            {orders.map((o) => (
              <tr key={o.id}>
                <Td className="num text-xs">{o.id}</Td>
                <Td className="text-muted">{o.strategy}</Td>
                <Td>{o.instrument}</Td>
                <Td className={o.side === "BUY" ? "text-profit" : "text-loss"}>{o.side}</Td>
                <Td align="right" className="num">{o.qty}</Td>
                <Td align="right" className="num">{o.price.toFixed(1)}</Td>
                <Td className="text-muted">{o.type}</Td>
                <Td><StatusChip status={o.status} /></Td>
                <Td className="text-muted">{o.broker}</Td>
                <Td className="num text-muted">{o.time}</Td>
                <Td><ModeBadge mode={o.mode} /></Td>
              </tr>
            ))}
          </tbody>
        </Table>
      </Panel>
    </div>
  );
}
