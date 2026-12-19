import { apiFetch } from "../api/client";

export interface AdminUser {
  id: number;
  email: string;
  username: string;
  is_active: boolean;
  is_superuser: boolean;
  display_name: string;
  roles: string[];
  date_joined: string;
}

export interface Role {
  id: number;
  slug: string;
  name: string;
  description: string;
  is_system: boolean;
  permissions: string[];
}

export interface Permission {
  id: number;
  codename: string;
  name: string;
  description: string;
  is_system: boolean;
}

export function listAdminUsers(): Promise<AdminUser[]> {
  return apiFetch<AdminUser[]>("/api/v1/admin/users/");
}

export function updateAdminUser(
  id: number,
  payload: Partial<Pick<AdminUser, "is_active" | "roles">>,
): Promise<AdminUser> {
  return apiFetch<AdminUser>(`/api/v1/admin/users/${id}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}

export function listRoles(): Promise<Role[]> {
  return apiFetch<Role[]>("/api/v1/admin/roles/");
}

export function listPermissions(): Promise<Permission[]> {
  return apiFetch<Permission[]>("/api/v1/admin/permissions/");
}

export function updateRole(
  id: number,
  payload: { name?: string; description?: string; permissions?: string[] },
): Promise<Role> {
  return apiFetch<Role>(`/api/v1/admin/roles/${id}/`, {
    method: "PATCH",
    body: JSON.stringify(payload),
  });
}
