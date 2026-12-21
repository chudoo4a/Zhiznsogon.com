import React, { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { apiFetch, getToken, setToken, setUnauthorizedHandler } from "../api/client";
import type { User } from "../types";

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

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refreshMe = useCallback(async () => {
    const token = await getToken();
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
      await setToken(null);
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      void setToken(null);
      setUser(null);
    });
    void refreshMe();
    return () => setUnauthorizedHandler(null);
  }, [refreshMe]);

  const login = useCallback(async (username: string, password: string) => {
    setError(null);
    const data = await apiFetch<{ access_token: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ username, password }),
    });
    await setToken(data.access_token);
    try {
      const me = await apiFetch<{ user: User }>("/auth/me");
      setUser(me.user);
    } catch (e) {
      await setToken(null);
      throw e;
    }
  }, []);

  const register = useCallback(async (email: string, username: string, password: string, displayName: string) => {
    setError(null);
    const data = await apiFetch<{ access_token: string }>("/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, username, password, display_name: displayName }),
    });
    await setToken(data.access_token);
    try {
      const me = await apiFetch<{ user: User }>("/auth/me");
      setUser(me.user);
    } catch (e) {
      await setToken(null);
      throw e;
    }
  }, []);

  const logout = useCallback(async () => {
    try {
      await apiFetch("/auth/logout", { method: "POST" });
    } catch {
      // best-effort
    } finally {
      await setToken(null);
      setUser(null);
    }
  }, []);

  const value = useMemo(() => ({ user, loading, error, login, register, logout, refreshMe }), [user, loading, error, login, register, logout, refreshMe]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
