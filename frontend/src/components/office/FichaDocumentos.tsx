import { DocLampada } from "@/src/components/DocLampada";
import { useState } from "react";
import { ActivityIndicator, Alert, Platform, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import * as ImagePicker from "expo-image-picker";
import * as DocumentPicker from "expo-document-picker";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, api, getToken } from "@/src/utils/api";
import { uploadForm, type LocalFile } from "@/src/utils/upload";
import { FotoGuiada } from "@/src/components/servico/FotoGuiada";

const ST: Record<string, { t: string; bg: string; fg: string }> = {
  validado: { t: "Validado", bg: colors.brandTertiary, fg: colors.success },
  enviado: { t: "Enviado", bg: colors.brandTertiary, fg: colors.onBrandTertiary },
  pendente: { t: "Pendente", bg: colors.surfaceTertiary, fg: colors.warning },
  ilegivel: { t: "Ilegível", bg: colors.surfaceTertiary, fg: colors.error },
};

/** Checklist de documentos do cliente: progresso, envio por foto (com moldura), galeria ou PDF, e status de cada um. */
export function FichaDocumentos({ cid, checklist, onMudou }: { cid: string; checklist: any; onMudou: () => void }) {
  const [enviando, setEnviando] = useState<string | null>(null);
  const [menu, setMenu] = useState<string | null>(null);
  const [foto, setFoto] = useState<string | null>(null);
  const [erro, setErro] = useState("");
  const [classif, setClassif] = useState<string | null>(null);  // arquivo recebido pelo WhatsApp sendo classificado
  const classificar = (docId: string, kind: string) => api(`/office/clients/${cid}/docs/${docId}/tipo`, { method: "PUT", body: JSON.stringify({ kind }) })
    .then(() => { setClassif(null); onMudou(); }).catch(() => setErro("Não foi possível classificar agora."));

  const enviar = async (kind: string, f: LocalFile) => {
    setEnviando(kind); setErro(""); setMenu(null);
    try {
      const t = await getToken();
      const r = await uploadForm(`${API_URL}/api/office/clients/${cid}/docs`, { headers: { Authorization: `Bearer ${t}` }, fields: { kind }, files: { file: f } });
      if (!r.ok) { const j = await r.json().catch(() => ({})); throw new Error(j?.detail?.texto || "Não foi possível enviar agora. Tente de novo."); }
      onMudou();
    } catch (e: any) { setErro(e?.message || "Não foi possível enviar agora."); } finally { setEnviando(null); }
  };
  const galeria = async (kind: string) => {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ["images"], quality: 0.7 });
    if (!r.canceled && r.assets?.[0]) { const a = r.assets[0]; enviar(kind, { uri: a.uri, name: a.fileName || "foto.jpg", mimeType: a.mimeType || "image/jpeg" }); }
  };
  const pdf = async (kind: string) => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true });
    if (!r.canceled && r.assets?.[0]) { const a = r.assets[0]; enviar(kind, { uri: a.uri, name: a.name, mimeType: a.mimeType || "application/pdf" }); }
  };
  const abrir = async (docId: string) => {
    const t = await getToken();
    const r = await fetch(`${API_URL}/api/office/clients/${cid}/docs/${docId}`, { headers: { Authorization: `Bearer ${t}` } });
    if (r.ok && Platform.OS === "web") window.open(URL.createObjectURL(await r.blob()), "_blank");
  };
  const apagar = (docId: string) => {
    const go = () => api(`/office/clients/${cid}/docs/${docId}`, { method: "DELETE" }).then(onMudou).catch(() => setErro("Não foi possível remover agora."));
    if (Platform.OS === "web") { if (window.confirm("Remover este arquivo?")) go(); }
    else Alert.alert("Remover arquivo", "Remover este arquivo do checklist?", [{ text: "Cancelar", style: "cancel" }, { text: "Remover", style: "destructive", onPress: go }]);
  };

  return (
    <View style={s.card} testID="ficha-documentos">
      <Text style={s.h}>Documentos e checklist</Text>
      <View style={s.progTop}><Text style={s.pct}>{checklist.pct}% concluído</Text><Text style={s.p}>{checklist.feitos} de {checklist.total} documentos</Text></View>
      <View style={s.trilho}><View style={[s.barra, { width: `${checklist.pct}%` }]} /></View>
      {erro ? <Text style={[s.p, { color: colors.error }]} testID="ficha-doc-erro">{erro}</Text> : null}
      {checklist.itens.map((it: any) => {
        const st = ST[it.status] || ST.pendente;
        return (
          <View key={it.kind} style={s.item} testID={`ficha-doc-${it.kind}`}>
            <View style={s.row}>
              <MaterialCommunityIcons name={(it.status === "pendente" && it.obrigatorio ? "alert-outline" : it.icone) as any} size={24} color={it.status === "pendente" && it.obrigatorio ? colors.warning : colors.brandPrimary} />
              <View style={{ flex: 1, minWidth: 0 }}>
                <Text style={s.t}>{it.nome}</Text>
                <Text style={s.p}>{it.arquivos.length ? `${it.arquivos.length} arquivo(s) · enviado em ${new Date(it.arquivos[0].created_at).toLocaleDateString("pt-BR")}` : "Pendente de envio"}</Text>
                <View style={[s.pill, { backgroundColor: st.bg }]}><Text style={[s.pillT, { color: st.fg }]}>{st.t}</Text></View>
              </View>
              {enviando === it.kind ? <ActivityIndicator color={colors.brandPrimary} /> : (
                <Pressable testID={`ficha-doc-${it.kind}-enviar`} onPress={() => setMenu(menu === it.kind ? null : it.kind)} style={s.btn} accessibilityRole="button">
                  <Text style={s.btnT}>{it.arquivos.length ? "Mais" : "Enviar"}</Text>
                </Pressable>
              )}
            </View>
            {it.arquivos.length ? null : <DocLampada kind={it.kind} nome={it.nome} testID={`ficha-lampada-${it.kind}`} />}
            {menu === it.kind ? (
              <View style={s.menu}>
                <Pressable testID={`ficha-doc-${it.kind}-foto`} onPress={() => { setMenu(null); setFoto(it.kind); }} style={s.op} accessibilityRole="button"><MaterialCommunityIcons name="camera-outline" size={20} color={colors.brandPrimary} /><Text style={s.opT}>Tirar foto</Text></Pressable>
                <Pressable testID={`ficha-doc-${it.kind}-galeria`} onPress={() => galeria(it.kind)} style={s.op} accessibilityRole="button"><MaterialCommunityIcons name="image-outline" size={20} color={colors.brandPrimary} /><Text style={s.opT}>Galeria</Text></Pressable>
                <Pressable testID={`ficha-doc-${it.kind}-pdf`} onPress={() => pdf(it.kind)} style={s.op} accessibilityRole="button"><MaterialCommunityIcons name="file-pdf-box" size={20} color={colors.brandPrimary} /><Text style={s.opT}>PDF</Text></Pressable>
              </View>
            ) : null}
            {menu === it.kind && it.arquivos.length ? it.arquivos.map((a: any) => (
              <View key={a.doc_id} style={s.arq}>
                <Text style={[s.p, { flex: 1 }]} numberOfLines={1}>{a.filename}</Text>
                {Platform.OS === "web" ? <Pressable testID={`ficha-arq-${a.doc_id}-ver`} onPress={() => abrir(a.doc_id)} style={s.ico} accessibilityLabel="Ver arquivo"><MaterialCommunityIcons name="eye-outline" size={20} color={colors.onSurface} /></Pressable> : null}
                {it.kind === "whatsapp" ? <Pressable testID={`ficha-arq-${a.doc_id}-classificar`} onPress={() => setClassif(classif === a.doc_id ? null : a.doc_id)} style={s.ico} accessibilityLabel="Classificar arquivo"><MaterialCommunityIcons name="tag-outline" size={20} color={colors.brandPrimary} /></Pressable> : null}
                <Pressable testID={`ficha-arq-${a.doc_id}-apagar`} onPress={() => apagar(a.doc_id)} style={s.ico} accessibilityLabel="Remover arquivo"><MaterialCommunityIcons name="trash-can-outline" size={20} color={colors.error} /></Pressable>
              </View>
            )) : null}
            {it.kind === "whatsapp" && menu === it.kind && classif ? (
              <View style={s.menu} testID="ficha-classificar">
                <Text style={s.p}>Guardar este arquivo como:</Text>
                {checklist.itens.filter((x: any) => x.kind !== "whatsapp").map((x: any) => (
                  <Pressable key={x.kind} testID={`ficha-classificar-${x.kind}`} onPress={() => classificar(classif, x.kind)} style={s.op} accessibilityRole="button"><Text style={s.opT}>{x.nome}</Text></Pressable>
                ))}
              </View>
            ) : null}
          </View>
        );
      })}
      <FotoGuiada visible={!!foto} titulo="o documento" onClose={() => setFoto(null)} onFoto={(f) => { const k = foto; if (k) enviar(k, f); }} />
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: 13, color: colors.muted, lineHeight: 18 },
  pct: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  progTop: { flexDirection: "row", justifyContent: "space-between", alignItems: "baseline", flexWrap: "wrap", gap: spacing.xs },
  trilho: { height: 8, borderRadius: 4, backgroundColor: colors.surfaceTertiary, overflow: "hidden" },
  barra: { height: 8, borderRadius: 4, backgroundColor: colors.brandPrimary },
  item: { gap: spacing.sm, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  pill: { alignSelf: "flex-start", marginTop: 4, paddingHorizontal: 10, paddingVertical: 2, borderRadius: 12 },
  pillT: { fontSize: 12, fontWeight: "700" },
  btn: { minHeight: 44, minWidth: 64, paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  menu: { flexDirection: "row", gap: spacing.xs, flexWrap: "wrap" },
  op: { flexGrow: 1, flexShrink: 1, maxWidth: "100%", flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 6, minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.brandTertiary },
  opT: { flexShrink: 1, fontSize: fontSize.sm, fontWeight: "700", color: colors.onBrandTertiary, textAlign: "center" },
  arq: { flexDirection: "row", alignItems: "center", gap: spacing.xs },
  ico: { width: 44, height: 44, alignItems: "center", justifyContent: "center" },
});
