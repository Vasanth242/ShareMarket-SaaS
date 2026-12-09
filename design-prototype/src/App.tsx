import { Routes, Route } from "react-router-dom";
import { AppShell } from "./layouts/AppShell";
import { Dashboard } from "./pages/Dashboard";
import { Strategies } from "./pages/Strategies";
import { StrategyDetail } from "./pages/StrategyDetail";
import { Trades } from "./pages/Trades";
import { Orders } from "./pages/Orders";
import { History } from "./pages/History";
import { Brokers } from "./pages/Brokers";
import { Configurations } from "./pages/Configurations";
import { Subscriptions } from "./pages/Subscriptions";
import { Notifications } from "./pages/Notifications";
import { Security } from "./pages/Security";
import { Profile } from "./pages/Profile";
import {
  AdminUsers,
  AdminRoles,
  AdminStrategies,
  AdminSubscriptions,
  AdminAudit,
  AdminMonitoring,
  AdminSettings,
} from "./pages/Admin";

export function App() {
  return (
    <Routes>
      <Route element={<AppShell />}>
        <Route path="/" element={<Dashboard />} />
        <Route path="/strategies" element={<Strategies />} />
        <Route path="/strategies/:id" element={<StrategyDetail />} />
        <Route path="/trades" element={<Trades />} />
        <Route path="/orders" element={<Orders />} />
        <Route path="/history" element={<History />} />
        <Route path="/brokers" element={<Brokers />} />
        <Route path="/configurations" element={<Configurations />} />
        <Route path="/subscriptions" element={<Subscriptions />} />
        <Route path="/notifications" element={<Notifications />} />
        <Route path="/security" element={<Security />} />
        <Route path="/profile" element={<Profile />} />
        <Route path="/admin/users" element={<AdminUsers />} />
        <Route path="/admin/roles" element={<AdminRoles />} />
        <Route path="/admin/strategies" element={<AdminStrategies />} />
        <Route path="/admin/subscriptions" element={<AdminSubscriptions />} />
        <Route path="/admin/audit" element={<AdminAudit />} />
        <Route path="/admin/monitoring" element={<AdminMonitoring />} />
        <Route path="/admin/settings" element={<AdminSettings />} />
        <Route path="*" element={<Dashboard />} />
      </Route>
    </Routes>
  );
}
