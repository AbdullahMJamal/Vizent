"use client";

import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { apiPost } from "@/lib/api";

export type User = {
  email: string;
  name: string;
  role: string;
  store_id?: string;
  store_name?: string | null;
  workspace?: "demo" | "store" | string;
  city?: string | null;
  id?: string;
};

type AuthCtx = {
  user: User | null;
  ready: boolean;
  sessionError: string | null;
  login: (email: string, password: string, remember: boolean) => Promise<void>;
  enterDemo: () => Promise<void>;
  logout: () => Promise<void>;
};

const Ctx = createContext<AuthCtx | null>(null);

const TOKEN_KEY = "vizent_token";
const REMEMBER_EMAIL_KEY = "vizent_remember_email";

export function getToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY);
}

function persistToken(token: string, remember: boolean, email?: string) {
  localStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(TOKEN_KEY);
  if (remember) {
    localStorage.setItem(TOKEN_KEY, token);
    if (email) localStorage.setItem(REMEMBER_EMAIL_KEY, email);
  } else {
    sessionStorage.setItem(TOKEN_KEY, token);
  }
}

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [ready, setReady] = useState(false);
  const [sessionError, setSessionError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    const token = getToken();
    if (!token) {
      setUser(null);
      setSessionError(null);
      setReady(true);
      return;
    }
    try {
      const res = await fetch("/backend/api/auth/me", {
        headers: { Authorization: `Bearer ${token}` },
        cache: "no-store",
        signal: AbortSignal.timeout(12000),
      });
      if (res.status === 401) {
        localStorage.removeItem(TOKEN_KEY);
        sessionStorage.removeItem(TOKEN_KEY);
        setUser(null);
        setSessionError(null);
        return;
      }
      if (!res.ok) {
        setSessionError("Could not confirm session — check your connection");
        return;
      }
      const data = (await res.json()) as { user: User };
      setUser(data.user);
      setSessionError(null);
    } catch {
      // Network / timeout — keep token, do not pretend logged out
      setSessionError("Could not confirm session — check your connection");
    } finally {
      setReady(true);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  const login = useCallback(async (email: string, password: string, remember: boolean) => {
    const res = await apiPost<{ token: string; user: User }>("/api/auth/login", {
      email,
      password,
      remember,
    });
    persistToken(res.token, remember, email);
    setUser(res.user);
    setSessionError(null);
  }, []);

  const enterDemo = useCallback(async () => {
    const res = await apiPost<{ token: string; user: User }>("/api/auth/demo", { remember: false });
    persistToken(res.token, false);
    setUser(res.user);
    setSessionError(null);
  }, []);

  const logout = useCallback(async () => {
    const token = getToken();
    try {
      if (token) {
        await fetch("/backend/api/auth/logout", {
          method: "POST",
          headers: { Authorization: `Bearer ${token}` },
        });
      }
    } catch {
      /* ignore */
    }
    localStorage.removeItem(TOKEN_KEY);
    sessionStorage.removeItem(TOKEN_KEY);
    setUser(null);
    setSessionError(null);
  }, []);

  const value = useMemo(
    () => ({ user, ready, sessionError, login, enterDemo, logout }),
    [user, ready, sessionError, login, enterDemo, logout]
  );
  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}

export function useAuth() {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useAuth outside provider");
  return ctx;
}

export function rememberedEmail(): string {
  if (typeof window === "undefined") return "";
  return localStorage.getItem(REMEMBER_EMAIL_KEY) || "";
}
