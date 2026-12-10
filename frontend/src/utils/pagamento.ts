import { Linking, Platform } from "react-native";
import { api } from "@/src/utils/api";

/**
 * Abre o pagamento pelo Asaas (Pix, boleto ou cartão, em reais).
 * No iPhone (modo "externo", Brasil — iOS 26.5) usa a API unificada de compra externa da Apple (expo-iap openExternalPurchaseLink):
 * ela mostra o aviso obrigatório da Apple e abre o link; o token devolvido vai para o relatório mensal à Apple.
 * tokenType: "acquisition" para cliente novo, "services" para quem já é cliente.
 */
export async function abrirPagamento(url?: string | null, cliente: "novo" | "atual" = "novo") {
  if (!url) return;
  if (Platform.OS !== "web") {
    try {
      // eslint-disable-next-line @typescript-eslint/no-require-imports
      const iap = require("expo-iap");
      const tipo = cliente === "novo" ? "acquisition" : "services";
      // iPhone: aviso da Apple + token; Android: cobrança alternativa do Google Play + externalTransactionToken
      const r = await iap.openExternalPurchaseLink({ url, apple: { tokenType: tipo } });
      if (r?.reportToken) api("/compra-externa/token", { method: "POST", body: JSON.stringify({ token: r.reportToken, tipo, url, plataforma: Platform.OS === "ios" ? "apple" : "google" }) }).catch(() => {});
      if (r?.status === "opened" || r?.status === "cancelled") return;  // a Apple abriu o link, ou o cliente desistiu no aviso
    } catch {
      // módulo nativo indisponível (Expo Go): segue para o link
    }
  }
  await Linking.openURL(url);
}
