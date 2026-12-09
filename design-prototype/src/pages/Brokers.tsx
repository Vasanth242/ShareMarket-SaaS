import {
  PageHeader,
  Panel,
  StatusChip,
  Button,
  Banner,
  Table,
  Th,
  Td,
} from "../components/ui";
import { brokers } from "../lib/mock";

export function Brokers() {
  return (
    <div>
      <PageHeader
        title="Broker Connections"
        subtitle="Connect and monitor brokers. Credentials are encrypted and never displayed."
      />
      <Banner tone="warn">
        Credentials are shown masked only. Secrets are encrypted at rest and never returned by the API.
      </Banner>
      <div className="mt-4 grid gap-4 md:grid-cols-2">
        {brokers.map((b) => (
          <Panel key={b.id} title={b.name}>
            <Table caption={`${b.name} connection`}>
              <tbody>
                <tr>
                  <Td className="text-muted">Connection</Td>
                  <Td align="right"><StatusChip status={b.connection} /></Td>
                </tr>
                <tr>
                  <Td className="text-muted">Authentication</Td>
                  <Td align="right"><StatusChip status={b.auth} /></Td>
                </tr>
                <tr>
                  <Td className="text-muted">Credential</Td>
                  <Td align="right" className="num text-text">{b.credential}</Td>
                </tr>
                <tr>
                  <Td className="text-muted">Last connection</Td>
                  <Td align="right" className="text-text">{b.lastConn}</Td>
                </tr>
                <tr>
                  <Td className="text-muted">Token expiry</Td>
                  <Td align="right" className="text-text">{b.tokenExpiry}</Td>
                </tr>
              </tbody>
            </Table>
            <div className="mt-3 flex gap-2">
              <Button variant="secondary">Test connection</Button>
              <Button variant="secondary">Reauthorize</Button>
              <Button variant="danger">Disconnect</Button>
            </div>
          </Panel>
        ))}
      </div>
    </div>
  );
}
