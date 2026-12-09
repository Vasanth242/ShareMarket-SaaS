import {
  PageHeader,
  Panel,
  Table,
  Th,
  Td,
  StatusChip,
  StatusDot,
  Button,
  MetricTile,
  Field,
  TextInput,
  Select,
  Toggle,
  RiskMeter,
  Banner,
} from "../components/ui";
import { adminUsers, auditEvents, workers, strategies, plans } from "../lib/mock";

export function AdminUsers() {
  return (
    <div>
      <PageHeader title="User Management" subtitle="Manage users, roles and account status." />
      <Panel>
        <Table caption="Users">
          <thead>
            <tr>
              <Th>Name</Th>
              <Th>Email</Th>
              <Th>Role</Th>
              <Th>Status</Th>
              <Th align="right">Subscriptions</Th>
              <Th align="right">Actions</Th>
            </tr>
          </thead>
          <tbody>
            {adminUsers.map((u) => (
              <tr key={u.id}>
                <Td>{u.name}</Td>
                <Td className="text-muted">{u.email}</Td>
                <Td>{u.role}</Td>
                <Td><StatusChip status={u.status} /></Td>
                <Td align="right" className="num">{u.subs}</Td>
                <Td align="right">
                  <div className="flex justify-end gap-2">
                    <Button variant="secondary">Edit</Button>
                    <Button variant="danger">Suspend</Button>
                  </div>
                </Td>
              </tr>
            ))}
          </tbody>
        </Table>
      </Panel>
    </div>
  );
}

const ROLES = ["Super Administrator", "Administrator", "User"];
const PERMS = [
  "strategy.view",
  "strategy.start",
  "strategy.configure",
  "broker.manage",
  "subscription.manage",
  "admin.users",
  "audit.view",
];

export function AdminRoles() {
  return (
    <div>
      <PageHeader title="Roles & Permissions" subtitle="Granular permission matrix (backend-enforced)." />
      <Panel>
        <Table caption="Role permission matrix">
          <thead>
            <tr>
              <Th>Permission</Th>
              {ROLES.map((r) => (
                <Th key={r} align="center">{r}</Th>
              ))}
            </tr>
          </thead>
          <tbody>
            {PERMS.map((p, i) => (
              <tr key={p}>
                <Td className="text-text">{p}</Td>
                {ROLES.map((r, ri) => {
                  const granted = ri === 0 || (ri === 1 && i < 5) || (ri === 2 && i < 3);
                  return (
                    <Td key={r} align="center">
                      <span className={granted ? "text-profit" : "text-muted"}>
                        {granted ? "✓" : "—"}
                      </span>
                    </Td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </Table>
      </Panel>
    </div>
  );
}

export function AdminStrategies() {
  return (
    <div>
      <PageHeader title="Strategy & Plugin Management" subtitle="Catalogue, versions and worker status." />
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Strategies & versions">
          <Table caption="Strategies">
            <thead>
              <tr>
                <Th>Strategy</Th>
                <Th>Version</Th>
                <Th>Status</Th>
                <Th>Health</Th>
              </tr>
            </thead>
            <tbody>
              {strategies.map((s) => (
                <tr key={s.id}>
                  <Td>{s.name}</Td>
                  <Td className="num text-muted">{s.version}</Td>
                  <Td><StatusChip status={s.status} /></Td>
                  <Td><StatusDot health={s.health} /></Td>
                </tr>
              ))}
            </tbody>
          </Table>
        </Panel>
        <Panel title="Workers">
          <Table caption="Workers">
            <thead>
              <tr>
                <Th>Instance</Th>
                <Th>Status</Th>
                <Th>PID</Th>
                <Th>Heartbeat</Th>
              </tr>
            </thead>
            <tbody>
              {workers.map((w) => (
                <tr key={w.id}>
                  <Td className="text-xs">{w.instance}</Td>
                  <Td><StatusChip status={w.status} /></Td>
                  <Td className="num text-muted">{w.pid}</Td>
                  <Td className="text-muted">{w.heartbeat}</Td>
                </tr>
              ))}
            </tbody>
          </Table>
        </Panel>
      </div>
    </div>
  );
}

export function AdminSubscriptions() {
  return (
    <div>
      <PageHeader title="Subscription Management" subtitle="Plans, entitlements and overrides." />
      <Panel>
        <Table caption="Plans">
          <thead>
            <tr>
              <Th>Plan</Th>
              <Th>Price</Th>
              <Th>Strategies</Th>
              <Th>Status</Th>
              <Th align="right">Actions</Th>
            </tr>
          </thead>
          <tbody>
            {plans.map((p) => (
              <tr key={p.id}>
                <Td>{p.name}</Td>
                <Td className="num">{p.price}</Td>
                <Td className="text-muted">{p.strategies.join(", ")}</Td>
                <Td><StatusChip status={p.status} label={p.status === "ACTIVE" ? "Active" : "None"} /></Td>
                <Td align="right">
                  <div className="flex justify-end gap-2">
                    <Button variant="secondary">Edit</Button>
                    <Button variant="danger">Revoke</Button>
                  </div>
                </Td>
              </tr>
            ))}
          </tbody>
        </Table>
      </Panel>
    </div>
  );
}

export function AdminAudit() {
  return (
    <div>
      <PageHeader title="Audit Logs" subtitle="Append-only security and administrative trail." />
      <Panel>
        <Table caption="Audit log">
          <thead>
            <tr>
              <Th>Actor</Th>
              <Th>Action</Th>
              <Th>Target</Th>
              <Th>IP</Th>
              <Th>Severity</Th>
              <Th align="right">Time</Th>
            </tr>
          </thead>
          <tbody>
            {auditEvents.map((a) => (
              <tr key={a.id}>
                <Td className="text-muted">{a.actor}</Td>
                <Td className="num text-text">{a.action}</Td>
                <Td className="text-muted">{a.target}</Td>
                <Td className="num text-muted">{a.ip}</Td>
                <Td><StatusChip status={a.severity === "HIGH" ? "FAILED" : a.severity} label={a.severity} /></Td>
                <Td align="right" className="num text-muted">{a.time}</Td>
              </tr>
            ))}
          </tbody>
        </Table>
      </Panel>
    </div>
  );
}

export function AdminMonitoring() {
  return (
    <div>
      <PageHeader title="System Monitoring" subtitle="Platform, worker, broker and execution health." />
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <MetricTile label="API latency p95" value="128 ms" sub="healthy" />
        <MetricTile label="DB write queue" value="0" sub="SQLite WAL" />
        <MetricTile label="Workers running" value="2 / 3" sub="1 failed" />
        <MetricTile label="Broker uptime" value="99.9%" sub="Zerodha" />
      </div>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        <Panel title="Worker fleet">
          <Table caption="Workers">
            <thead>
              <tr>
                <Th>Instance</Th>
                <Th>Status</Th>
                <Th>Heartbeat</Th>
                <Th>Host</Th>
              </tr>
            </thead>
            <tbody>
              {workers.map((w) => (
                <tr key={w.id}>
                  <Td className="text-xs">{w.instance}</Td>
                  <Td><StatusChip status={w.status} /></Td>
                  <Td className={w.status === "FAILED" ? "text-loss" : "text-muted"}>{w.heartbeat}</Td>
                  <Td className="text-muted">{w.host}</Td>
                </tr>
              ))}
            </tbody>
          </Table>
        </Panel>
        <Panel title="Resource & risk">
          <div className="space-y-4">
            <RiskMeter pct={38} />
            <RiskMeter pct={62} />
            <Banner tone="error">Worker swing/(none) FAILED — heartbeat missed 3m ago.</Banner>
            <Banner tone="info">Reconciliation last ran 2m ago · 0 mismatches.</Banner>
          </div>
        </Panel>
      </div>
    </div>
  );
}

export function AdminSettings() {
  return (
    <div>
      <PageHeader title="Platform Settings" subtitle="Platform-wide configuration and safety controls." />
      <div className="grid gap-4 lg:grid-cols-2">
        <Panel title="Execution safety">
          <div className="space-y-3">
            <div className="flex items-center justify-between rounded border border-border px-3 py-2">
              <div>
                <div className="text-sm text-text">Global live trading</div>
                <div className="text-xs text-muted">Master switch · OFF by default</div>
              </div>
              <Toggle checked={false} label="Global live trading (off)" />
            </div>
            <Field label="Max order value (INR)" htmlFor="mov">
              <TextInput id="mov" type="number" defaultValue={200000} className="num" />
            </Field>
            <Field label="Max daily loss (INR)" htmlFor="mdl">
              <TextInput id="mdl" type="number" defaultValue={50000} className="num" />
            </Field>
            <Field label="Max orders per minute" htmlFor="mop">
              <TextInput id="mop" type="number" defaultValue={30} className="num" />
            </Field>
          </div>
        </Panel>
        <Panel title="Environment">
          <dl className="space-y-2 text-sm">
            <div className="flex justify-between">
              <dt className="text-muted">Environment</dt>
              <dd className="text-text">production (simulated)</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted">Database</dt>
              <dd className="text-text">SQLite (WAL)</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted">Celery pool</dt>
              <dd className="text-text">threads</dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-muted">Encryption key</dt>
              <dd className="text-text">configured</dd>
            </div>
          </dl>
          <div className="mt-3 flex gap-2">
            <Button variant="primary">Save settings</Button>
            <Button variant="ghost">View audit log</Button>
          </div>
        </Panel>
      </div>
    </div>
  );
}
