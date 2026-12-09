import {
  PageHeader,
  Panel,
  Table,
  Th,
  Td,
  StatusChip,
  Field,
  TextInput,
  Button,
  Banner,
} from "../components/ui";

const sessions = [
  { id: "S-1", device: "Chrome · Windows", ip: "203.0.113.20", last: "Now", current: true },
  { id: "S-2", device: "Safari · iPhone", ip: "203.0.113.44", last: "2h ago", current: false },
];

const activity = [
  { id: "L-1", event: "Login succeeded", ip: "203.0.113.20", time: "Today 09:10" },
  { id: "L-2", event: "Password changed", ip: "203.0.113.20", time: "2d ago" },
  { id: "L-3", event: "Login failed", ip: "198.51.100.7", time: "3d ago" },
];

export function Security() {
  return (
    <div>
      <PageHeader
        title="Security"
        subtitle="Account security, sessions and recent activity."
      />
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Password">
          <div className="space-y-3">
            <Field label="Current password" htmlFor="cp">
              <TextInput id="cp" type="password" placeholder="••••••••" />
            </Field>
            <Field label="New password" htmlFor="np" hint="Min 12 chars, mixed case, number, symbol">
              <TextInput id="np" type="password" placeholder="••••••••" />
            </Field>
            <Field label="Confirm new password" htmlFor="cnp">
              <TextInput id="cnp" type="password" placeholder="••••••••" />
            </Field>
            <Button variant="primary">Update password</Button>
          </div>
        </Panel>

        <Panel title="Multi-factor authentication">
          <Banner tone="info">
            MFA is an extension point. TOTP enrollment is not enabled in this prototype.
          </Banner>
          <div className="mt-3 flex items-center justify-between rounded border border-border px-3 py-2">
            <div>
              <div className="text-sm text-text">Authenticator app</div>
              <div className="text-xs text-muted">Not configured</div>
            </div>
            <StatusChip status="PAUSED" label="Not enabled" />
          </div>
          <div className="mt-3">
            <Button variant="secondary">Set up MFA</Button>
          </div>
        </Panel>

        <Panel title="Active sessions">
          <Table caption="Sessions">
            <thead>
              <tr>
                <Th>Device</Th>
                <Th>IP</Th>
                <Th>Last active</Th>
                <Th align="right">Action</Th>
              </tr>
            </thead>
            <tbody>
              {sessions.map((s) => (
                <tr key={s.id}>
                  <Td>
                    {s.device}
                    {s.current && <span className="ml-2 text-xs text-profit">(this device)</span>}
                  </Td>
                  <Td className="num text-muted">{s.ip}</Td>
                  <Td className="text-muted">{s.last}</Td>
                  <Td align="right">
                    {!s.current && <Button variant="danger">Revoke</Button>}
                  </Td>
                </tr>
              ))}
            </tbody>
          </Table>
        </Panel>

        <Panel title="Account activity">
          <Table caption="Activity">
            <thead>
              <tr>
                <Th>Event</Th>
                <Th>IP</Th>
                <Th align="right">Time</Th>
              </tr>
            </thead>
            <tbody>
              {activity.map((a) => (
                <tr key={a.id}>
                  <Td className="text-text">{a.event}</Td>
                  <Td className="num text-muted">{a.ip}</Td>
                  <Td align="right" className="text-muted">{a.time}</Td>
                </tr>
              ))}
            </tbody>
          </Table>
        </Panel>
      </div>
    </div>
  );
}
