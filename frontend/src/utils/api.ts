import { Platform } from "react-native";
import { router } from "expo-router";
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

// Troca de perfil (equipe/médico/advogado entrando como usuário; equipe entrando como médico ou advogado).
// null = ainda não escolheu nesta sessão; "self" = o próprio perfil da conta.
const ACT_KEY = "aposentei_act_as";
let memAct: string | null | undefined;
export async function getActAs(): Promise<string | null> {
  if (memAct === undefined) memAct = await storage.getItem<string | null>(ACT_KEY, null);
  return memAct ?? null;
}
export async function setActAs(v: string | null) {
  memAct = v;
  if (v === null) await storage.removeItem(ACT_KEY); else await storage.setItem(ACT_KEY, v);
}
export async function actHeaders(): Promise<Record<string, string>> {
  const a = await getActAs();
  return a && a !== "self" ? { "X-Act-As": a } : {};
}

/** Versão web publicada pelo servidor em /api/web (site): usa o mesmo endereço do site para a API. */
export const WEB_BASE = typeof window !== "undefined" && window.location?.pathname?.startsWith("/api/web") ? "/api/web" : "";
export const API_URL = (WEB_BASE ? window.location.origin : (process.env.EXPO_PUBLIC_BACKEND_URL || "")).replace(/\/+$/, "");

// Link de indicação no site (?ref=CODIGO): guarda antes do redirecionamento para o cadastro, que perde a query.
if (typeof window !== "undefined" && window.location?.search) {
  const r = new URLSearchParams(window.location.search).get("ref");
  if (r) try { window.sessionStorage.setItem("aposentei_ref", r.toUpperCase().replace(/[^A-Z0-9]/g, "").slice(0, 8)); } catch {}
}
// Canal de uso (site, app no navegador, Android, iPhone): a equipe vê no painel de onde vêm cadastros e pagamentos
export const CANAL: string = (() => {
  if (Platform.OS !== "web") return Platform.OS;
  try {
    const o = new URLSearchParams(window.location.search).get("origem") || "";
    if (o === "site" || /aposentei(app)?\.com\.br/.test(document.referrer || "")) window.sessionStorage?.setItem("aposentei_canal", "site");
    return window.sessionStorage?.getItem("aposentei_canal") || "web";
  } catch { return "web"; }
})();

export const savedRef = (): string => { try { return (typeof window !== "undefined" && window.sessionStorage?.getItem("aposentei_ref")) || ""; } catch { return ""; } };

/** Avisos de uso do motor pesado (Empresa): o saldo na tela se atualiza depois de cada cálculo. */
export const usoMotorOuvintes = new Set<() => void>();

export async function api<T = any>(path: string, opts: RequestInit = {}): Promise<T> {
  const token = await getToken();
  const headers: Record<string, string> = { "Content-Type": "application/json", ...(opts.headers as any) };
  if (token) headers.Authorization = `Bearer ${token}`;
  Object.assign(headers, await actHeaders());
  headers["X-Canal"] = CANAL;
  headers["X-Superficie"] = Platform.OS === "web" ? "site" : "app"; // Regra 07, passo 6: o aplicativo só opera espaço consumidor
  const res = await fetch(`${API_URL}/api${path}`, { ...opts, headers });
  if (opts.method === "POST" && /^\/folha\/empresas\/[^/]+\/(importar|competencias\/[^/]+\/(status|esocial)|ponto\/[^/]+\/lancar|plr|rpa)(\?|$)/.test(path)) usoMotorOuvintes.forEach((f) => f());
  const text = await res.text();
  let data: any = null;
  try { data = text ? JSON.parse(text) : null; } catch { data = text; }
  if (!res.ok) {
    const d = data?.detail ?? data?.message;
    // aceite do uso de IA ainda não dado: abre a tela de aceite antes de qualquer dado ir aos provedores de IA
    if (res.status === 428 && d === "consentimento_ia") setTimeout(() => router.push("/consentimento-ia" as any), 0);
    throw new Error(d && typeof d === "object" ? JSON.stringify(d) : d || `HTTP ${res.status}`);
  }
  return data as T;
}
