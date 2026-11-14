import { Platform } from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";

const KEY = "inss_source";
let fbTicket: string | null = null;
let fbError: string | null = null;

/** Lê ?origem= (link de divulgação) e o retorno do login com Facebook na abertura do app (web). */
if (Platform.OS === "web" && typeof window !== "undefined") {
  const q = new URLSearchParams(window.location.search);
  const origem = q.get("origem") || q.get("utm_source");
  if (origem) AsyncStorage.setItem(KEY, origem.toLowerCase().replace(/[^a-z0-9_-]/g, "").slice(0, 40)).catch(() => {});
  fbTicket = q.get("fb_ticket");
  fbError = q.get("fb_error");
  if (fbTicket || fbError) window.history.replaceState(null, "", window.location.pathname);
}

export async function getSource(): Promise<string | undefined> {
  return (await AsyncStorage.getItem(KEY).catch(() => null)) || undefined;
}

export async function clearSource() {
  await AsyncStorage.removeItem(KEY).catch(() => {});
}

export function takeFacebookReturn(): { ticket: string | null; error: string | null } {
  const r = { ticket: fbTicket, error: fbError };
  fbTicket = null; fbError = null;
  return r;
}
