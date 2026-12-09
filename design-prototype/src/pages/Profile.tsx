import {
  PageHeader,
  Panel,
  Field,
  TextInput,
  Select,
  Button,
} from "../components/ui";

export function Profile() {
  return (
    <div>
      <PageHeader
        title="Profile"
        subtitle="Your account information and preferences."
      />
      <div className="grid gap-4 lg:grid-cols-3">
        <Panel title="Identity" className="lg:col-span-2">
          <div className="grid gap-4 sm:grid-cols-2">
            <Field label="Full name" htmlFor="fn">
              <TextInput id="fn" defaultValue="Aarav Mehta" />
            </Field>
            <Field label="Email" htmlFor="em" hint="Login identifier">
              <TextInput id="em" type="email" defaultValue="aarav@example.com" />
            </Field>
            <Field label="Timezone" htmlFor="tz">
              <Select id="tz" defaultValue="Asia/Kolkata">
                <option value="Asia/Kolkata">Asia/Kolkata</option>
                <option value="UTC">UTC</option>
              </Select>
            </Field>
            <Field label="Default execution mode" htmlFor="dm">
              <Select id="dm" defaultValue="PAPER">
                <option value="PAPER">Paper (default)</option>
                <option value="LIVE" disabled>Live (requires authorization)</option>
              </Select>
            </Field>
          </div>
          <div className="mt-4">
            <Button variant="primary">Save profile</Button>
          </div>
        </Panel>

        <Panel title="Account summary">
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between">
              <dt className="text-muted">Role</dt>
              <dd className="text-text">User</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted">Strategies</dt>
              <dd className="text-text">2 subscribed</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted">Broker</dt>
              <dd className="text-text">Zerodha connected</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted">Execution</dt>
              <dd className="text-text">Paper</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted">Member since</dt>
              <dd className="text-text">Oct 2026</dd>
            </div>
          </dl>
        </Panel>
      </div>
    </div>
  );
}
