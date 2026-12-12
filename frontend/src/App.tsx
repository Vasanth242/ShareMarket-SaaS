import { Routes, Route, Navigate } from "react-router-dom";
import { AppShell } from "./layouts/AppShell";
import { ProtectedRoute } from "./auth/ProtectedRoute";
import { RequirePermission } from "./auth/RequirePermission";
import { DashboardPage } from "./features/dashboard/DashboardPage";
import { LoginPage } from "./features/auth/LoginPage";
import { RegisterPage } from "./features/auth/RegisterPage";
import { ProfilePage } from "./features/profile/ProfilePage";
import { SecurityPage } from "./features/security/SecurityPage";
import { SubscriptionsPage } from "./features/subscriptions/SubscriptionsPage";
import { StrategiesPage } from "./features/strategies/StrategiesPage";
import { BrokersPage } from "./features/brokers/BrokersPage";
import { StrategyInstancesPage } from "./features/instances/StrategyInstancesPage";
import { PaperOrdersPage } from "./features/execution/PaperOrdersPage";
import { ActiveTradesPage } from "./features/portfolio/ActiveTradesPage";
import { TradeHistoryPage } from "./features/portfolio/TradeHistoryPage";
import { NotificationsPage } from "./features/notifications/NotificationsPage";
import { AuditAdminPage } from "./features/audit/AuditAdminPage";
import { AdminPlansPage } from "./features/admin/AdminPlansPage";
import { AdminSubscriptionsPage } from "./features/admin/AdminSubscriptionsPage";
import { StLivePage } from "./features/live/StLivePage";
import { StMonitorPage } from "./features/live/StMonitorPage";
import { IndexPaperPage } from "./features/live/IndexPaperPage";
import { IndexPaperMonitorPage } from "./features/live/IndexPaperMonitorPage";
import { PlannedPage } from "./features/common/PlannedPage";

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route element={<ProtectedRoute />}>
        <Route element={<AppShell />}>
          <Route path="/" element={<DashboardPage />} />

          <Route path="/strategies" element={<StrategiesPage />} />
          <Route path="/instances" element={<StrategyInstancesPage />} />
          <Route path="/live/st" element={<StLivePage />} />
          <Route
            path="/live/st-monitor"
            element={
              <RequirePermission permission="integration.view">
                <StMonitorPage />
              </RequirePermission>
            }
          />
          <Route path="/live/index" element={<IndexPaperPage />} />
          <Route
            path="/live/index-monitor"
            element={
              <RequirePermission permission="strategies.view">
                <IndexPaperMonitorPage />
              </RequirePermission>
            }
          />

          <Route path="/trades" element={<ActiveTradesPage />} />
          <Route path="/paper-orders" element={<PaperOrdersPage />} />
          <Route path="/history" element={<TradeHistoryPage />} />

          <Route
            path="/orders"
            element={
              <PlannedPage
                title="Live Orders"
                description="Broker order history is not exposed by this platform yet. Paper order execution is available today."
                alternative={{ label: "View paper orders", to: "/paper-orders" }}
              />
            }
          />

          <Route path="/brokers" element={<BrokersPage />} />
          <Route path="/subscriptions" element={<SubscriptionsPage />} />
          <Route path="/notifications" element={<NotificationsPage />} />
          <Route path="/profile" element={<ProfilePage />} />
          <Route path="/security" element={<SecurityPage />} />

          <Route
            path="/admin/plans"
            element={
              <RequirePermission permission="admin.plans.manage">
                <AdminPlansPage />
              </RequirePermission>
            }
          />
          <Route
            path="/admin/subscriptions"
            element={
              <RequirePermission permission="admin.subscriptions.manage">
                <AdminSubscriptionsPage />
              </RequirePermission>
            }
          />
          <Route
            path="/admin/audit"
            element={
              <RequirePermission permission="admin.audit.view">
                <AuditAdminPage />
              </RequirePermission>
            }
          />
          <Route
            path="/admin/users"
            element={
              <PlannedPage
                title="User Management"
                description="User administration is implemented in the backend API but has no page yet."
              />
            }
          />
          <Route
            path="/admin/roles"
            element={
              <PlannedPage
                title="Roles & Permissions"
                description="Role management exists in the backend; the management screen is not built yet."
              />
            }
          />
          <Route
            path="/admin/monitoring"
            element={
              <PlannedPage
                title="System Monitoring"
                description="Service health is summarised on the dashboard. A dedicated monitoring view is not built yet."
              />
            }
          />
          <Route
            path="/admin/settings"
            element={
              <PlannedPage
                title="Platform Settings"
                description="Platform-level settings have no management screen yet."
              />
            }
          />
          <Route
            path="/configurations"
            element={
              <PlannedPage
                title="Profiles & Configurations"
                description="Strategy configuration is handled per instance. Open an instance to edit its configuration."
                alternative={{ label: "Open instances", to: "/instances" }}
              />
            }
          />

          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Route>
    </Routes>
  );
}
