import { ApiError } from "./errors";
import { getAccessToken, setAccessToken } from "../auth/tokenStore";
import { getCsrfToken } from "../auth/csrf";

const BASE_URL = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");
const DEFAULT_TIMEOUT_MS = 15_000;
const AUTH_EXPIRED_EVENT = "auth:expired";

export interface ApiFetchOptions extends RequestInit {
  /** Attach the bearer token / handle refresh. Default true. */
  auth?: boolean;
  /** Internal: retry once after a successful silent refresh. */
  retryOnUnauthorized?: boolean;
}

interface ErrorEnvelope {
  error?: {
    code?: number;
    message?: string;
    details?: unknown;
    request_id?: string;
  };
}

function toApiError(response: Response, payload: unknown): ApiError {
  const envelope = (payload ?? {}) as ErrorEnvelope;
  const err = envelope.error ?? {};
  return new ApiError({
    status: response.status,
    code: err.code ?? response.status,
    message: err.message ?? `Request failed (${response.status})`,
    details: err.details,
    requestId: err.request_id ?? response.headers.get("X-Request-ID") ?? undefined,
  });
}

async function ensureCsrfCookie(): Promise<void> {
  if (getCsrfToken()) return;
  try {
    await fetch(`${BASE_URL}/api/v1/auth/csrf/`, { credentials: "include" });
  } catch {
    /* ignore; refresh will fail cleanly if CSRF is unavailable */
  }
}

let refreshPromise: Promise<string | null> | null = null;

async function performRefresh(): Promise<string | null> {
  await ensureCsrfCookie();
  try {
    const response = await fetch(`${BASE_URL}/api/v1/auth/refresh/`, {
      method: "POST",
      credentials: "include",
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
        "X-CSRFToken": getCsrfToken(),
      },
      body: "{}",
    });
    if (!response.ok) return null;
    const data = (await response.json()) as { access?: string };
    if (!data.access) return null;
    setAccessToken(data.access);
    return data.access;
  } catch {
    return null;
  }
}

/** Attempt a silent refresh using the httpOnly cookie. Deduplicated. */
export function refreshSession(): Promise<string | null> {
  if (!refreshPromise) {
    refreshPromise = performRefresh().finally(() => {
      refreshPromise = null;
    });
  }
  return refreshPromise;
}

/**
 * Single API entry point. Centralizes base URL, timeouts, JSON parsing, bearer
 * auth, CSRF headers and silent-refresh-on-401. Normalizes errors to ApiError.
 */
export async function apiFetch<T>(path: string, options: ApiFetchOptions = {}): Promise<T> {
  const { auth = true, retryOnUnauthorized = true, ...init } = options;
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), DEFAULT_TIMEOUT_MS);

  try {
    const headers: Record<string, string> = {
      Accept: "application/json",
      ...(init.body ? { "Content-Type": "application/json" } : {}),
      ...(init.headers as Record<string, string> | undefined),
    };

    const token = getAccessToken();
    if (auth && token) headers["Authorization"] = `Bearer ${token}`;

    const method = (init.method ?? "GET").toUpperCase();
    if (!["GET", "HEAD", "OPTIONS"].includes(method)) {
      const csrf = getCsrfToken();
      if (csrf && !headers["X-CSRFToken"]) headers["X-CSRFToken"] = csrf;
    }

    const response = await fetch(`${BASE_URL}${path}`, {
      ...init,
      headers,
      credentials: "include",
      signal: controller.signal,
    });

    const contentType = response.headers.get("content-type") ?? "";
    const payload: unknown = contentType.includes("application/json")
      ? await response.json()
      : null;

    if (response.status === 401 && auth && retryOnUnauthorized) {
      const refreshed = await refreshSession();
      if (refreshed) {
        return apiFetch<T>(path, { auth, retryOnUnauthorized: false, ...init });
      }
      setAccessToken(null);
      window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
    }

    if (!response.ok) {
      throw toApiError(response, payload);
    }

    return payload as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ApiError({ status: 0, code: 0, message: "Request timed out." });
    }
    throw new ApiError({
      status: 0,
      code: 0,
      message: error instanceof Error ? error.message : "Network error.",
    });
  } finally {
    window.clearTimeout(timer);
  }
}
