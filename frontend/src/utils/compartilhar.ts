import { Platform, Share } from "react-native";
import * as Clipboard from "expo-clipboard";

/** Compartilha no celular; no navegador usa o compartilhamento do sistema quando existe, senão copia o texto. */
export async function compartilhar(texto: string, titulo?: string): Promise<"compartilhado" | "copiado" | "falhou"> {
  try {
    if (Platform.OS === "web") {
      const nav: any = typeof navigator !== "undefined" ? navigator : null;
      if (nav?.share) {
        try { await nav.share({ title: titulo, text: texto }); return "compartilhado"; }
        catch (e: any) { if (e?.name === "AbortError") return "compartilhado"; }  // cancelado pela pessoa: não é erro; recusado: copia
      }
      await Clipboard.setStringAsync(texto);
      if (typeof window !== "undefined") window.alert("Texto copiado. Cole onde quiser enviar (WhatsApp, e-mail).");
      return "copiado";
    }
    await Share.share({ title: titulo, message: texto });
    return "compartilhado";
  } catch { return "falhou"; }
}
