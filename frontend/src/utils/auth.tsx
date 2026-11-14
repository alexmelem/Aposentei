import React, { createContext, useContext, useEffect, useState, useCallback } from "react";
import { api, clearToken, getToken, saveToken } from "./api";

export type AuthUser = {
  user_id: string;
  email: string;
  name: string;
  picture?: string | null;
  provider?: string;
};

type Ctx = {
  user: AuthUser | null;
  loading: boolean;
  signIn: (token: string, user: AuthUser) => Promise<void>;
  signOut: () => Promise<void>;
  refresh: () => Promise<void>;
};

const AuthCtx = createContext<Ctx>({
  user: null, loading: true,
  signIn: async () => {}, signOut: async () => {}, refresh: async () => {},
});

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<AuthUser | null>(null);
  const [loading, setLoading] = useState(true);

  const refresh = useCallback(async () => {
    const token = await getToken();
    if (!token) { setUser(null); setLoading(false); return; }
    try {
      const u = await api<AuthUser>("/auth/me");
      setUser(u);
    } catch {
      await clearToken();
      setUser(null);
    } finally { setLoading(false); }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const signIn = async (token: string, u: AuthUser) => {
    await saveToken(token);
    setUser(u);
  };

  const signOut = async () => {
    try { await api("/auth/logout", { method: "POST" }); } catch {}
    await clearToken();
    setUser(null);
  };

  return <AuthCtx.Provider value={{ user, loading, signIn, signOut, refresh }}>{children}</AuthCtx.Provider>;
}

export function useAuth() { return useContext(AuthCtx); }
