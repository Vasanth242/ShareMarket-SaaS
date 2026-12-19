import { useCallback, useState } from "react";
import {
  Badge,
  Banner,
  Button,
  EmptyState,
  ErrorState,
  LoadingRows,
  PageHeader,
  Panel,
  Table,
  Td,
  TextInput,
  Th,
  useToast,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { toUserMessage } from "../../api/errors";
import { listAdminUsers, updateAdminUser } from "../../services/admin";
export function AdminUsersPage() {
  const users = useAsync(useCallback(() => listAdminUsers(), []));
  const toast = useToast();
  const [rolesDraft, setRolesDraft] = useState<Record<number, string>>({});

  async function saveRoles(id: number, current: string[]) {
    const raw = rolesDraft[id] ?? current.join(", ");
    try {
      await updateAdminUser(id, {
        roles: raw.split(",").map((value) => value.trim()).filter(Boolean),
      });
      toast.success("Roles updated.");
      await users.reload();
    } catch (caught) {
      toast.error(toUserMessage(caught));
    }
  }

  async function toggleActive(id: number, active: boolean) {
    try {
      await updateAdminUser(id, { is_active: active });
      toast.success(`User ${active ? "activated" : "deactivated"}.`);
      await users.reload();
    } catch (caught) {
      toast.error(toUserMessage(caught));
    }
  }

  return (
    <div>
      <PageHeader
        title="User Management"
        subtitle="Activate accounts and assign roles. Changes are enforced by the backend RBAC service."
        meta={<Badge tone="neutral" dot={false}>{users.data?.length ?? 0} users</Badge>}
      />
      {users.error ? <ErrorState error={users.error} onRetry={users.reload} /> : null}
      <Panel title="Accounts" subtitle="Role assignment is audited by the backend.">
        {users.loading ? (
          <LoadingRows rows={7} />
        ) : !users.data?.length ? (
          <EmptyState title="No users" hint="No accounts have been created." />
        ) : (
          <Table caption="Users">
            <thead>
              <tr>
                <Th>User</Th>
                <Th>Status</Th>
                <Th>Roles</Th>
                <Th>Actions</Th>
              </tr>
            </thead>
            <tbody>
              {users.data.map((user) => (
                <tr key={user.id}>
                  <Td>
                    <div className="font-medium text-text">{user.email}</div>
                    <div className="text-xs text-subtle">{user.display_name || user.username}</div>
                  </Td>
                  <Td>{user.is_active ? "Active" : "Inactive"}{user.is_superuser ? " · superuser" : ""}</Td>
                  <Td>
                    <TextInput
                      aria-label={`Roles for ${user.email}`}
                      value={rolesDraft[user.id] ?? user.roles.join(", ")}
                      onChange={(event) =>
                        setRolesDraft((current) => ({ ...current, [user.id]: event.target.value }))
                      }
                    />
                    <Button size="sm" variant="secondary" onClick={() => void saveRoles(user.id, user.roles)}>
                      Save roles
                    </Button>
                  </Td>
                  <Td>
                    <Button
                      size="sm"
                      variant={user.is_active ? "danger" : "secondary"}
                      onClick={() => void toggleActive(user.id, !user.is_active)}
                    >
                      {user.is_active ? "Deactivate" : "Activate"}
                    </Button>
                  </Td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </Panel>
    </div>
  );
}
