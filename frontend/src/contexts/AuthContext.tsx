import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { apiFetch, getAuthToken, setAuthToken } from "../api/client";

export type User = {
  id: string;
  email: string;
  username: string;
  display_name: string;
  created_at?: string;
  home_lat?: number | null;
  home_lng?: number | null;
  avatar_url?: string | null;
  location_hidden?: boolean;
};

type AuthState = {
  user: User | null;
  loading: boolean;
  error: string | null;
  login: (username: string, password: string) => Promise<void>;
  register: (email: string, username: string, password: string, displayName: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshMe: () => Promise<void>;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refreshMe = useCallback(async () => {
    const token = getAuthToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const data = await apiFetch<{ user: User }>("/auth/me");
      setUser(data.user);
      setError(null);
    } catch {
      setAuthToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void refreshMe();
  }, [refreshMe]);

  const login = useCallback(async (username: string, password: string) => {
    setError(null);
    const data = await apiFetch<{ access_token: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    setAuthToken(data.access_token);
    try {
      const me = await apiFetch<{ user: User }>("/auth/me");
      setUser(me.user);
    } catch (e) {
      setAuthToken(null);
      throw e;
    }
  }, []);

  const register = useCallback(async (email: string, username: string, password: string, displayName: string) => {
    setError(null);
    const data = await apiFetch<{ access_token: string }>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, username, password, display_name: displayName }),
    });
    setAuthToken(data.access_token);
    try {
      const me = await apiFetch<{ user: User }>("/auth/me");
      setUser(me.user);
    } catch (e) {
      setAuthToken(null);
      throw e;
    }
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiFetch("/auth/logout", { method: "POST" });
    } catch {
      // best-effort server logout; still clear local state
    } finally {
      setAuthToken(null);
      setUser(null);
    }
  }, []);

  useEffect(() => {
    const onUnauthorized = () => {
      setAuthToken(null);
      setUser(null);
    };
    window.addEventListener("auth:unauthorized", onUnauthorized);
    return () => window.removeEventListener("auth:unauthorized", onUnauthorized);
  }, []);

  const value = useMemo(
    () => ({ user, loading, error, login, register, logout, refreshMe }),
    [user, loading, error, login, register, logout, refreshMe]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
