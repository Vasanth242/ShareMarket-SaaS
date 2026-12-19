import { useCallback, useEffect, useState } from "react";
import {
  Badge,
  Button,
  Checkbox,
  ErrorState,
  LoadingRows,
  PageHeader,
  Panel,
  useToast,
} from "../../components/ui";
import { useAsync } from "../../hooks/useAsync";
import { toUserMessage } from "../../api/errors";
import { listPermissions, listRoles, updateRole } from "../../services/admin";

export function AdminRolesPage() {
  const roles = useAsync(useCallback(() => listRoles(), []));
  const permissions = useAsync(useCallback(() => listPermissions(), []));
  const toast = useToast();
  const [selected, setSelected] = useState<Record<number, string[]>>({});

  useEffect(() => {
    if (!roles.data) return;
    setSelected(Object.fromEntries(roles.data.map((role) => [role.id, role.permissions])));
  }, [roles.data]);

  async function save(id: number) {
    try {
      await updateRole(id, { permissions: selected[id] ?? [] });
      toast.success("Role permissions updated.");
      await roles.reload();
    } catch (caught) {
      toast.error(toUserMessage(caught));
    }
  }

  const permissionRows = permissions.data ?? [];

  return (
    <div>
      <PageHeader
        title="Roles & Permissions"
        subtitle="Server-side role matrix. System roles remain protected by the backend."
        meta={<Badge tone="neutral" dot={false}>{roles.data?.length ?? 0} roles</Badge>}
      />
      {roles.error ? <ErrorState error={roles.error} onRetry={roles.reload} /> : null}
      {permissions.error ? <ErrorState error={permissions.error} onRetry={permissions.reload} /> : null}
      <Panel title="Role matrix" subtitle="Toggle a permission and save the role.">
        {roles.loading || permissions.loading ? (
          <LoadingRows rows={6} />
        ) : (
          <div className="space-y-6">
            {(roles.data ?? []).map((role) => (
              <div key={role.id} className="rounded-lg border border-border p-4">
                <div className="mb-3 flex items-center justify-between gap-3">
                  <div>
                    <div className="font-medium text-text">{role.name}</div>
                    <div className="text-xs text-subtle">{role.slug}{role.is_system ? " · system" : ""}</div>
                  </div>
                  <Button size="sm" variant="secondary" onClick={() => void save(role.id)}>
                    Save
                  </Button>
                </div>
                <div className="grid gap-2 md:grid-cols-2">
                  {permissionRows.map((permission) => (
                    <Checkbox
                      key={permission.codename}
                      label={permission.name}
                      description={permission.codename}
                      checked={(selected[role.id] ?? []).includes(permission.codename)}
                      onChange={(checked) =>
                        setSelected((current) => {
                          const values = new Set(current[role.id] ?? []);
                          if (checked) values.add(permission.codename);
                          else values.delete(permission.codename);
                          return { ...current, [role.id]: Array.from(values) };
                        })
                      }
                    />
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
