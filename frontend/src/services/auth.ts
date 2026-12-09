import { apiFetch } from "../api/client";

export interface CurrentUser {
  id: number;
  email: string;
  username: string;
  is_active: boolean;
  is_superuser: boolean;
  display_name: string;
  timezone: string;
  roles: string[];
  permissions: string[];
  date_joined: string;
}

export interface LoginResponse {
  access: string;
  user: CurrentUser;
}

export interface Profile {
  email: string;
  display_name: string;
  timezone: string;
  updated_at: string;
}

export function loginRequest(email: string, password: string): Promise<LoginResponse> {
  return apiFetch<LoginResponse>("/api/v1/auth/login/", {
    method: "POST",
    auth: false,
    body: JSON.stringify({ email, password }),
  });
}

export function registerRequest(
  email: string,
  password: string,
  fullName: string
): Promise<CurrentUser> {
  return apiFetch<CurrentUser>("/api/v1/auth/register/", {
    method: "POST",
    auth: false,
    body: JSON.stringify({ email, password, full_name: fullName }),
  });
}

export async function logoutRequest(): Promise<void> {
  try {
    await apiFetch("/api/v1/auth/logout/", { method: "POST", body: "{}" });
  } catch {
    // Logout must clear local state even if the server call fails.
  }
}

export function fetchMe(): Promise<CurrentUser> {
  return apiFetch<CurrentUser>("/api/v1/auth/me/");
}

export function fetchProfile(): Promise<Profile> {
  return apiFetch<Profile>("/api/v1/profile/");
}

export function updateProfile(
  data: Partial<Pick<Profile, "display_name" | "timezone">>
): Promise<Profile> {
  return apiFetch<Profile>("/api/v1/profile/", {
    method: "PATCH",
    body: JSON.stringify(data),
  });
}

export function changePassword(
  currentPassword: string,
  newPassword: string
): Promise<{ status: string }> {
  return apiFetch<{ status: string }>("/api/v1/profile/password/", {
    method: "POST",
    body: JSON.stringify({
      current_password: currentPassword,
      new_password: newPassword,
    }),
  });
}
