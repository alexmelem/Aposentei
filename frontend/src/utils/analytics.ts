import { Platform } from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { api } from "@/src/utils/api";

let clientId: string | null = null;
const getClientId = async () => {
  if (clientId) return clientId;
  clientId = await AsyncStorage.getItem("gaClientId");
  if (!clientId) {
    clientId = `${Math.floor(Math.random() * 1e10)}.${Math.floor(Date.now() / 1000)}`;
    await AsyncStorage.setItem("gaClientId", clientId);
  }
  return clientId;
};

/** Registra no Firebase/Google Analytics uma tela ou ação do app de celular (a web já usa a tag do Firebase). Nunca envie dados pessoais ou de saúde. */
export function track(name: string, params: Record<string, string | number> = {}) {
  if (Platform.OS === "web") return;
  getClientId()
    .then((cid) => api("/analytics/event", { method: "POST", body: JSON.stringify({ client_id: cid, name, params, platform: Platform.OS }) }))
    .catch(() => {});
}

/** Conversão do Google Ads (via Google Tag Manager GTM-PC5PPXT9): avisa quando alguém cria conta pelo site. */
export function trackSignUp(method: "email" | "google" | "apple", user?: { created_at?: string }) {
  if (Platform.OS !== "web" && (method === "email" || !user?.created_at || Date.now() - new Date(user.created_at).getTime() < 5 * 60 * 1000)) track("sign_up", { method });
  if (Platform.OS !== "web" || typeof window === "undefined") return;
  // Login social também serve para quem já tem conta: só conta como cadastro se a conta acabou de ser criada.
  if (method !== "email" && user?.created_at && Date.now() - new Date(user.created_at).getTime() > 5 * 60 * 1000) return;
  const w = window as any;
  w.dataLayer = w.dataLayer || [];
  w.dataLayer.push({ event: "sign_up", method });
}
