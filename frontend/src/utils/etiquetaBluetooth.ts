import { PermissionsAndroid, Platform } from "react-native";
import Constants from "expo-constants";

/** Impressão direta em etiquetadora térmica BLE (TSPL). Só no app instalado: no Expo Go e no navegador o módulo nativo não existe. */
export const bluetoothDisponivel = () => Platform.OS !== "web" && Constants.executionEnvironment !== "storeClient";

export type Impressora = { id: string; nome: string };

let gerente: any = null;
function ble() {
  if (!bluetoothDisponivel()) throw new Error("sem_bluetooth");
  if (!gerente) {
    const { BleManager } = require("react-native-ble-plx");  // carregado só no app instalado
    gerente = new BleManager();
  }
  return gerente;
}

async function permitir(): Promise<boolean> {
  if (Platform.OS !== "android") return true;
  const v = Number(Platform.Version);
  const pedir = v >= 31 ? [PermissionsAndroid.PERMISSIONS.BLUETOOTH_SCAN, PermissionsAndroid.PERMISSIONS.BLUETOOTH_CONNECT] : [PermissionsAndroid.PERMISSIONS.ACCESS_FINE_LOCATION];
  const r = await PermissionsAndroid.requestMultiple(pedir);
  return pedir.every((p) => r[p] === PermissionsAndroid.RESULTS.GRANTED);
}

/** Procura etiquetadoras por 8 segundos. */
export async function procurarImpressoras(onAchou: (i: Impressora) => void): Promise<void> {
  if (!(await permitir())) throw new Error("permissao_negada");
  const m = ble();
  const vistos = new Set<string>();
  await new Promise<void>((ok, falha) => {
    const fim = setTimeout(() => { m.stopDeviceScan(); ok(); }, 8000);
    m.startDeviceScan(null, null, (err: any, dev: any) => {
      if (err) { clearTimeout(fim); m.stopDeviceScan(); falha(err); return; }
      const nome = dev?.name || dev?.localName;
      if (dev && nome && !vistos.has(dev.id)) { vistos.add(dev.id); onAchou({ id: dev.id, nome }); }
    });
  });
}

const B64 = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
function base64(bytes: number[]): string {
  let s = "";
  for (let i = 0; i < bytes.length; i += 3) {
    const [a, b = 0, c = 0] = [bytes[i], bytes[i + 1], bytes[i + 2]];
    const n = (a << 16) | (b << 8) | c;
    s += B64[(n >> 18) & 63] + B64[(n >> 12) & 63] + (i + 1 < bytes.length ? B64[(n >> 6) & 63] : "=") + (i + 2 < bytes.length ? B64[n & 63] : "=");
  }
  return s;
}

// serviços de impressão conhecidos das térmicas chinesas/Elgin/Knup (BLE): usados primeiro; senão, o primeiro canal de escrita
const SERV_IMPRESSORA = ["ff00", "18f0", "ffe0", "ae30", "49535343-fe7d-4ae5-8fa9-9fafd205e455", "e7810a71-73ae-499d-8c15-faa9aef0c3f2"];
const curto = (u: string) => { const x = u.toLowerCase(); return x.startsWith("0000") && x.endsWith("-0000-1000-8000-00805f9b34fb") ? x.slice(4, 8) : x; };

/** Conecta, pede pacote maior (Android), acha a característica de escrita da impressora e manda os comandos TSPL em pedaços. */
export async function imprimirTspl(id: string, tspl: string): Promise<void> {
  const m = ble();
  let dev = await m.connectToDevice(id, { timeout: 10000 });
  try {
    if (Platform.OS === "android") dev = await dev.requestMTU(185).catch(() => dev);
    await dev.discoverAllServicesAndCharacteristics();
    const servs = await dev.services();
    servs.sort((a: any, b: any) => (SERV_IMPRESSORA.includes(curto(a.uuid)) ? 0 : 1) - (SERV_IMPRESSORA.includes(curto(b.uuid)) ? 0 : 1));
    let alvo: any = null;
    for (const sv of servs) {
      for (const ch of await sv.characteristics()) {
        if (ch.isWritableWithResponse || ch.isWritableWithoutResponse) { alvo = ch; break; }
      }
      if (alvo) break;
    }
    if (!alvo) throw new Error("sem_escrita");
    const tam = Math.max(20, Math.min(180, (dev.mtu || 23) - 3));  // sem MTU negociado, o padrão é 20 bytes
    const bytes = Array.from(tspl, (c) => c.charCodeAt(0) & 0xff);
    for (let i = 0; i < bytes.length; i += tam) {
      const parte = base64(bytes.slice(i, i + tam));
      if (alvo.isWritableWithoutResponse) await alvo.writeWithoutResponse(parte);
      else await alvo.writeWithResponse(parte);
      await new Promise((r) => setTimeout(r, 20));
    }
  } finally {
    await dev.cancelConnection().catch(() => {});
  }
}
