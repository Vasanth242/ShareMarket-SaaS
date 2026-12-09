import { PageHeader, Panel, StatusChip, Button } from "../components/ui";
import { notifications } from "../lib/mock";

export function Notifications() {
  return (
    <div>
      <PageHeader
        title="Notifications"
        subtitle="Execution, broker, subscription and security alerts."
        actions={<Button variant="ghost">Mark all read</Button>}
      />
      <Panel>
        <ul className="divide-y divide-border">
          {notifications.map((n) => (
            <li key={n.id} className="flex items-start gap-3 py-3">
              <StatusChip status={n.severity} label={n.severity} />
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <span className={n.read ? "text-muted" : "font-medium text-text"}>
                    {n.title}
                  </span>
                  <span className="num shrink-0 text-xs text-muted">{n.time}</span>
                </div>
                <p className="text-sm text-muted">{n.body}</p>
              </div>
              {!n.read && <span className="mt-1 h-2 w-2 shrink-0 rounded-full bg-accent" aria-label="unread" />}
            </li>
          ))}
        </ul>
      </Panel>
    </div>
  );
}
