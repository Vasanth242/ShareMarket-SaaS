import {
  PageHeader,
  Panel,
  Table,
  Th,
  Td,
  StatusChip,
  Field,
  TextInput,
  Select,
  Toggle,
  Button,
  Banner,
} from "../components/ui";

const profiles = [
  { id: "PR-1", name: "Conservative", strategy: "Daily Momentum", updated: "2d ago", active: true },
  { id: "PR-2", name: "Aggressive", strategy: "Daily Momentum", updated: "5h ago", active: false },
  { id: "PR-3", name: "Index — Standard", strategy: "Index Options", updated: "1h ago", active: true },
];

export function Configurations() {
  return (
    <div>
      <PageHeader
        title="Profiles & Configurations"
        subtitle="User-specific strategy configuration profiles. Schema-driven and validated."
      />
      <div className="grid gap-4 lg:grid-cols-5">
        <Panel title="Profiles" className="lg:col-span-2">
          <Table caption="Configuration profiles">
            <thead>
              <tr>
                <Th>Profile</Th>
                <Th>Strategy</Th>
                <Th>Status</Th>
              </tr>
            </thead>
            <tbody>
              {profiles.map((p) => (
                <tr key={p.id}>
                  <Td>
                    <div className="text-text">{p.name}</div>
                    <div className="text-xs text-muted">updated {p.updated}</div>
                  </Td>
                  <Td className="text-muted">{p.strategy}</Td>
                  <Td>
                    <StatusChip status={p.active ? "ACTIVE" : "PAUSED"} label={p.active ? "Active" : "Idle"} />
                  </Td>
                </tr>
              ))}
            </tbody>
          </Table>
          <div className="mt-3">
            <Button variant="secondary">New profile</Button>
          </div>
        </Panel>

        <Panel title="Edit: Conservative (Daily Momentum)" className="lg:col-span-3">
          <Banner tone="info">
            Form is generated from the strategy's configuration schema. Values validated server-side.
          </Banner>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            <Field label="Max positions" hint="1–20" htmlFor="mp">
              <TextInput id="mp" type="number" defaultValue={5} min={1} max={20} className="num" />
            </Field>
            <Field label="Risk per trade (%)" hint="0.1–5.0" htmlFor="rp">
              <TextInput id="rp" type="number" defaultValue={1.5} step={0.1} className="num" />
            </Field>
            <Field label="Order type" htmlFor="ot">
              <Select id="ot" defaultValue="LIMIT">
                <option value="MARKET">Market</option>
                <option value="LIMIT">Limit</option>
                <option value="SL">Stop-loss</option>
              </Select>
            </Field>
            <Field label="Sizing mode" htmlFor="sz">
              <Select id="sz" defaultValue="RISK">
                <option value="RISK">Risk-based</option>
                <option value="FIXED">Fixed quantity</option>
              </Select>
            </Field>
            <Field label="Instrument universe" hint="Comma-separated symbols" error="">
              <TextInput defaultValue="NIFTY50, RELIANCE, TCS" />
            </Field>
            <Field label="Execution window (market hours)">
              <TextInput defaultValue="09:20 – 15:10" />
            </Field>
          </div>
          <div className="mt-4 flex items-center justify-between rounded border border-border px-3 py-2">
            <div>
              <div className="text-sm text-text">Live trading</div>
              <div className="text-xs text-muted">Disabled by default · requires explicit authorization</div>
            </div>
            <Toggle checked={false} label="Live trading (disabled)" />
          </div>
          <div className="mt-4 flex gap-2">
            <Button variant="primary">Save</Button>
            <Button variant="secondary">Preview</Button>
            <Button variant="ghost">Reset to defaults</Button>
          </div>
        </Panel>
      </div>
    </div>
  );
}
