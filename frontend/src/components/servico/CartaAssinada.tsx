import { useState } from "react";
import { ActivityIndicator, Linking, Pressable, StyleSheet, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";
import { msgErro } from "@/src/utils/erro";

const ASSINADOR = "https://assinador.iti.br";

/** Carta à empresa: baixar, assinar no assinador gratuito do gov.br e enviar de volta o PDF assinado. */
export function CartaAssinada({ pppId, assinada, testID }: { pppId: string; assinada?: boolean; testID: string }) {
  const [ok, setOk] = useState(!!assinada);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [msgOk, setMsgOk] = useState(false);
  const abrir = async (path: string) => Linking.openURL(`${API_URL}/api${path}${path.includes("?") ? "&" : "?"}token=${encodeURIComponent((await getToken()) || "")}`);
  const enviar = async () => {
    const p = await DocumentPicker.getDocumentAsync({ type: "application/pdf", copyToCacheDirectory: true });
    if (p.canceled || !p.assets?.[0]) return;
    const a = p.assets[0];
    setBusy(true); setMsg(""); setMsgOk(false);
    try {
      const resp = await uploadForm(`${API_URL}/api/ppp/carta-correcao/assinada`, { fields: { ppp_id: pppId },
        files: { file: { uri: a.uri, name: a.name || "carta.pdf", mimeType: "application/pdf" } }, headers: { Authorization: `Bearer ${await getToken()}` } });
      const j = await resp.json().catch(() => null);
      if (!resp.ok) throw new Error(j?.detail && typeof j.detail === "object" ? JSON.stringify(j.detail) : String(j?.detail || `HTTP ${resp.status}`));
      setOk(true); setMsgOk(true);
      setMsg(j.govbr ? "Carta assinada pelo gov.br recebida." : "Carta com assinatura digital recebida (não identificamos o gov.br; confira se assinou com a sua conta gov.br).");
    } catch (e: any) { setMsg(msgErro(e, "Não foi possível enviar a carta assinada.")); }
    finally { setBusy(false); }
  };
  return (
    <View style={s.box} testID={testID}>
      <Text style={s.t}>Carta à empresa pedindo o PPP corrigido</Text>
      <Passo n={1} texto="Baixe a carta em PDF e salve no celular." btn="Baixar a carta" onPress={() => abrir(`/ppp/carta-correcao?ppp_id=${pppId}`)} testID={`${testID}-baixar`} />
      <Passo n={2} texto="Abra o assinador gratuito do gov.br, entre com a sua conta gov.br (nível prata ou ouro), escolha o PDF da carta e assine. Baixe o arquivo assinado." btn="Abrir o assinador gov.br" onPress={() => Linking.openURL(ASSINADOR)} testID={`${testID}-assinador`} />
      <Passo n={3} texto="Envie aqui o PDF assinado. Ele fica guardado para entregar à empresa." btn={busy ? "" : "Enviar a carta assinada"} onPress={enviar} testID={`${testID}-enviar`} busy={busy} />
      {msg ? <Text style={[s.small, { color: msgOk ? colors.success : colors.error }]} testID={`${testID}-msg`}>{msg}</Text> : null}
      {ok ? (
        <Pressable testID={`${testID}-baixar-assinada`} onPress={() => abrir(`/ppp/carta-correcao/assinada?ppp_id=${pppId}`)} style={s.btn} accessibilityRole="button">
          <Text style={s.btnT}>Baixar a carta assinada para entregar</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

function Passo({ n, texto, btn, onPress, testID, busy }: { n: number; texto: string; btn: string; onPress: () => void; testID: string; busy?: boolean }) {
  return (
    <View style={s.passo}>
      <Text style={s.p}><Text style={s.n}>{n}. </Text>{texto}</Text>
      <Pressable testID={testID} onPress={onPress} disabled={busy} style={s.btnO} accessibilityRole="button">
        {busy ? <ActivityIndicator color={colors.brandPrimary} /> : <Text style={s.btnOT}>{btn}</Text>}
      </Pressable>
    </View>
  );
}

const s = StyleSheet.create({
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  passo: { gap: spacing.xs },
  p: { fontSize: 15, lineHeight: 22, color: colors.onSurface },
  n: { fontWeight: "800", color: colors.brandPrimary },
  small: { fontSize: 14, lineHeight: 20 },
  btn: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.sm },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary, textAlign: "center" },
  btnO: { minHeight: 48, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.sm },
  btnOT: { fontSize: 15, fontWeight: "700", color: colors.brandPrimary, textAlign: "center" },
});
