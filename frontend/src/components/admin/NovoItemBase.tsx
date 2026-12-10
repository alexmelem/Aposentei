import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import * as DocumentPicker from "expo-document-picker";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { API_URL, api, getToken } from "@/src/utils/api";
import { uploadForm } from "@/src/utils/upload";

const CAMPOS: Record<string, [string, string, boolean][]> = {
  tese: [["enunciado", "Texto da tese ou decisão (o que afirma)", true], ["requisitos", "Requisitos para aplicar", true], ["nao_afirma", "O que não afirma (limites)", true],
    ["ato_fundamento", "Norma de fundamento (código AT-xx da base)", false], ["ato_fundamento_texto", "Norma citada na decisão (texto)", false], ["data", "Data da decisão (AAAA-MM-DD)", false], ["orgao", "Tribunal ou órgão", false], ["numero_decisao", "Processo, tema ou súmula", false]],
  ato: [["numero", "Número", false], ["data", "Data do ato (AAAA-MM-DD)", false], ["vigencia_inicio", "Início da vigência (AAAA-MM-DD)", false], ["fonte", "Fonte oficial", false],
    ["observacao", "O que regula", true]],
};

/** Incluir tese, decisão ou norma nova, digitando ou lendo o anexo (PDF ou foto da decisão). Entra pendente de aprovação. */
export function NovoItemBase({ onCriado }: { onCriado: (codigo: string, tipo: string) => void }) {
  const [aberto, setAberto] = useState(false);
  const [tipo, setTipo] = useState<"tese" | "ato">("tese");
  const [titulo, setTitulo] = useState("");
  const [f, setF] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);

  const anexo = async () => {
    const r = await DocumentPicker.getDocumentAsync({ type: ["application/pdf", "image/*"], copyToCacheDirectory: true });
    if (r.canceled || !r.assets?.[0]) return;
    const a = r.assets[0];
    setBusy("anexo"); setMsg(null);
    try {
      const t = await getToken();
      const res = await uploadForm(`${API_URL}/api/admin/base-curada/anexo`, { headers: { Authorization: `Bearer ${t}` }, fields: { tipo }, files: { file: { uri: a.uri, name: a.name, mimeType: a.mimeType || "application/pdf" } } });
      const j = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(j?.detail?.texto || "Não foi possível ler o anexo.");
      const c = j.campos || {};
      setTitulo(c.titulo || titulo);
      setF({ ...f, ...c, numero_decisao: c.numero && tipo === "tese" ? c.numero : f.numero_decisao || "" });
      setMsg({ ok: true, t: "Anexo lido. Confira os campos antes de incluir." });
    } catch (e: any) { setMsg({ ok: false, t: e?.message || "Não foi possível ler o anexo." }); } finally { setBusy(""); }
  };
  const incluir = async () => {
    setBusy("incluir"); setMsg(null);
    try {
      const r = await api<any>("/admin/base-curada/novo", { method: "POST", body: JSON.stringify({ tipo, titulo, campos: f }) });
      setMsg({ ok: true, t: `Incluído como ${r.codigo}. Agora avalie e autorize na lista.` });
      setTitulo(""); setF({});
      onCriado(r.codigo, tipo);
    } catch (e: any) { let m = String(e?.message || "Não foi possível incluir."); try { m = JSON.parse(m).texto || m; } catch {} setMsg({ ok: false, t: m }); } finally { setBusy(""); }
  };

  if (!aberto) return (
    <Pressable testID="curadoria-novo" onPress={() => setAberto(true)} style={s.abrir} accessibilityRole="button">
      <MaterialCommunityIcons name="plus-circle-outline" size={22} color={colors.brandPrimary} />
      <Text style={s.abrirT}>Incluir tese, decisão ou norma (também por anexo)</Text>
    </Pressable>
  );
  return (
    <View style={s.card} testID="curadoria-novo-form">
      <Text style={s.h}>Incluir na base</Text>
      <View style={s.row}>
        {([["tese", "Tese ou decisão"], ["ato", "Lei ou norma"]] as const).map(([k, t]) => (
          <Pressable key={k} testID={`curadoria-novo-tipo-${k}`} onPress={() => setTipo(k)} style={[s.chip, tipo === k && s.chipOn]} accessibilityRole="button">
            <Text style={[s.chipT, tipo === k && { color: colors.onBrandPrimary }]}>{t}</Text>
          </Pressable>
        ))}
      </View>
      <Pressable testID="curadoria-novo-anexo" onPress={anexo} disabled={!!busy} style={s.anexo} accessibilityRole="button">
        {busy === "anexo" ? <ActivityIndicator color={colors.brandPrimary} /> : <MaterialCommunityIcons name="paperclip" size={20} color={colors.brandPrimary} />}
        <Text style={s.abrirT}>{busy === "anexo" ? "Lendo o anexo..." : "Anexar a decisão ou norma (PDF ou foto) e preencher sozinho"}</Text>
      </Pressable>
      <Text style={s.lbl}>Título</Text>
      <TextInput testID="curadoria-novo-titulo" value={titulo} onChangeText={setTitulo} style={s.input} placeholder="Ex.: Tema 1.031 do STJ — vigilante" placeholderTextColor={colors.muted} />
      {CAMPOS[tipo].map(([k, rot, longo]) => (
        <View key={k} style={{ gap: 4 }}>
          <Text style={s.lbl}>{rot}</Text>
          <TextInput testID={`curadoria-novo-${k}`} value={f[k] || ""} onChangeText={(v) => setF({ ...f, [k]: v })} multiline={longo}
            style={[s.input, longo && { minHeight: 96, textAlignVertical: "top" }]} placeholderTextColor={colors.muted} placeholder="A preencher" />
        </View>
      ))}
      {msg ? <Text style={[s.p, { color: msg.ok ? colors.success : colors.error }]} testID="curadoria-novo-msg">{msg.t}</Text> : null}
      <View style={s.row}>
        <Pressable testID="curadoria-novo-incluir" onPress={incluir} disabled={!!busy || titulo.trim().length < 3} style={[s.btn, titulo.trim().length < 3 && { opacity: 0.5 }]} accessibilityRole="button">
          {busy === "incluir" ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={s.btnT}>Incluir para avaliação</Text>}
        </Pressable>
        <Pressable testID="curadoria-novo-fechar" onPress={() => setAberto(false)} style={s.btnO} accessibilityRole="button"><Text style={s.btnOT}>Fechar</Text></Pressable>
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  lbl: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, paddingHorizontal: spacing.sm, paddingVertical: spacing.xs, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  chip: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: 22, borderWidth: 1, borderColor: colors.border, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  abrir: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 52, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderStyle: "dashed", borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  abrirT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary, flexShrink: 1 },
  anexo: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 52, paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandTertiary },
  btn: { minHeight: 48, paddingHorizontal: spacing.lg, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnT: { color: colors.onBrandPrimary, fontWeight: "800", fontSize: fontSize.sm },
  btnO: { minHeight: 48, paddingHorizontal: spacing.lg, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnOT: { color: colors.brandPrimary, fontWeight: "800", fontSize: fontSize.sm },
});
