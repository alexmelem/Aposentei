import { Platform } from "react-native";

/** Conversão do Google Ads (via Google Tag Manager GTM-PC5PPXT9): avisa quando alguém cria conta pelo site. */
export function trackSignUp(method: "email" | "google" | "apple", user?: { created_at?: string }) {
  if (Platform.OS !== "web" || typeof window === "undefined") return;
  // Login social também serve para quem já tem conta: só conta como cadastro se a conta acabou de ser criada.
  if (method !== "email" && user?.created_at && Date.now() - new Date(user.created_at).getTime() > 5 * 60 * 1000) return;
  const w = window as any;
  w.dataLayer = w.dataLayer || [];
  w.dataLayer.push({ event: "sign_up", method });
}
