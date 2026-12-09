import { Link } from "react-router-dom";
import {
  PageHeader,
  Panel,
  StatusChip,
  ModeBadge,
  StatusDot,
  Button,
} from "../components/ui";
import { strategies } from "../lib/mock";

export function Strategies() {
  return (
    <div>
      <PageHeader
        title="Strategy Catalogue"
        subtitle="Subscribed and available strategies. Access is entitlement-controlled."
      />
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {strategies.map((s) => (
          <Panel key={s.id}>
            <div className="flex items-start justify-between gap-2">
              <div>
                <h3 className="text-base font-semibold text-text">{s.name}</h3>
                <div className="text-xs text-muted">v{s.version}</div>
              </div>
              <StatusChip status={s.access} label={
                s.access === "GRANTED" ? "Access granted" : s.access === "EXPIRED" ? "Expired" : "No access"
              } />
            </div>
            <p className="mt-2 text-sm text-muted">{s.description}</p>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <StatusChip status={s.status} />
              <ModeBadge mode={s.mode} />
              <StatusDot health={s.health} />
            </div>
            <div className="mt-4 flex items-center justify-between border-t border-border pt-3">
              <span className="text-xs text-muted">
                {s.instances} instance{s.instances === 1 ? "" : "s"}
              </span>
              <div className="flex gap-2">
                <Link to={`/strategies/${s.id}`}>
                  <Button variant="secondary">Open</Button>
                </Link>
                {s.access === "GRANTED" ? (
                  <Button variant="primary">Configure</Button>
                ) : (
                  <Button variant="ghost">Subscribe</Button>
                )}
              </div>
            </div>
          </Panel>
        ))}
      </div>
    </div>
  );
}
