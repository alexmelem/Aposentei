import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import * as ImagePicker from "expo-image-picker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, getToken } from "@/src/utils/api";
import { aoTerminarLeitura, lerEmFundo } from "@/src/utils/leituras";
import { uploadForm } from "@/src/utils/upload";
import { FotoGuiada } from "./FotoGuiada";

export type EnvioCaso = { doc_id: string; kind: string; lido: boolean; vinculos: number };

/** Envio do documento na própria tela do serviço: foto ou PDF, já lido pelo app.
 * Com `caso`, anexa ao caso (consumidor: Meus documentos; escritório: pasta do cliente) e o CNIS já volta lido. */
export function EnviarDoc({ kind, onSent, testID, caso }: { kind: string; onSent: (r?: EnvioCaso) => void; testID: string; caso?: string }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [cam, setCam] = useState(false);
  const enviar = async (file: { uri: string; name: string; mimeType: string }) => {
    setBusy(true); setErr(null);
    try {
      const t = await getToken();
      const alvo = caso ? `${API_URL}/api/casos/${encodeURIComponent(caso)}/documentos` : `${API_URL}/api/upload`;
      const up = await uploadForm(alvo, { fields: { kind }, files: { file }, headers: { Authorization: `Bearer ${t || ""}` } });
      if (!up.ok) {
        const j: any = await up.json().catch(() => ({}));
        throw new Error(typeof j?.detail?.texto === "string" ? j.detail.texto : "");
      }
      const d: any = await up.json();
      if (caso) {  // o servidor já guardou e leu (CNIS); outros tipos seguem para a leitura em segundo plano só no consumidor
        onSent(d);
        if (caso === "meu-caso" && !["cnis", "cadunico", "renda", "receitas", "residencia", "rg_cpf"].includes(kind)) lerEmFundo(d.doc_id, file.name).catch(() => undefined);
        if (kind === "cnis" && !d.lido) setErr("Recebemos o CNIS, mas não conseguimos ler os vínculos. Envie o PDF baixado do Meu INSS (com remunerações).");
        return;
      }
      onSent();  // o arquivo já conta como enviado; a leitura segue em segundo plano e avisa quando terminar
      const pare = aoTerminarLeitura((l) => { if (l.docId === d.doc_id) { pare(); onSent(); } });
      await lerEmFundo(d.doc_id, file.name).catch(() => { pare(); setErr("Recebemos o arquivo, mas não conseguimos ler. Envie o PDF baixado do Meu INSS ou uma foto mais nítida."); });
    } catch (e: any) { setErr(e?.message || "Não foi possível enviar. Tente de novo."); } finally { setBusy(false); }
  };
  const foto = async () => {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 0.7 });
    if (!r.canceled && r.assets?.[0]) await enviar({ uri: r.assets[0].uri, name: r.assets[0].fileName || "foto.jpg", mimeType: r.assets[0].mimeType || "image/jpeg" });
  };
  const pdf = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true });
    if (!r.canceled && r.assets?.[0]) await enviar({ uri: r.assets[0].uri, name: r.assets[0].name || "documento.pdf", mimeType: r.assets[0].mimeType || "application/pdf" });
  };
  if (busy) return <View style={s.row} testID={`${testID}-enviando`}><ActivityIndicator color={colors.brandPrimary} /><Text style={s.small}>{kind === "cnis" ? "Enviando e lendo o CNIS…" : "Enviando…"}</Text></View>;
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
