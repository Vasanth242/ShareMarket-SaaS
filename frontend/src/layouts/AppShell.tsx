import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Badge,
  IconButton,
  ModeBadge,
  cn,
} from "../components/ui";
import { ADMIN_NAV, TOP_NAV, type NavGroup, type NavItem } from "../app/navigation";
import { useAuth } from "../auth/AuthContext";
import { ThemeSwitcher } from "../theme/ThemeSwitcher";
import { unreadNotificationCount } from "../services/notifications";

function initials(value: string): string {
  const parts = value.trim().split(/\s+/).filter(Boolean);
  if (parts.length === 0) return "U";
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

function isGroupActive(group: NavGroup, pathname: string): boolean {
  if (group.to) return group.to === "/" ? pathname === "/" : pathname.startsWith(group.to);
  return (group.children ?? []).some((item) => pathname.startsWith(item.to));
}

function Tag({ tag }: { tag: "LIVE" | "PAPER" }) {
  return tag === "LIVE" ? (
    <span className="rounded bg-loss px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-wide text-inverse">
      Live
    </span>
  ) : (
    <span className="rounded border border-info px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-wide text-info">
      Paper
    </span>
  );
}

function MenuLink({ item, onNavigate }: { item: NavItem; onNavigate: () => void }) {
  if (item.planned) {
    return (
      <span
        className="flex cursor-not-allowed items-center justify-between gap-3 rounded-md px-2.5 py-2 text-sm text-subtle"
        aria-disabled="true"
        title="Planned — not implemented"
      >
        <span>{item.label}</span>
        <span className="rounded border border-border px-1.5 text-[10px] uppercase tracking-wide">
          Soon
        </span>
      </span>
    );
  }
  return (
    <NavLink
      to={item.to}
      onClick={onNavigate}
      className={({ isActive }) =>
        cn(
          "flex items-center justify-between gap-3 rounded-md px-2.5 py-2 text-sm transition-colors",
          isActive
            ? "bg-accentsoft font-medium text-accent"
            : "text-muted hover:bg-surface2 hover:text-text"
        )
      }
    >
      <span>{item.label}</span>
      {item.tag && <Tag tag={item.tag} />}
    </NavLink>
  );
}

export function AppShell() {
  const { user, logout, hasPermission } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const [openGroup, setOpenGroup] = useState<string | null>(null);
  const [mobileOpen, setMobileOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [unread, setUnread] = useState(0);
  const navRef = useRef<HTMLDivElement>(null);
  const userRef = useRef<HTMLDivElement>(null);

  const displayName = user?.display_name || user?.email || "User";

  const adminItems = useMemo(
    () => ADMIN_NAV.filter((item) => !item.permission || hasPermission(item.permission)),
    [hasPermission]
  );

  const groups = useMemo<NavGroup[]>(() => {
    if (adminItems.length === 0) return TOP_NAV;
    return [...TOP_NAV, { label: "Admin", icon: "⚙", children: adminItems }];
  }, [adminItems]);

  useEffect(() => {
    setOpenGroup(null);
    setMobileOpen(false);
    setMenuOpen(false);
  }, [location.pathname]);

  useEffect(() => {
    function onPointerDown(event: MouseEvent) {
      if (navRef.current && !navRef.current.contains(event.target as Node)) setOpenGroup(null);
      if (userRef.current && !userRef.current.contains(event.target as Node)) setMenuOpen(false);
    }
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setOpenGroup(null);
        setMenuOpen(false);
        setMobileOpen(false);
      }
    }
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, []);

  const loadUnread = useCallback(async () => {
    try {
      const result = await unreadNotificationCount();
      setUnread(result.count);
    } catch {
      setUnread(0);
    }
  }, []);

  useEffect(() => {
    void loadUnread();
    const timer = window.setInterval(() => void loadUnread(), 20_000);
    return () => window.clearInterval(timer);
  }, [loadUnread]);

  return (
    <div className="min-h-screen bg-bg text-text">
      <header className="sticky top-0 z-40 border-b border-border bg-surface">
        <div className="mx-auto grid h-16 max-w-content grid-cols-[auto_1fr_auto] items-center gap-2 px-4 md:px-6">
          <Link to="/" className="flex items-center gap-2.5" aria-label="ShareMarket home">
            <span className="grid h-9 w-9 place-items-center rounded-lg bg-accent text-sm font-bold text-accentcontrast shadow-sm">
              S
            </span>
            <span className="hidden flex-col leading-tight sm:flex">
              <span className="text-sm font-semibold tracking-tight text-text">ShareMarket</span>
              <span className="text-[10px] uppercase tracking-wider text-subtle">
                Trading Workspace
              </span>
            </span>
          </Link>

          <div
            ref={navRef}
            className="hidden items-center justify-self-center rounded-full border border-border bg-surface p-1 shadow-xs lg:flex"
          >
            {groups.map((group) => {
              const active = isGroupActive(group, location.pathname);
              const pill = cn(
                "rounded-full px-3.5 py-1.5 text-xs font-medium transition-colors",
                active
                  ? "bg-action text-actiontext shadow-xs"
                  : "text-muted hover:bg-surface2 hover:text-text"
              );
              if (group.to) {
                return (
                  <NavLink key={group.label} to={group.to} end className={pill}>
                    {group.label}
                  </NavLink>
                );
              }
              const open = openGroup === group.label;
              return (
                <div key={group.label} className="relative">
                  <button
                    type="button"
                    onClick={() => setOpenGroup(open ? null : group.label)}
                    aria-expanded={open}
                    aria-haspopup="menu"
                    className={cn(pill, "flex items-center gap-1")}
                  >
                    {group.label}
                    <span aria-hidden className={cn("text-[9px] transition-transform", open && "rotate-180")}>
                      ▾
                    </span>
                  </button>
                  {open && (
                    <div
                      role="menu"
                      className="absolute left-0 top-full z-50 mt-1.5 w-60 rounded-xl border border-border bg-surface p-1.5 shadow-lg"
                    >
                      {(group.children ?? []).map((item) => (
                        <MenuLink
                          key={item.to}
                          item={item}
                          onNavigate={() => setOpenGroup(null)}
                        />
                      ))}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          <div className="flex items-center justify-self-end gap-1">
            <ThemeSwitcher compact className="hidden sm:inline-flex" />

            <button
              type="button"
              onClick={() => navigate("/notifications")}
              className="relative inline-grid h-9 w-9 place-items-center rounded-lg text-muted transition-colors hover:bg-surface2 hover:text-text"
              aria-label={unread > 0 ? `Notifications, ${unread} unread` : "Notifications"}
            >
              <span aria-hidden>◔</span>
              {unread > 0 && (
                <span className="absolute right-1 top-1 grid h-4 min-w-4 place-items-center rounded-full bg-loss px-1 text-[10px] font-bold text-inverse">
                  {unread > 9 ? "9+" : unread}
                </span>
              )}
            </button>

            <div ref={userRef} className="relative">
              <button
                type="button"
                onClick={() => setMenuOpen((value) => !value)}
                aria-haspopup="menu"
                aria-expanded={menuOpen}
                className="flex items-center gap-2 rounded-lg py-1 pl-1 pr-1.5 transition-colors hover:bg-surface2"
              >
                <span className="grid h-8 w-8 place-items-center rounded-full bg-accent text-[11px] font-semibold text-accentcontrast">
                  {initials(displayName)}
                </span>
                <span className="hidden max-w-[140px] truncate text-xs font-medium text-text xl:block">
                  {displayName}
                </span>
                <span aria-hidden className="text-[9px] text-subtle">▾</span>
              </button>
              {menuOpen && (
                <div
                  role="menu"
                  className="absolute right-0 z-50 mt-1.5 w-56 rounded-xl border border-border bg-surface p-1.5 shadow-lg"
                >
                  <div className="border-b border-border px-2.5 py-2">
                    <div className="truncate text-xs font-semibold text-text">{displayName}</div>
                    <div className="truncate text-[11px] text-subtle">
                      {user?.roles.join(", ") || "no role"}
                    </div>
                  </div>
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => navigate("/profile")}
                    className="mt-1 block w-full rounded-md px-2.5 py-2 text-left text-sm text-muted hover:bg-surface2 hover:text-text"
                  >
                    Profile &amp; preferences
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => navigate("/security")}
                    className="block w-full rounded-md px-2.5 py-2 text-left text-sm text-muted hover:bg-surface2 hover:text-text"
                  >
                    Security
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => navigate("/subscriptions")}
                    className="block w-full rounded-md px-2.5 py-2 text-left text-sm text-muted hover:bg-surface2 hover:text-text"
                  >
                    Subscriptions
                  </button>
                  <div className="my-1 border-t border-border" />
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => void logout()}
                    className="block w-full rounded-md px-2.5 py-2 text-left text-sm text-loss hover:bg-losssoft"
                  >
                    Sign out
                  </button>
                </div>
              )}
            </div>

            <IconButton
              label="Open navigation"
              className="lg:hidden"
              onClick={() => setMobileOpen((value) => !value)}
            >
              {mobileOpen ? "×" : "☰"}
            </IconButton>
          </div>
        </div>

        {mobileOpen && (
          <div className="border-t border-border bg-surface lg:hidden">
            <div className="mx-auto max-h-[70vh] max-w-content overflow-y-auto px-3 py-3">
              <div className="mb-2 flex items-center justify-between px-1">
                <span className="text-[10px] font-semibold uppercase tracking-wider text-subtle">
                  Navigation
                </span>
                <ThemeSwitcher compact className="sm:hidden" />
              </div>
              {groups.map((group) =>
                group.to ? (
                  <NavLink
                    key={group.label}
                    to={group.to}
                    end
                    onClick={() => setMobileOpen(false)}
                    className={({ isActive }) =>
                      cn(
                        "block rounded-md px-2.5 py-2 text-sm font-medium",
                        isActive ? "bg-accentsoft text-accent" : "text-text hover:bg-surface2"
                      )
                    }
                  >
                    {group.label}
                  </NavLink>
                ) : (
                  <div key={group.label} className="mt-3">
                    <div className="px-2.5 pb-1 text-[10px] font-semibold uppercase tracking-wider text-subtle">
                      {group.label}
                    </div>
                    {(group.children ?? []).map((item) => (
                      <MenuLink
                        key={item.to}
                        item={item}
                        onNavigate={() => setMobileOpen(false)}
                      />
                    ))}
                  </div>
                )
              )}
              <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-border px-1 pt-3">
                <ModeBadge mode="PAPER" />
                <Badge tone="neutral" dot={false}>
                  ST LIVE runs externally
                </Badge>
              </div>
            </div>
          </div>
        )}
      </header>

      <main className="mx-auto w-full max-w-content px-4 py-6 md:px-6 md:py-7">
        <Outlet />
      </main>

      <footer className="mx-auto flex max-w-content flex-wrap items-center justify-between gap-2 px-4 pb-6 text-[11px] text-subtle md:px-6">
        <span>ShareMarket · paper execution by default</span>
        <span>ST Daily Touch executes in its own service · read-only here</span>
      </footer>
    </div>
  );
}
