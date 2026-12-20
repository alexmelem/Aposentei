import { useEffect, useState } from "react";
import { AppState, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import AsyncStorage from "@react-native-async-storage/async-storage";
import NetInfo from "@react-native-community/netinfo";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, getToken } from "@/src/utils/api";

/** Fila sem internet: vendas do PDV, OS e ok do funcionário ficam guardadas no celular e vão sozinhas quando a conexão volta.
 * Cada item leva o código gerado no celular (client_uuid), então reenviar nunca duplica no servidor. */
type Item = { id: string; path: string; body: any; tipo: string; em: number; erro?: string; conta?: string };
const conta = async () => ((await getToken()) || "").slice(-16);  // a fila de uma conta nunca é enviada por outra pessoa logada no mesmo celular
const CHAVE = "fila_offline_v1";
const ouvintes = new Set<() => void>();
const aoSincronizar = new Set<() => void>();
/** Tela que mostra dados do servidor se inscreve para recarregar depois que a fila é enviada. Devolve a função de cancelar. */
export const onSincronizou = (cb: () => void) => { aoSincronizar.add(cb); return () => { aoSincronizar.delete(cb); }; };
const transitorio = (e: unknown) => semRede(e) || /HTTP (5\d\d|401|429)|PD-11|já está sendo|indispon|unauthorized|não autenticad/i.test(String((e as any)?.message || e));
let enviando = false;
let ligado = false;

export const semRede = (e: unknown) => e instanceof TypeError || /network|fetch|internet|timeout|abort/i.test(String((e as any)?.message || e));
const ler = async (): Promise<Item[]> => JSON.parse((await AsyncStorage.getItem(CHAVE)) || "[]");
const gravar = async (f: Item[]) => { await AsyncStorage.setItem(CHAVE, JSON.stringify(f)); ouvintes.forEach((o) => o()); };

export async function enfileirar(tipo: string, path: string, body: any) {
  const f = await ler();
  f.push({ id: body?.client_uuid || `${Date.now()}${Math.random()}`, path, body, tipo, em: Date.now(), conta: await conta() });
  await gravar(f);
}

/** Envia a fila em ordem. Erro de rede: para e tenta depois. Erro do servidor (ex.: OS já conferida): guarda o motivo e segue. */
export async function sincronizar(): Promise<number> {
  if (enviando) return 0;
  enviando = true;
  let ok = 0;
  try {
    const eu = await conta();
    for (const it of await ler()) {
      if (it.erro || (it.conta && it.conta !== eu)) continue;
      try {
        await api(it.path, { method: "POST", body: JSON.stringify(it.body) });
        await gravar((await ler()).filter((x) => x.id !== it.id)); ok++;
      } catch (e) {
        if (transitorio(e)) break;  // rede ou servidor ocupado: tenta de novo depois
        await gravar((await ler()).map((x) => (x.id === it.id ? { ...x, erro: String((e as any)?.message || e).slice(0, 200) } : x)));
      }
    }
  } finally { enviando = false; }
  if (ok) aoSincronizar.forEach((cb) => { try { cb(); } catch { /* tela já fechou */ } });
  return ok;
}

export async function descartar(id: string) { await gravar((await ler()).filter((x) => x.id !== id)); }

/** Liga uma vez, na raiz do app: envia a fila quando a internet volta (NetInfo e, na web, o evento "online"), quando o app volta
 * para a frente e a cada 30 s enquanto houver algo na fila. Assim o ok do funcionário também sincroniza fora do PDV e das OS. */
export function iniciarSyncGlobal() {
  if (ligado) return () => {};
  ligado = true;
  const tenta = () => { sincronizar().catch(() => {}); };
  tenta();
  const off = NetInfo.addEventListener((st) => { if (st.isConnected && st.isInternetReachable !== false) tenta(); });
  const app = AppState.addEventListener("change", (st) => { if (st === "active") tenta(); });
  const web = Platform.OS === "web" && typeof window !== "undefined";
  if (web) window.addEventListener("online", tenta);
  const t = setInterval(() => { ler().then((f) => { if (f.some((x) => !x.erro)) tenta(); }).catch(() => {}); }, 30000);
  return () => { off(); app.remove(); if (web) window.removeEventListener("online", tenta); clearInterval(t); ligado = false; };
}

/** Estado da conexão e da fila. */
export function useFila() {
  const [fila, setFila] = useState<Item[]>([]);
  const [online, setOnline] = useState(() => (Platform.OS === "web" && typeof navigator !== "undefined" ? navigator.onLine : true));
  useEffect(() => {
    const at = () => { ler().then(setFila).catch(() => {}); };
    ouvintes.add(at); at();
    const off = NetInfo.addEventListener((st) => setOnline(!!st.isConnected && st.isInternetReachable !== false));
    const web = Platform.OS === "web" && typeof window !== "undefined";
    const on = () => setOnline(true), offl = () => setOnline(false);
    if (web) { window.addEventListener("online", on); window.addEventListener("offline", offl); }
    return () => { ouvintes.delete(at); off(); if (web) { window.removeEventListener("online", on); window.removeEventListener("offline", offl); } };
  }, []);
  return { fila, online };
}

export function SyncStatusBanner() {
  const { fila, online } = useFila();
  const [busy, setBusy] = useState(false);
  const pend = fila.filter((x) => !x.erro);
  const erros = fila.filter((x) => x.erro);
  if (online && !fila.length) return <View style={[s.b, { backgroundColor: colors.surfaceSecondary }]} testID="sync-banner"><Text style={[s.t, { color: colors.success }]}>● Online · sincronizado</Text></View>;
  return (
    <View style={[s.b, { backgroundColor: colors.warningContainer }]} testID="sync-banner">
      <Text style={[s.t, { color: colors.warning, flex: 1 }]}>{online ? "● Online" : "● Sem internet"} · {pend.length} registro(s) na fila</Text>
      {online && pend.length ? <Pressable testID="sync-agora" onPress={() => { setBusy(true); sincronizar().finally(() => setBusy(false)); }} style={s.btn}><Text style={s.btnT}>{busy ? "Enviando..." : "Sincronizar"}</Text></Pressable> : null}
      {erros.map((x) => (
        <View key={x.id} style={{ width: "100%", gap: 4 }}>
          <Text style={[s.t, { color: colors.error }]}>Não entrou ({x.tipo}): {x.erro}</Text>
          <Pressable testID={`sync-descartar-${x.id}`} onPress={() => descartar(x.id)} style={s.btn}><Text style={s.btnT}>Descartar</Text></Pressable>
        </View>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  b: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.sm, paddingHorizontal: spacing.md, paddingVertical: spacing.xs, borderRadius: radius.sm },
  t: { fontSize: fontSize.sm, fontWeight: "800" },
  btn: { minHeight: 40, paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, justifyContent: "center", alignSelf: "flex-start" },
  btnT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
