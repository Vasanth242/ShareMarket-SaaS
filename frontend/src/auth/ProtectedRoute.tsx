import { Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "./AuthContext";

function FullScreenLoading() {
  return (
    <div className="grid min-h-screen place-items-center bg-bg text-muted">
      <div className="flex items-center gap-2 text-sm" role="status" aria-live="polite">
        <span className="h-2 w-2 animate-pulse rounded-full bg-accent" />
        Restoring session…
      </div>
    </div>
  );
}

export function ProtectedRoute() {
  const { status } = useAuth();
  const location = useLocation();

  if (status === "loading") return <FullScreenLoading />;
  if (status === "anonymous") {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  }
  return <Outlet />;
}
