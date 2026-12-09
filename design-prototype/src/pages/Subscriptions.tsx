import {
  PageHeader,
  Panel,
  StatusChip,
  Button,
} from "../components/ui";
import { plans } from "../lib/mock";

export function Subscriptions() {
  return (
    <div>
      <PageHeader
        title="Subscriptions"
        subtitle="Strategy-specific access. Entitlements are enforced server-side."
      />
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {plans.map((p) => (
          <Panel key={p.id}>
            <div className="flex items-start justify-between gap-2">
              <h3 className="text-base font-semibold text-text">{p.name}</h3>
              <StatusChip status={p.status} label={p.status === "ACTIVE" ? "Subscribed" : "Available"} />
            </div>
            <div className="num mt-2 text-lg text-text">{p.price}</div>
            <ul className="mt-2 space-y-1 text-sm text-muted">
              {p.strategies.map((s) => (
                <li key={s}>• {s}</li>
              ))}
            </ul>
            <dl className="mt-3 space-y-1 border-t border-border pt-3 text-xs text-muted">
              <div className="flex justify-between">
                <dt>Start</dt>
                <dd className="text-text">{p.start}</dd>
              </div>
              <div className="flex justify-between">
                <dt>Expiry</dt>
                <dd className="text-text">{p.expiry}</dd>
              </div>
              <div className="flex justify-between">
                <dt>Renewal</dt>
                <dd className="text-text">{p.renewal}</dd>
              </div>
            </dl>
            <div className="mt-4">
              {p.status === "ACTIVE" ? (
                <Button variant="secondary">Manage</Button>
              ) : (
                <Button variant="primary">Subscribe</Button>
              )}
            </div>
          </Panel>
        ))}
      </div>
    </div>
  );
}
