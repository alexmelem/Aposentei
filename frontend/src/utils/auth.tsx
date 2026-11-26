import { trackSignUp } from "@/src/utils/analytics";
import React, { createContext, useContext, useEffect, useState, useCallback } from "react";
import { Platform } from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import * as Linking from "expo-linking";
import { api, clearToken, getToken, saveToken, setActAs } from "./api";
import { getSource } from "./source";

const sentIds = new Set<string>();
const USER_KEY = "inss_facil_user";

export type AuthUser = {
  user_id: string;
  email: string;
  name: string;
  picture?: string | null;
  provider?: string;
  role?: "user" | "admin" | "doctor" | "lawyer";
  cpf?: string | null;
  phone?: string | null;
  real_role?: "admin" | "doctor" | "lawyer" | null;
  acting_as?: string | null;
};

type Ctx = {
  user: AuthUser | null;
  loading: boolean;
  signIn: (token: string, user: AuthUser) => Promise<void>;
  signOut: () => Promise<void>;
  refresh: () => Promise<void>;
  setUser?: (u: AuthUser) => void;
  exchangeGoogle: (url: string | null) => Promise<boolean>;
};

const AuthCtx = createContext<Ctx>({
  user: null, loading: true,
  signIn: async () => {}, signOut: async () => {}, refresh: async () => {}, exchangeGoogle: async () => false,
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
      AsyncStorage.setItem(USER_KEY, JSON.stringify(u)).catch(() => {});
    } catch (e: any) {
      // Só sai da conta se o servidor disser que a sessão não vale mais (401); falha de internet usa os dados guardados.
      if (/401|invalid_token|missing_token|expired|revoked|user_not_found/i.test(String(e?.message || ""))) { await clearToken(); AsyncStorage.removeItem(USER_KEY).catch(() => {}); setUser(null); }
      else { const c = await AsyncStorage.getItem(USER_KEY).catch(() => null); if (c) setUser(JSON.parse(c)); }
    } finally { setLoading(false); }
  }, []);

  const signIn = useCallback(async (token: string, u: AuthUser) => {
    await saveToken(token);
    await setActAs(null);  // novo login: equipe, médico ou advogado escolhem o perfil de novo
    AsyncStorage.setItem(USER_KEY, JSON.stringify(u)).catch(() => {});
    setUser(u);
  }, []);

  // Login Google (Emergent): troca o session_id da volta do login por um token, uma única vez.
  const exchangeGoogle = useCallback(async (url: string | null) => {
    const m = (url || "").match(/[?#&]session_id=([^&#]+)/);
    if (!m || sentIds.has(m[1])) return false;
    sentIds.add(m[1]);
    try {
      const res = await api<{ session_token: string; user: AuthUser }>("/auth/session", {
        method: "POST", body: JSON.stringify({ session_id: decodeURIComponent(m[1]), source: await getSource() }),
      });
      await signIn(res.session_token, res.user);
      trackSignUp("google", res.user as any);
      setLoading(false);
      return true;
    } catch { return false; }
  }, [signIn]);

  useEffect(() => {
    let sub: { remove: () => void } | null = null;
    (async () => {
      if (Platform.OS === "web") {
        const href = window.location.href;
        if (/[?#&]session_id=/.test(href) && (await exchangeGoogle(href))) {
          const u = new URL(href);
          u.searchParams.delete("session_id");
          const h = new URLSearchParams(u.hash.replace(/^#/, ""));
          h.delete("session_id");
          u.hash = h.toString();
          window.history.replaceState(window.history.state, "", u.toString());
          return;
        }
      } else {
        sub = Linking.addEventListener("url", ({ url }) => { exchangeGoogle(url); });
        if (await exchangeGoogle(await Linking.getInitialURL())) return;
      }
      refresh();
    })();
    return () => sub?.remove();
  }, [refresh, exchangeGoogle]);

  const signOut = async () => {
    try { await api("/auth/logout", { method: "POST" }); } catch {}
    await clearToken();
    await setActAs(null);
    AsyncStorage.removeItem(USER_KEY).catch(() => {});
    setUser(null);
  };

  return <AuthCtx.Provider value={{ user, loading, signIn, signOut, refresh, setUser, exchangeGoogle }}>{children}</AuthCtx.Provider>;
}

export function useAuth() { return useContext(AuthCtx); }
