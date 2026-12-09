import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { refreshSession } from "../api/client";
import { setAccessToken } from "./tokenStore";
import {
  fetchMe,
  loginRequest,
  logoutRequest,
  registerRequest,
  type CurrentUser,
} from "../services/auth";

type AuthStatus = "loading" | "authenticated" | "anonymous";

interface AuthContextValue {
  user: CurrentUser | null;
  status: AuthStatus;
  login: (email: string, password: string) => Promise<void>;
  register: (email: string, password: string, fullName: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshUser: () => Promise<void>;
  hasPermission: (permission: string) => boolean;
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<CurrentUser | null>(null);
  const [status, setStatus] = useState<AuthStatus>("loading");

  // Session recovery on load: exchange the refresh cookie for an access token.
  useEffect(() => {
    let active = true;
    (async () => {
      const token = await refreshSession();
      if (!active) return;
      if (!token) {
        setUser(null);
        setStatus("anonymous");
        return;
      }
      try {
        const me = await fetchMe();
        if (!active) return;
        setUser(me);
        setStatus("authenticated");
      } catch {
        setAccessToken(null);
        if (!active) return;
        setUser(null);
        setStatus("anonymous");
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  // Global 401 after a failed refresh.
  useEffect(() => {
    const onExpired = () => {
      setUser(null);
      setStatus("anonymous");
    };
    window.addEventListener("auth:expired", onExpired);
    return () => window.removeEventListener("auth:expired", onExpired);
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const result = await loginRequest(email, password);
    setAccessToken(result.access);
    setUser(result.user);
    setStatus("authenticated");
  }, []);

  const register = useCallback(
    async (email: string, password: string, fullName: string) => {
      await registerRequest(email, password, fullName);
      const result = await loginRequest(email, password);
      setAccessToken(result.access);
      setUser(result.user);
      setStatus("authenticated");
    },
    []
  );

  const logout = useCallback(async () => {
    await logoutRequest();
    setAccessToken(null);
    setUser(null);
    setStatus("anonymous");
  }, []);

  const refreshUser = useCallback(async () => {
    try {
      const me = await fetchMe();
      setUser(me);
    } catch {
      /* handled by global auth event */
    }
  }, []);

  const hasPermission = useCallback(
    (permission: string) =>
      !!user && (user.is_superuser || user.permissions.includes(permission)),
    [user]
  );

  const value = useMemo<AuthContextValue>(
    () => ({ user, status, login, register, logout, refreshUser, hasPermission }),
    [user, status, login, register, logout, refreshUser, hasPermission]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within an AuthProvider");
  return ctx;
}
