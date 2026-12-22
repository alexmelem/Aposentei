import { Linking, Platform } from "react-native";
import { api, API_URL } from "@/src/utils/api";

/** Pede o link temporário do PDF ao servidor e abre (no web, a aba abre antes da espera: o Safari bloqueia janela aberta depois). */
export async function abrirRelatorio(caminho: string, corpo?: object): Promise<string> {
  const w = Platform.OS === "web" ? (globalThis as any).open("", "_blank") : null;
  try {
    const u = `${API_URL}${(await api<{ url: string }>(caminho, { method: "POST", ...(corpo ? { body: JSON.stringify(corpo) } : {}) })).url}`;
    if (Platform.OS === "web") { if (w) w.location.href = u; else (globalThis as any).open(u, "_blank"); } else await Linking.openURL(u);
    return "";
  } catch (e: any) {
    w?.close();
    try { return String(JSON.parse(String(e?.message)).texto); } catch { return "Não foi possível gerar o relatório agora."; }
  }
}
