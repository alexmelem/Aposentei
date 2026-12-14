import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import * as ImagePicker from "expo-image-picker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, getToken } from "@/src/utils/api";
import { aoTerminarLeitura, lerEmFundo } from "@/src/utils/leituras";
import { uploadForm } from "@/src/utils/upload";
import { FotoGuiada } from "./FotoGuiada";

/** Envio do documento na própria tela do serviço: foto ou PDF, já lido pelo app. */
export function EnviarDoc({ kind, onSent, testID }: { kind: string; onSent: () => void; testID: string }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [cam, setCam] = useState(false);
  const enviar = async (file: { uri: string; name: string; mimeType: string }) => {
    setBusy(true); setErr(null);
    try {
      const t = await getToken();
      const up = await uploadForm(`${API_URL}/api/upload`, { fields: { kind }, files: { file }, headers: { Authorization: `Bearer ${t || ""}` } });
      if (!up.ok) throw new Error();
      const d: any = await up.json();
      onSent();  // o arquivo já conta como enviado; a leitura segue em segundo plano e avisa quando terminar
      const pare = aoTerminarLeitura((l) => { if (l.docId === d.doc_id) { pare(); onSent(); } });
      await lerEmFundo(d.doc_id, file.name).catch(() => { pare(); setErr("Recebemos o arquivo, mas não conseguimos ler. Envie o PDF baixado do Meu INSS ou uma foto mais nítida."); });
    } catch { setErr("Não foi possível enviar. Tente de novo."); } finally { setBusy(false); }
  };
  const foto = async () => {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 0.7 });
    if (!r.canceled && r.assets?.[0]) await enviar({ uri: r.assets[0].uri, name: r.assets[0].fileName || "foto.jpg", mimeType: r.assets[0].mimeType || "image/jpeg" });
  };
  const pdf = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true });
    if (!r.canceled && r.assets?.[0]) await enviar({ uri: r.assets[0].uri, name: r.assets[0].name || "documento.pdf", mimeType: r.assets[0].mimeType || "application/pdf" });
  };
  if (busy) return <View style={s.row} testID={`${testID}-enviando`}><ActivityIndicator color={colors.brandPrimary} /><Text style={s.small}>Enviando…</Text></View>;
  return (
    <View style={{ gap: 4 }}>
      <View style={s.row}>
        <Pressable testID={`${testID}-camera`} onPress={() => setCam(true)} style={s.mini} accessibilityRole="button"><Text style={s.miniT}>Câmera</Text></Pressable>
        <Pressable testID={`${testID}-foto`} onPress={foto} style={s.mini} accessibilityRole="button"><Text style={s.miniT}>Galeria</Text></Pressable>
        <Pressable testID={`${testID}-pdf`} onPress={pdf} style={s.mini} accessibilityRole="button"><Text style={s.miniT}>PDF</Text></Pressable>
      </View>
      <FotoGuiada visible={cam} onClose={() => setCam(false)} onFoto={enviar} titulo={kind === "cnis" ? "o CNIS" : kind === "ctps" ? "a página da carteira" : "o documento"} />
      {err ? <Text style={[s.small, { color: colors.error }]}>{err}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  row: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.xs },
  mini: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  miniT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.sm },
  small: { fontSize: fontSize.sm, color: colors.muted },
});
