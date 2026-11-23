import { storage } from "@/src/utils/storage";

const KEY = "inss_facil_token";
let memToken: string | null = null;

export async function saveToken(t: string) {
  memToken = t;
  await storage.secureSet(KEY, t);
}

export async function getToken(): Promise<string | null> {
  if (memToken) return memToken;
  const t = await storage.secureGet<string | null>(KEY, null);
  memToken = t;
  return t;
}

export async function clearToken() {
  memToken = null;
  await storage.secureRemove(KEY);
}

/** Versão web publicada pelo servidor em /api/web (site): usa o mesmo endereço do site para a API. */
export const WEB_BASE = typeof window !== "undefined" && window.location?.pathname?.startsWith("/api/web") ? "/api/web" : "";
export const API_URL = (WEB_BASE ? window.location.origin : (process.env.EXPO_PUBLIC_BACKEND_URL || "")).replace(/\/+$/, "");

// Link de indicação no site (?ref=CODIGO): guarda antes do redirecionamento para o cadastro, que perde a query.
if (typeof window !== "undefined" && window.location?.search) {
  const r = new URLSearchParams(window.location.search).get("ref");
  if (r) try { window.sessionStorage.setItem("aposentei_ref", r.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 8)); } catch {}
}
export const savedRef = (): string => { try { return (typeof window !== "undefined" && window.sessionStorage?.getItem("aposentei_ref")) || ""; } catch { return ""; } };

export async function api<T = any>(path: string, opts: RequestInit = {}): Promise<T> {
  const token = await getToken();
  const headers: Record<string, string> = { "Content-Type": "application/json", ...(opts.headers as any) };
  if (token) headers.Authorization = `Bearer ${token}`;
  const res = await fetch(`${API_URL}/api${path}`, { ...opts, headers });
  const text = await res.text();
  let data: any = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) throw new Error(data?.detail || data?.message || `HTTP ${res.status}`);
  return data as T;
}
