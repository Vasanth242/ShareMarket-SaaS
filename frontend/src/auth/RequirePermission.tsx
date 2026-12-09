import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { Button, EmptyState, PageHeader, Panel } from "../components/ui";
import { useAuth } from "./AuthContext";

/**
 * Frontend guard for routes whose API is permission-protected. The server remains
 * authoritative; this only prevents rendering admin chrome to unauthorized users.
 */
export function RequirePermission({
  permission,
  children,
}: {
  permission: string;
  children: ReactNode;
}) {
  const { hasPermission, user } = useAuth();

  if (hasPermission(permission)) return <>{children}</>;

  return (
    <div>
      <PageHeader
        title="Not available"
        subtitle="This section is restricted to administrators."
      />
      <Panel>
        <EmptyState
          title="You do not have access to this section"
          hint={
            user
              ? `Your account (${user.email}) lacks the required permission. Ask an administrator if you believe this is a mistake.`
              : "Sign in with an administrator account to continue."
          }
          action={
            <Link to="/">
              <Button variant="primary">Back to dashboard</Button>
            </Link>
          }
        />
      </Panel>
    </div>
  );
}
