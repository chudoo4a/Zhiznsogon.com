import React, { createContext, useContext, useEffect, useMemo, useRef, useState } from "react";
import * as SecureStore from "expo-secure-store";
import { ApiError, apiRequest, setAuthToken, setUnauthorizedHandler } from "../api/client";
import { clearLegacyQueue, clearQueue } from "../location/queue";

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
  const userRef = useRef<User | null>(null);
  userRef.current = user;

  useEffect(() => {
    const handleUnauthorized = () => {
      const uid = userRef.current?.id;
      if (uid) {
        void clearQueue(uid).catch(() => {});
      }
      void SecureStore.deleteItemAsync(TOKEN_KEY).catch(() => {});
      setAuthToken(null);
      setToken(null);
      setUser(null);
    };
    setUnauthorizedHandler(handleUnauthorized);
    return () => setUnauthorizedHandler(null);
  }, []);

  useEffect(() => {
    (async () => {
      try {
        await clearLegacyQueue();
      } catch {
        /* ignore legacy cleanup errors */
      }

      let saved: string | null = null;
      try {
        saved = await SecureStore.getItemAsync(TOKEN_KEY);
      } catch {
        saved = null;
      }
      if (!saved) {
        setLoading(false);
        return;
      }

      setAuthToken(saved);
      try {
        const me = await apiRequest<{ user: User }>("/auth/me", { token: saved });
        setToken(saved);
        setUser(me.user);
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) {
          await SecureStore.deleteItemAsync(TOKEN_KEY).catch(() => {});
          setAuthToken(null);
        } else {
          // Network/server error: keep the stored token for the next launch, but do not
          // treat the user as logged in this session.
          setAuthToken(null);
        }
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
    const uid = userRef.current?.id;
    try {
      await apiRequest("/auth/logout", { method: "POST" });
    } catch {
      /* local logout is enough for MVP */
    }
    if (uid) {
      try {
        await clearQueue(uid);
      } catch {
        /* ignore queue cleanup failure */
      }
    }
    await SecureStore.deleteItemAsync(TOKEN_KEY).catch(() => {});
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
