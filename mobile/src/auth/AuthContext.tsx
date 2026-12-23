import React, { createContext, useContext, useEffect, useMemo, useState } from "react";
import * as SecureStore from "expo-secure-store";
import { apiRequest, setAuthToken } from "../api/client";

type User = { id: string; username: string; email: string; display_name: string; avatar_url?: string | null };

type AuthState = {
  user: User | null;
  token: string | null;
  loading: boolean;
  login: (username: string, password: string) => Promise<void>;
  register: (payload: { email: string; username: string; password: string; display_name: string }) => Promise<void>;
  logout: () => Promise<void>;
};

const TOKEN_KEY = "auth_token";
const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    (async () => {
      try {
        const saved = await SecureStore.getItemAsync(TOKEN_KEY);
        if (saved) {
          setAuthToken(saved);
          setToken(saved);
          const me = await apiRequest<{ user: User }>("/auth/me", { token: saved });
          setUser(me.user);
        }
      } catch {
        await SecureStore.deleteItemAsync(TOKEN_KEY);
        setAuthToken(null);
        setToken(null);
        setUser(null);
      } finally {
        setLoading(false);
      }
    })();
  }, []);

  async function applyAuth(nextToken: string, nextUser: User) {
    await SecureStore.setItemAsync(TOKEN_KEY, nextToken);
    setAuthToken(nextToken);
    setToken(nextToken);
    setUser(nextUser);
  }

  async function login(username: string, password: string) {
    const r = await apiRequest<{ access_token: string; user: User }>("/auth/login", {
      method: "POST",
      body: { username, password, remember_me: true },
    });
    await applyAuth(r.access_token, r.user);
  }

  async function register(payload: { email: string; username: string; password: string; display_name: string }) {
    const r = await apiRequest<{ access_token: string; user: User }>("/auth/register", {
      method: "POST",
      body: payload,
    });
    await applyAuth(r.access_token, r.user);
  }

  async function logout() {
    try { await apiRequest("/auth/logout", { method: "POST" }); } catch { /* local logout is enough for MVP */ }
    await SecureStore.deleteItemAsync(TOKEN_KEY);
    setAuthToken(null);
    setToken(null);
    setUser(null);
  }

  const value = useMemo(() => ({ user, token, loading, login, register, logout }), [user, token, loading]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
