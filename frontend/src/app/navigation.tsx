import type { ReactNode } from "react";

export interface NavItem {
  to: string;
  label: string;
  icon?: string;
  end?: boolean;
  permission?: string;
  /** No page exists yet: rendered as a non-clickable entry. */
  planned?: boolean;
  tag?: "LIVE" | "PAPER";
}

export interface NavGroup {
  label: string;
  icon: string;
  /** Direct link when the group has a single destination. */
  to?: string;
  children?: NavItem[];
}

export const ADMIN_NAV: NavItem[] = [
  { to: "/admin/plans", label: "Subscription Plans", permission: "admin.plans.manage" },
  { to: "/admin/subscriptions", label: "Subscriptions", permission: "admin.subscriptions.manage" },
  { to: "/admin/audit", label: "Audit Logs", permission: "admin.audit.view" },
  { to: "/admin/users", label: "User Management", permission: "admin.users.manage" },
  { to: "/admin/roles", label: "Roles & Permissions", permission: "admin.roles.manage" },
  { to: "/admin/monitoring", label: "System Monitoring", permission: "admin.users.manage", planned: true },
  { to: "/admin/settings", label: "Platform Settings", permission: "admin.settings.manage", planned: true },
];

export const TOP_NAV: NavGroup[] = [
  { label: "Dashboard", icon: "◫", to: "/" },
  {
    label: "Strategies",
    icon: "◈",
    children: [
      { to: "/strategies", label: "Catalogue" },
      { to: "/instances", label: "Instances" },
    ],
  },
  {
    label: "Live",
    icon: "◆",
    children: [
      { to: "/live/st-monitor", label: "ST Live Monitor", tag: "LIVE", permission: "integration.view" },
      { to: "/market", label: "Market Data", tag: "LIVE" },
      { to: "/live/st", label: "ST Daily Touch", tag: "LIVE" },
      { to: "/live/index-monitor", label: "Index Paper Monitor", tag: "PAPER", permission: "strategies.view" },
    ],
  },
  {
    label: "Trading",
    icon: "▲",
    children: [
      { to: "/trades", label: "Active Trades" },
      { to: "/paper-orders", label: "Paper Orders" },
      { to: "/risk", label: "Risk Management" },
      { to: "/history", label: "Trade History" },
      { to: "/orders", label: "Live Orders", planned: true },
    ],
  },
  {
    label: "Account",
    icon: "◎",
    children: [
      { to: "/brokers", label: "Broker Connections" },
      { to: "/subscriptions", label: "Subscriptions" },
      { to: "/notifications", label: "Notifications" },
      { to: "/profile", label: "Profile" },
      { to: "/security", label: "Security" },
    ],
  },
];

/** Flat list used by the mobile menu. */
export const ALL_NAV: NavGroup[] = [
  { label: "Dashboard", icon: "◫", to: "/" },
  ...TOP_NAV.filter((group) => group.children),
];

export function navItemIcon(item: NavItem): ReactNode {
  return <span aria-hidden>{item.icon ?? "•"}</span>;
}
