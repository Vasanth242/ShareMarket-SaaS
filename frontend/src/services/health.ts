import { apiFetch } from "../api/client";

export interface HealthCheck {
  status: string;
}

export interface HealthResponse {
  status: string;
  service?: string;
  version?: string;
  check?: string;
  time?: string;
  checks?: Record<string, HealthCheck>;
}

export interface ApiRootResponse {
  name: string;
  platform_version: string;
  api_version: string;
  status: string;
}

export function getLiveness(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/health/live/");
}

export function getReadiness(): Promise<HealthResponse> {
  return apiFetch<HealthResponse>("/health/ready/");
}

export function getApiRoot(): Promise<ApiRootResponse> {
  return apiFetch<ApiRootResponse>("/api/v1/");
}
