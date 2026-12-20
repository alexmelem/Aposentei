import AsyncStorage from "@react-native-async-storage/async-storage";
import { Platform } from "react-native";
import * as Print from "expo-print";

/** Cupom para impressora térmica (58 ou 80 mm) pelo serviço de impressão do celular: no Android, a impressora Bluetooth aparece
 * depois de instalar o app/serviço da impressora (ex.: RawBT ou o do fabricante); no iPhone, impressoras AirPrint. */
export type Largura = "58" | "80";
const CHAVE = "cupom_largura";
export const lerLargura = async (): Promise<Largura> => ((await AsyncStorage.getItem(CHAVE)) === "80" ? "80" : "58");
export const salvarLargura = (l: Largura) => AsyncStorage.setItem(CHAVE, l);
const esc = (t: string) => String(t ?? "").replace(/[&<>]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;" }[c] as string));

export async function imprimirCupom(titulo: string, linhas: string[], rodape = "") {
  const mm = await lerLargura();
  const html = `<html><head><meta charset="utf-8"><style>
    @page { size: ${mm}mm auto; margin: 2mm; }
    body { width: ${Number(mm) - 6}mm; font-family: monospace; font-size: ${mm === "58" ? 10 : 12}px; margin: 0; }
    h1 { font-size: ${mm === "58" ? 12 : 14}px; text-align: center; margin: 0 0 4px; } p { margin: 0; white-space: pre-wrap; word-break: break-word; }
    hr { border: 0; border-top: 1px dashed #000; margin: 4px 0; } .c { text-align: center; }
  </style></head><body><h1>${esc(titulo)}</h1><hr/>${linhas.map((l) => `<p>${esc(l).replace(/\*/g, "")}</p>`).join("")}<hr/><p class="c">${esc(rodape)}</p></body></html>`;
  if (Platform.OS === "web") {  // navegador: imprime só o cupom, numa moldura à parte, no tamanho do papel
    const f = document.createElement("iframe");
    f.style.cssText = "position:fixed;right:0;bottom:0;width:0;height:0;border:0";
    document.body.appendChild(f);
    f.contentDocument?.open(); f.contentDocument?.write(html); f.contentDocument?.close();
    setTimeout(() => { f.contentWindow?.focus(); f.contentWindow?.print(); setTimeout(() => f.remove(), 2000); }, 250);
    return;
  }
  await Print.printAsync({ html, width: Math.round((Number(mm) / 25.4) * 72) });
}
