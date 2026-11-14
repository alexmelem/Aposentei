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

export const API_URL = (process.env.EXPO_PUBLIC_BACKEND_URL || "").replace(/\/+$/, "");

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
