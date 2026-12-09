export type StrategyStatus = "RUNNING" | "PAUSED" | "STOPPED" | "DEGRADED";
export type Mode = "PAPER" | "LIVE";
export type Health = "OK" | "WARN" | "FAIL";

export interface Strategy {
  id: string;
  name: string;
  version: string;
  description: string;
  status: StrategyStatus;
  subscribed: boolean;
  access: "GRANTED" | "NONE" | "EXPIRED";
  mode: Mode;
  health: Health;
  instances: number;
}

export interface Metric {
  label: string;
  value: string;
  delta?: number;
  sub?: string;
}

export interface Trade {
  id: string;
  instrument: string;
  strategy: string;
  entry: number;
  current: number;
  qty: number;
  sl: number;
  target: number;
  trailing: number | null;
  pnl: number;
  status: "OPEN" | "PARTIAL";
  mode: Mode;
}

export interface Order {
  id: string;
  strategy: string;
  instrument: string;
  side: "BUY" | "SELL";
  qty: number;
  price: number;
  type: "MARKET" | "LIMIT" | "SL";
  status: "ACKED" | "PARTIAL" | "FILLED" | "REJECTED" | "CANCELLED";
  broker: string;
  time: string;
  mode: Mode;
}

export interface History {
  id: string;
  instrument: string;
  strategy: string;
  entry: number;
  exit: number;
  qty: number;
  pnl: number;
  duration: string;
  reason: string;
  mode: Mode;
}

export interface Broker {
  id: string;
  name: string;
  connection: "CONNECTED" | "DISCONNECTED" | "REAUTH_REQUIRED";
  auth: "VALID" | "EXPIRED" | "MISSING";
  credential: string;
  lastConn: string;
  tokenExpiry: string;
}

export interface Notification {
  id: string;
  severity: "INFO" | "WARN" | "ERROR" | "SUCCESS";
  title: string;
  body: string;
  time: string;
  read: boolean;
}

export interface Plan {
  id: string;
  name: string;
  price: string;
  strategies: string[];
  status: "ACTIVE" | "NONE";
  start: string;
  expiry: string;
  renewal: string;
}

export interface AdminUser {
  id: string;
  name: string;
  email: string;
  role: string;
  status: "ACTIVE" | "SUSPENDED";
  subs: number;
}

export interface AuditEvent {
  id: string;
  actor: string;
  action: string;
  target: string;
  ip: string;
  time: string;
  severity: "INFO" | "WARN" | "HIGH";
}

export interface Worker {
  id: string;
  instance: string;
  strategy: string;
  status: "RUNNING" | "STOPPING" | "FAILED";
  heartbeat: string;
  pid: number;
  host: string;
}

export const strategies: Strategy[] = [
  {
    id: "daily",
    name: "Daily Momentum",
    version: "1.4.0",
    description:
      "Intraday momentum entries on a scanned universe with trailing-stop management.",
    status: "RUNNING",
    subscribed: true,
    access: "GRANTED",
    mode: "PAPER",
    health: "OK",
    instances: 1,
  },
  {
    id: "index",
    name: "Index Options",
    version: "2.1.2",
    description:
      "Directional index option strategy with defined stop-loss and target bands.",
    status: "PAUSED",
    subscribed: true,
    access: "GRANTED",
    mode: "PAPER",
    health: "WARN",
    instances: 1,
  },
  {
    id: "swing",
    name: "Swing Breakout",
    version: "0.9.0",
    description: "Multi-day breakout strategy (catalogue preview, not subscribed).",
    status: "STOPPED",
    subscribed: false,
    access: "NONE",
    mode: "PAPER",
    health: "OK",
    instances: 0,
  },
];

export const metrics: Metric[] = [
  { label: "Daily P&L", value: "₹ 18,420", delta: 2.4, sub: "+2.4% vs yesterday" },
  { label: "Total P&L", value: "₹ 1,42,860", delta: 11.8, sub: "Since inception" },
  { label: "Active Trades", value: "6", sub: "5 open · 1 partial" },
  { label: "Active Instances", value: "2", sub: "2 workers healthy" },
  { label: "Open Exposure", value: "₹ 4.8L", sub: "Risk: 38% of cap" },
  { label: "Orders Today", value: "34", sub: "31 filled · 2 rejected" },
];

export const equityCurve = [
  120, 122, 121, 128, 126, 133, 137, 135, 141, 139, 146, 150, 148, 155, 159, 158,
  166, 170,
];

export const trades: Trade[] = [
  { id: "T-9001", instrument: "NIFTY 24NOV 24500 CE", strategy: "Index Options", entry: 182.5, current: 196.2, qty: 75, sl: 165, target: 220, trailing: 178, pnl: 1027.5, status: "OPEN", mode: "PAPER" },
  { id: "T-9002", instrument: "RELIANCE", strategy: "Daily Momentum", entry: 2941.1, current: 2932.4, qty: 20, sl: 2890, target: 3050, trailing: null, pnl: -174, status: "OPEN", mode: "PAPER" },
  { id: "T-9003", instrument: "TATAMOTORS", strategy: "Daily Momentum", entry: 1012.3, current: 1048.9, qty: 50, sl: 985, target: 1080, trailing: 1020, pnl: 1830, status: "OPEN", mode: "PAPER" },
  { id: "T-9004", instrument: "BANKNIFTY 24NOV 51000 PE", strategy: "Index Options", entry: 240.0, current: 233.5, qty: 30, sl: 268, target: 200, trailing: null, pnl: -195, status: "PARTIAL", mode: "PAPER" },
  { id: "T-9005", instrument: "INFY", strategy: "Daily Momentum", entry: 1588.0, current: 1601.2, qty: 40, sl: 1560, target: 1630, trailing: 1582, pnl: 528, status: "OPEN", mode: "PAPER" },
  { id: "T-9006", instrument: "HDFCBANK", strategy: "Daily Momentum", entry: 1672.4, current: 1668.1, qty: 25, sl: 1640, target: 1720, trailing: null, pnl: -107.5, status: "OPEN", mode: "PAPER" },
];

export const orders: Order[] = [
  { id: "O-77120", strategy: "Index Options", instrument: "NIFTY 24NOV 24500 CE", side: "BUY", qty: 75, price: 182.5, type: "LIMIT", status: "FILLED", broker: "Zerodha", time: "09:32:11", mode: "PAPER" },
  { id: "O-77121", strategy: "Daily Momentum", instrument: "TATAMOTORS", side: "BUY", qty: 50, price: 1012.3, type: "MARKET", status: "FILLED", broker: "Zerodha", time: "09:41:02", mode: "PAPER" },
  { id: "O-77122", strategy: "Daily Momentum", instrument: "RELIANCE", side: "BUY", qty: 20, price: 2941.1, type: "LIMIT", status: "PARTIAL", broker: "Zerodha", time: "10:05:44", mode: "PAPER" },
  { id: "O-77123", strategy: "Index Options", instrument: "BANKNIFTY 24NOV 51000 PE", side: "BUY", qty: 30, price: 240.0, type: "LIMIT", status: "ACKED", broker: "Zerodha", time: "10:12:19", mode: "PAPER" },
  { id: "O-77124", strategy: "Daily Momentum", instrument: "HDFCBANK", side: "SELL", qty: 25, price: 1668.1, type: "SL", status: "REJECTED", broker: "Zerodha", time: "10:20:51", mode: "PAPER" },
  { id: "O-77125", strategy: "Daily Momentum", instrument: "INFY", side: "BUY", qty: 40, price: 1588.0, type: "LIMIT", status: "FILLED", broker: "Zerodha", time: "10:33:07", mode: "PAPER" },
];

export const history: History[] = [
  { id: "H-4401", instrument: "TCS", strategy: "Daily Momentum", entry: 3610.0, exit: 3675.5, qty: 10, pnl: 655, duration: "3h 12m", reason: "Target", mode: "PAPER" },
  { id: "H-4402", instrument: "NIFTY 17NOV 24300 CE", strategy: "Index Options", entry: 150.2, exit: 121.4, qty: 50, pnl: -1440, duration: "1d 4h", reason: "Stop-loss", mode: "PAPER" },
  { id: "H-4403", instrument: "SBIN", strategy: "Daily Momentum", entry: 812.0, exit: 839.6, qty: 60, pnl: 1656, duration: "5h 40m", reason: "Trailing stop", mode: "PAPER" },
  { id: "H-4404", instrument: "BANKNIFTY 17NOV 50500 PE", strategy: "Index Options", entry: 198.5, exit: 232.0, qty: 30, pnl: 1005, duration: "2d 1h", reason: "Target", mode: "PAPER" },
];

export const brokers: Broker[] = [
  { id: "B-1", name: "Zerodha", connection: "CONNECTED", auth: "VALID", credential: "•••• 4821", lastConn: "Today 09:15", tokenExpiry: "Tomorrow 06:00" },
  { id: "B-2", name: "Simulated", connection: "CONNECTED", auth: "VALID", credential: "paper-mode", lastConn: "Always", tokenExpiry: "—" },
];

export const notifications: Notification[] = [
  { id: "N-1", severity: "SUCCESS", title: "Strategy started", body: "Daily Momentum instance is running in paper mode.", time: "09:16", read: false },
  { id: "N-2", severity: "WARN", title: "Broker token expiring", body: "Zerodha session token expires tomorrow 06:00. Reauthorize to avoid interruption.", time: "08:40", read: false },
  { id: "N-3", severity: "ERROR", title: "Order rejected", body: "HDFCBANK SELL rejected by broker (price band). Intent H-77124.", time: "10:20", read: false },
  { id: "N-4", severity: "INFO", title: "Subscription renewed", body: "Index Options access renewed until 31 Dec 2026.", time: "Yesterday", read: true },
  { id: "N-5", severity: "SUCCESS", title: "Risk check passed", body: "Pre-trade risk gate approved 34 intents today.", time: "Yesterday", read: true },
];

export const plans: Plan[] = [
  { id: "P-1", name: "Daily Momentum — Pro", price: "₹ 1,499 / mo", strategies: ["Daily Momentum"], status: "ACTIVE", start: "01 Nov 2026", expiry: "31 Dec 2026", renewal: "Auto-renew ON" },
  { id: "P-2", name: "Index Options — Standard", price: "₹ 1,999 / mo", strategies: ["Index Options"], status: "ACTIVE", start: "15 Oct 2026", expiry: "14 Dec 2026", renewal: "Manual" },
  { id: "P-3", name: "Swing Breakout — Beta", price: "₹ 999 / mo", strategies: ["Swing Breakout"], status: "NONE", start: "—", expiry: "—", renewal: "—" },
];

export const adminUsers: AdminUser[] = [
  { id: "U-1", name: "Aarav Mehta", email: "aarav@example.com", role: "User", status: "ACTIVE", subs: 2 },
  { id: "U-2", name: "Priya Nair", email: "priya@example.com", role: "User", status: "ACTIVE", subs: 1 },
  { id: "U-3", name: "Rohan Das", email: "rohan@example.com", role: "Administrator", status: "ACTIVE", subs: 2 },
  { id: "U-4", name: "Meera Iyer", email: "meera@example.com", role: "User", status: "SUSPENDED", subs: 0 },
  { id: "U-5", name: "Dev Kapoor", email: "dev@example.com", role: "Super Administrator", status: "ACTIVE", subs: 2 },
];

export const auditEvents: AuditEvent[] = [
  { id: "A-1", actor: "rohan@example.com", action: "strategy.activate", target: "Daily Momentum / instance-1", ip: "10.0.0.4", time: "09:16:02", severity: "INFO" },
  { id: "A-2", actor: "meera@example.com", action: "auth.login_failed", target: "account", ip: "203.0.113.9", time: "08:51:44", severity: "WARN" },
  { id: "A-3", actor: "dev@example.com", action: "subscription.revoke", target: "user U-4", ip: "10.0.0.2", time: "08:30:12", severity: "HIGH" },
  { id: "A-4", actor: "rohan@example.com", action: "broker.reconnect", target: "Zerodha B-1", ip: "10.0.0.4", time: "09:14:55", severity: "INFO" },
  { id: "A-5", actor: "dev@example.com", action: "live.authz.denied", target: "instance-1", ip: "10.0.0.2", time: "09:20:03", severity: "HIGH" },
];

export const workers: Worker[] = [
  { id: "W-1", instance: "daily / instance-1", strategy: "Daily Momentum", status: "RUNNING", heartbeat: "2s ago", pid: 21844, host: "local" },
  { id: "W-2", instance: "index / instance-1", strategy: "Index Options", status: "RUNNING", heartbeat: "4s ago", pid: 21845, host: "local" },
  { id: "W-3", instance: "swing / (none)", strategy: "Swing Breakout", status: "FAILED", heartbeat: "3m ago", pid: 21901, host: "local" },
];
