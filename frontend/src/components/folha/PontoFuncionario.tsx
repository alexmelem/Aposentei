import { useCallback, useEffect, useRef, useState } from "react";
import { ActivityIndicator, Linking, Platform, Pressable, Text, View } from "react-native";
import * as Location from "expo-location";
import * as ImagePicker from "expo-image-picker";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, spacing } from "@/src/theme";
import { API_URL, api, getToken } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { uploadForm } from "@/src/utils/upload";
import { dm, hhmm, MES, mesAtual, moverMes, ps } from "./estiloPonto";

const ROTULO: Record<string, string> = { entrada: "Registrar entrada", "saída para almoço": "Saída para almoço", "volta do almoço": "Volta do almoço", "saída": "Registrar saída" };
const ETAPAS = ["entrada", "saída para almoço", "volta do almoço", "saída"];
const CURTO = ["Entrada", "Almoço", "Volta", "Saída"];

/** Ponto do funcionário: só tocar e tirar a selfie. O celular registra a hora (do servidor) e a localização: entrada, almoço (saída e volta) e saída. */
export function PontoFuncionario({ fid, abrir }: { fid: string; abrir: (p: string) => void }) {
  const [mes, setMes] = useState(mesAtual());
  const [d, setD] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [aviso, setAviso] = useState<null | "local" | "camera">(null);
  const [bloq, setBloq] = useState<null | "local" | "camera">(null);
  const [verDias, setVerDias] = useState(false);
  const trava = useRef(false);
  const load = useCallback(() => { api<any>(`/portal-funcionario/${fid}/ponto?mes=${mes}`).then(setD).catch((e) => setD({ erro: msgErro(e) })); }, [fid, mes]);
  useEffect(() => { setD(null); load(); }, [load]);

  /** Permissão no momento do toque: explica antes do pedido do sistema; negada de vez, leva às configurações. */
  const permitir = async (tipo: "local" | "camera"): Promise<boolean> => {
    const atual = tipo === "local" ? await Location.getForegroundPermissionsAsync() : Platform.OS === "web" ? { granted: true, canAskAgain: true, status: "granted" } : await ImagePicker.getCameraPermissionsAsync();
    if (atual.granted) return true;
    if (!atual.canAskAgain) { setBloq(tipo); return false; }
    if (aviso !== tipo) { setAviso(tipo); return false; }  // primeiro toque mostra a explicação; o próximo abre o pedido
    const r = tipo === "local" ? await Location.requestForegroundPermissionsAsync() : await ImagePicker.requestCameraPermissionsAsync();
    if (!r.granted) { setAviso(null); setBloq(r.canAskAgain ? null : tipo); setMsg({ ok: false, t: tipo === "local" ? "Sem a localização não dá para registrar o ponto." : "Sem a câmera não dá para tirar a selfie do ponto." }); return false; }
    return true;
  };
  const bater = async () => {
    if (trava.current) return;
    trava.current = true; setMsg(null); setBusy(true);
    try {
      const ult = (d?.batidas || []).slice(-1)[0];
      if (ult && Date.now() - new Date(ult.em).getTime() < 60000) { setMsg({ ok: false, t: "Você acabou de bater o ponto. Aguarde um minuto." }); return; }
      if (!(await permitir("local"))) return;
      let loc: Location.LocationObject;
      try { loc = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.High }); } catch { setMsg({ ok: false, t: "Não consegui pegar a localização. Ligue o GPS e tente de novo." }); return; }
      if (!(await permitir("camera"))) return;
      const r = await ImagePicker.launchCameraAsync({ cameraType: ImagePicker.CameraType.front, quality: 0.5, allowsEditing: false });
      if (r.canceled || !r.assets?.[0]) { setMsg({ ok: false, t: "Tire a selfie para registrar o ponto." }); return; }
      setAviso(null);
      const foto = r.assets[0];
      const res: any = await uploadForm(`${API_URL}/api/portal-funcionario/${fid}/ponto`, {
        fields: { lat: String(loc.coords.latitude), lng: String(loc.coords.longitude), precisao: String(loc.coords.accuracy || "") },
        files: { selfie: { uri: foto.uri, name: "selfie.jpg", mimeType: foto.mimeType || "image/jpeg" } }, headers: { Authorization: `Bearer ${(await getToken()) || ""}` } });
      const j = typeof res?.json === "function" ? await res.json() : res;
      if (j?.detail) throw new Error(j.detail?.texto || "Não foi possível registrar agora.");
      setMsg({ ok: true, t: `${j.tipo[0].toUpperCase()}${j.tipo.slice(1)} registrada às ${j.hora} (NSR ${j.nsr}).${j.fora_do_local ? " Você está longe do local da empresa; ela foi avisada." : ""}` });
      load();
    } catch (e: any) { setMsg({ ok: false, t: e?.message || "Não foi possível registrar agora." }); } finally { trava.current = false; setBusy(false); }
  };
  if (!d) return <ActivityIndicator color={colors.brandPrimary} />;
  if (d.erro) return <Text style={ps.err}>{d.erro}</Text>;
  const t = d.espelho.totais, f = d.espelho.folha;
  const atual: string[] = d.atual?.batidas || [];  // turno em andamento (o noturno de ontem continua até a saída)
  const deHoje = (d.batidas || []).filter((b: any) => b.data === d.hoje || b.data === d.atual?.ref);
  return (
    <View style={{ gap: spacing.md }} testID={`ponto-func-${fid}`}>
      <View style={ps.card}>
        <Text style={ps.h}>Ponto de hoje</Text>
        <Text style={ps.p} testID="ponto-turno-hoje">{d.atual?.ref !== d.hoje ? "Turno de ontem" : "Hoje"}: {d.atual?.turno || "folga na sua escala"} · {d.espelho.descricao}. Toque e tire a selfie: hora e local são registrados sozinhos.</Text>
        <View style={ps.row} testID="ponto-etapas">
          {ETAPAS.map((e, i) => { const b = atual[i]; return (
            <View key={e} style={[ps.tile, { minWidth: 0, flexBasis: "22%" }, b && { backgroundColor: colors.warningContainer }]}>
              <Text style={ps.tileL} numberOfLines={1}>{CURTO[i]}</Text><Text style={ps.tileV}>{b ? b.replace("+1", "") : "--:--"}</Text>
            </View>); })}
        </View>
        {aviso ? (
          <View style={[ps.card, { borderColor: colors.brandPrimary }]} testID={`ponto-explica-${aviso}`}>
            <Text style={ps.t}>{aviso === "local" ? "Precisamos da sua localização" : "Agora, uma selfie"}</Text>
            <Text style={ps.p}>{aviso === "local" ? "Ela fica gravada só na batida, para a empresa confirmar que você estava no local de trabalho. Não acompanhamos você fora do ponto." : "A empresa recebe uma foto sua em cada batida para confirmar que foi você."}</Text>
            <Pressable testID="ponto-continuar" onPress={bater} style={ps.btn}><Text style={ps.btnT}>Continuar</Text></Pressable>
          </View>
        ) : null}
        {bloq ? (
          <View style={{ gap: spacing.xs }} testID="ponto-bloqueado">
            <Text style={ps.err}>{bloq === "local" ? "A localização está bloqueada para o app." : "A câmera está bloqueada para o app."} Libere nas configurações para bater o ponto.</Text>
            <Pressable testID="ponto-config" onPress={() => { setBloq(null); Linking.openSettings(); }} style={[ps.ghost, { alignSelf: "flex-start" }]}><Text style={ps.ghostT}>Abrir configurações</Text></Pressable>
          </View>
        ) : null}
        <Pressable testID="ponto-bater" onPress={bater} disabled={busy} style={[ps.btn, { minHeight: 64, flexDirection: "row", gap: spacing.sm }, busy && { opacity: 0.6 }]} accessibilityRole="button">
          {busy ? <ActivityIndicator color={colors.onBrand} /> : <><MaterialCommunityIcons name="camera-account" size={28} color={colors.onBrand} /><Text style={ps.btnT}>{ROTULO[d.proxima] || "Registrar ponto"}</Text></>}
        </Pressable>
        {msg ? <Text style={msg.ok ? ps.ok : ps.err} testID="ponto-msg">{msg.t}</Text> : null}
        {deHoje.map((b: any) => (
          <Pressable key={b.batida_id} testID={`ponto-comprovante-${b.batida_id}`} onPress={() => abrir(`/portal-funcionario/${fid}/ponto/${b.batida_id}/comprovante`)} style={ps.item} accessibilityRole="button">
            <View style={{ flex: 1 }}><Text style={ps.t}>{b.hora} · {b.tipo}</Text><Text style={ps.p}>NSR {b.nsr}{b.fora_do_local ? " · fora do local" : ""}</Text></View>
            <View style={ps.chip}><Text style={ps.chipT}>Comprovante</Text></View>
          </Pressable>
        ))}
      </View>

      <View style={ps.card} testID="ponto-espelho">
        <View style={ps.between}>
          <Pressable testID="ponto-mes-anterior" onPress={() => setMes(moverMes(mes, -1))} style={ps.chip} accessibilityLabel="Mês anterior"><Text style={ps.chipT}>‹</Text></Pressable>
          <Text style={ps.h}>Espelho de {MES[Number(mes.slice(5)) - 1]}/{mes.slice(0, 4)}</Text>
          <Pressable testID="ponto-mes-proximo" onPress={() => setMes(moverMes(mes, 1))} style={ps.chip} accessibilityLabel="Próximo mês"><Text style={ps.chipT}>›</Text></Pressable>
        </View>
        <View style={ps.tiles}>
          {[["Trabalhadas", hhmm(t.trabalhado)], [d.banco ? "Extras (banco)" : "Extras (a receber)", hhmm(t.extra50 + t.extra100)], [d.banco ? "Negativas (banco)" : "Negativas (desconto)", hhmm(t.atraso)], ["Faltas", String(f.faltas_dias)]].map(([k, v]) => (
            <View key={k} style={ps.tile}><Text style={ps.tileL}>{k}</Text><Text style={ps.tileV}>{v}</Text></View>
          ))}
        </View>
        {d.banco ? <Text style={[ps.t, { color: d.banco.saldo_min < 0 ? colors.error : colors.success }]} testID="ponto-banco">Banco de horas: saldo {d.banco.saldo_min < 0 ? "-" : ""}{hhmm(d.banco.saldo_min)} (extras e negativas vão para o banco)</Text> : null}
        {t.justificados ? <Text style={ps.p}>{t.justificados} dia(s) justificado(s) pela empresa: sem extra nem desconto.</Text> : null}
        <View style={ps.row}>
          <Pressable testID="ponto-ver-dias" onPress={() => setVerDias(!verDias)} style={ps.chip}><Text style={ps.chipT}>{verDias ? "Esconder os dias" : "Ver dia a dia"}</Text></Pressable>
          <Pressable testID="ponto-espelho-pdf" onPress={() => abrir(`/portal-funcionario/${fid}/ponto-espelho.pdf?mes=${mes}`)} style={ps.chip}><Text style={ps.chipT}>Espelho em PDF</Text></Pressable>
        </View>
        {verDias ? d.espelho.dias.filter((x: any) => (x.data <= d.hoje && (x.batidas.length || x.situacao !== "folga")) || x.situacao.startsWith("feriado")).map((x: any) => (
          <View key={x.data} style={ps.item}>
            <Text style={[ps.t, { width: 64 }]}>{dm(x.data)} {x.semana}</Text>
            <Text style={[ps.p, { flex: 1 }]}>{x.batidas.join(" ") || "—"}</Text>
            <Text style={[ps.p, { maxWidth: 130, textAlign: "right", color: x.decisao === "justificado" ? colors.success : x.divergente ? colors.warning : colors.muted }]}>{x.situacao}{x.decisao ? ` (${x.decisao})` : ""}</Text>
          </View>
        )) : null}
      </View>
    </View>
  );
}
