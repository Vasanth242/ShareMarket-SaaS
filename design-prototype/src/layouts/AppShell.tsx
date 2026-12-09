import { NavLink, Outlet } from "react-router-dom";
import { cn, ModeBadge } from "../components/ui";

const MAIN_NAV = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/strategies", label: "Strategies" },
  { to: "/trades", label: "Active Trades" },
  { to: "/orders", label: "Orders" },
  { to: "/history", label: "Trade History" },
  { to: "/brokers", label: "Broker Connections" },
  { to: "/configurations", label: "Profiles & Configurations" },
  { to: "/subscriptions", label: "Subscriptions" },
  { to: "/notifications", label: "Notifications" },
  { to: "/security", label: "Security" },
  { to: "/profile", label: "Profile" },
];

const ADMIN_NAV = [
  { to: "/admin/users", label: "User Management" },
  { to: "/admin/roles", label: "Roles & Permissions" },
  { to: "/admin/strategies", label: "Strategy & Plugin Mgmt" },
  { to: "/admin/subscriptions", label: "Subscription Mgmt" },
  { to: "/admin/audit", label: "Audit Logs" },
  { to: "/admin/monitoring", label: "System Monitoring" },
  { to: "/admin/settings", label: "Platform Settings" },
];

function NavItem({
  to,
  label,
  end,
}: {
  to: string;
  label: string;
  end?: boolean;
}) {
  return (
    <NavLink
      to={to}
      end={end}
      className={({ isActive }) =>
        cn(
          "block rounded px-3 py-2 text-sm transition-colors",
          isActive
            ? "bg-surface2 text-text font-medium"
            : "text-muted hover:bg-surface2/60 hover:text-text"
        )
      }
    >
      {label}
    </NavLink>
  );
}

export function AppShell() {
  return (
    <div className="flex min-h-screen bg-bg text-text">
      <aside className="hidden w-64 shrink-0 flex-col border-r border-border bg-surface md:flex">
        <div className="flex items-center gap-2 border-b border-border px-4 py-4">
          <span className="grid h-8 w-8 place-items-center rounded bg-accent/15 text-accent font-bold">
            TP
          </span>
          <div>
            <div className="text-sm font-semibold leading-tight">Trading Platform</div>
            <div className="text-[11px] text-muted">Multi-Strategy SaaS</div>
          </div>
        </div>
        <nav className="flex-1 space-y-0.5 overflow-y-auto px-2 py-3" aria-label="Primary">
          {MAIN_NAV.map((n) => (
            <NavItem key={n.to} {...n} />
          ))}
          <div className="px-3 pb-1 pt-4 text-[11px] font-semibold uppercase tracking-wide text-muted">
            Administration
          </div>
          {ADMIN_NAV.map((n) => (
            <NavItem key={n.to} {...n} />
          ))}
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center justify-between gap-3 border-b border-border bg-surface px-4 py-3">
          <div className="flex items-center gap-2 text-sm text-muted">
            <span className="h-2 w-2 rounded-full bg-profit" aria-hidden />
            <span>Broker connected · Zerodha</span>
          </div>
          <div className="flex items-center gap-3">
            <ModeBadge mode="PAPER" />
            <div className="flex items-center gap-2">
              <span className="grid h-8 w-8 place-items-center rounded-full bg-surface2 text-xs font-semibold">
                AM
              </span>
              <span className="hidden text-sm sm:block">Aarav Mehta</span>
            </div>
          </div>
        </header>

        <div className="border-b border-info/30 bg-info/10 px-4 py-1.5 text-center text-xs text-info">
          Simulated data — design prototype. No broker connection, no orders, no live trading.
        </div>

        <main className="mx-auto w-full max-w-[1440px] flex-1 px-4 py-6 md:px-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
