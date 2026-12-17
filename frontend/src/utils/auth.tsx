import { sessaoInicio } from "@/src/components/home/EscolhaInicio";
import React, { createContext, useContext, useEffect, useState, useCallback } from "react";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { api, clearToken, getToken, saveToken, setActAs } from "./api";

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
      AsyncStorage.setItem(USER_KEY, JSON.stringify(u)).catch(() => {});
    } catch (e: any) {
      // Só sai da conta se o servidor disser que a sessão não vale mais (401); falha de internet usa os dados guardados.
      if (/401|invalid_token|missing_token|expired|revoked|user_not_found|conta_bloqueada/i.test(String(e?.message || ""))) { await clearToken(); AsyncStorage.removeItem(USER_KEY).catch(() => {}); setUser(null); }
      else { const c = await AsyncStorage.getItem(USER_KEY).catch(() => null); if (c) setUser(JSON.parse(c)); }
    } finally { setLoading(false); }
  }, []);

  const signIn = useCallback(async (token: string, u: AuthUser) => {
    await saveToken(token);
    await setActAs(null);  // novo login: equipe, médico ou advogado escolhem o perfil de novo
    if ((u as any)?.perfil_inicial) await AsyncStorage.removeItem("perfil_visitante").catch(() => {});  // conta já tem perfil: a escolha do visitante não vale para a próxima conta
    AsyncStorage.setItem(USER_KEY, JSON.stringify(u)).catch(() => {});
    setUser(u);
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  const signOut = async () => {
    sessaoInicio.escolheu = false; sessaoInicio.redirecionou = false;  // próximo usuário escolhe de novo
    try { await api("/auth/logout", { method: "POST" }); } catch {}
    await clearToken();
    await setActAs(null);
    AsyncStorage.removeItem(USER_KEY).catch(() => {});
    setUser(null);
  };

  return <AuthCtx.Provider value={{ user, loading, signIn, signOut, refresh, setUser }}>{children}</AuthCtx.Provider>;
}

export function useAuth() { return useContext(AuthCtx); }
