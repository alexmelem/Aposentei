import { Platform } from "react-native";

/**
 * Modo de compra (regra da Apple para apps com os entitlements de External Purchase, Brasil — iOS 26.5):
 * 1) canMakePayments falso -> não oferecer compra nenhuma ("nenhum");
 * 2) canOpen, canPresent ou isEligible verdadeiro -> só compra externa (Asaas, em reais) ("externo");
 * 3) todos falsos e canMakePayments verdadeiro -> só Compra no App com a Apple ("apple").
 * Android ("google"): o que é digital (assinatura, créditos de IA, relatórios, cálculos, cartas, leitura de documentos) só pela Google Play;
 * serviço feito pela equipe ou pelo advogado (guia, conferência humana do CNIS/PPP, pedido no INSS, desconto automático) segue no Asaas.
 * Web: sempre Asaas ("externo"). Resolvido uma vez na abertura do app (Gate no _layout).
 */
export type ModoCompra = "externo" | "apple" | "google" | "nenhum";
let MODO: ModoCompra = Platform.OS === "ios" ? "apple" : Platform.OS === "android" ? "google" : "externo";

export const modoCompra = () => MODO;
/** Asaas (Pix, boleto, cartão) para itens digitais liberado neste aparelho. */
export const compraNoApp = () => MODO === "externo";
/** Asaas para serviço feito pela equipe ou pelo advogado (fora das regras de cobrança digital das lojas). */
export const compraEquipe = () => MODO === "externo" || MODO === "google";
/** Assinatura pela loja (App Store ou Google Play, via RevenueCat) liberada neste aparelho. */
export const compraApple = () => MODO === "apple" || MODO === "google";

export async function resolverModoCompra(): Promise<ModoCompra> {
  if (Platform.OS === "android") return (MODO = "google");
  if (Platform.OS !== "ios") return (MODO = "externo");
  try {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const Purchases = require("react-native-purchases").default;
    if (!(await Purchases.canMakePayments())) return (MODO = "nenhum");
  } catch {
    // sem como checar: segue para os passos seguintes
  }
  try {
    // eslint-disable-next-line @typescript-eslint/no-require-imports
    const iap = require("expo-iap");
    const sim = async (f: any) => { try { return !!(await f?.()); } catch { return false; } };
    // canOpen / canPresent / isEligible reunidos na API atual do expo-iap (a mesma usada para abrir o link com o aviso da Apple)
    MODO = (await sim(iap.isExternalPurchaseLinkAvailable)) ? "externo" : "apple";
  } catch {
    MODO = "apple";  // módulo nativo indisponível (Expo Go): só a Compra no App com a Apple
  }
  return MODO;
}
