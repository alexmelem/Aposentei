import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useFocusEffect } from "expo-router";
import * as Clipboard from "expo-clipboard";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const KINDS = [
  { key: "textos", label: "Textos do app", icon: "format-text", ph: "Ex.: deixe a tela inicial mais animada e convidativa para idosos" },
  { key: "perguntas", label: "Perguntas da análise", icon: "clipboard-list", ph: "Ex.: melhore as perguntas do BPC sobre renda da família" },
  { key: "melhoria", label: "Melhoria do app", icon: "lightbulb-on", ph: "Ex.: quero que o cliente receba lembrete no WhatsApp antes da perícia" },
] as const;
const STATUS: Record<string, { label: string; color: string }> = {
  rascunho: { label: "Rascunho", color: colors.warning },
  publicado: { label: "Publicado", color: colors.success },
  aprovado: { label: "Aprovado", color: colors.success },
  descartado: { label: "Descartado", color: colors.muted },
};
const FIELD_LABEL: Record<string, string> = {
  welcome_title: "Título da tela inicial", welcome_text: "Texto da tela inicial", help_message: "Mensagem de ajuda", resumo: "Resumo",
  orientacoes: "Orientações para a IA da análise", perguntas_sugeridas: "Perguntas sugeridas", titulo: "Título", especificacao: "Especificação",
  prompt: "Prompt pronto para o Emergent", como_aplicar: "Como aplicar", riscos: "Cuidados",
};

/** Estúdio IA: a IA gera rascunhos (textos, perguntas, melhorias + prompt) e o admin aprova. */
export function AiStudioPanel({ bottom }: { bottom: number }) {
  const [kind, setKind] = useState<string>("textos");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const [drafts, setDrafts] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [copied, setCopied] = useState<string | null>(null);

  const load = useCallback(async () => { setLoading(true); try { setDrafts(await api("/admin/ai-studio/drafts")); } catch {} finally { setLoading(false); } }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const generate = async () => {
    if (text.trim().length < 3) return setErr("Descreva o que você quer.");
    setErr(null); setBusy(true);
    try { const d = await api<any>("/admin/ai-studio/generate", { method: "POST", body: JSON.stringify({ kind, instruction: text.trim() }) }); setDrafts((x) => [d, ...x]); setText(""); }
    catch { setErr("A IA não conseguiu gerar agora. Tente de novo."); } finally { setBusy(false); }
  };
  const act = async (id: string, action: "publicar" | "descartar") => {
    try { await api(`/admin/ai-studio/drafts/${id}/${action}`, { method: "POST" }); load(); } catch { setErr("Não foi possível concluir."); }
  };
  const copy = async (k: string, v: string) => { await Clipboard.setStringAsync(v); setCopied(k); };
  const cur = KINDS.find((k) => k.key === kind)!;

  return (
    <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: bottom + spacing.xl }} keyboardShouldPersistTaps="handled"
      refreshControl={<RefreshControl refreshing={loading} onRefresh={load} tintColor={colors.brandPrimary} />}>
      <View style={styles.card} testID="studio-form">
        <Text style={styles.h}>O que a IA deve criar?</Text>
        <View style={styles.chips}>
          {KINDS.map((k) => (
            <Pressable key={k.key} testID={`studio-kind-${k.key}`} onPress={() => setKind(k.key)} style={[styles.chip, kind === k.key && styles.chipOn]}>
              <MaterialCommunityIcons name={k.icon as any} size={20} color={kind === k.key ? colors.onBrandPrimary : colors.brandPrimary} />
              <Text style={[styles.chipText, kind === k.key && { color: colors.onBrandPrimary }]}>{k.label}</Text>
            </Pressable>
          ))}
        </View>
        <TextInput testID="studio-input" style={styles.input} value={text} onChangeText={setText} placeholder={cur.ph} placeholderTextColor={colors.muted} multiline />
        {err ? <Text style={styles.err}>{err}</Text> : null}
        <PrimaryButton testID="studio-generate" title="Gerar rascunho com IA" onPress={generate} loading={busy} icon={<MaterialCommunityIcons name="auto-fix" size={22} color={colors.onBrandPrimary} />} />
        <Text style={styles.muted}>Nada muda para os clientes até você tocar em Publicar.</Text>
      </View>

      {busy ? <ActivityIndicator color={colors.brandPrimary} /> : null}
      {!drafts.length ? <Text style={styles.muted} testID="studio-empty">Nenhum rascunho ainda.</Text> : null}
      {drafts.map((d) => {
        const st = STATUS[d.status] || STATUS.rascunho;
        return (
          <View key={d.draft_id} style={styles.card} testID={`studio-draft-${d.draft_id}`}>
            <View style={styles.row}>
              <Text style={[styles.h, { flex: 1 }]}>{KINDS.find((k) => k.key === d.kind)?.label}</Text>
              <View style={[styles.pill, { backgroundColor: st.color }]}><Text style={styles.pillText}>{st.label}</Text></View>
            </View>
            <Text style={styles.muted}>Pedido: {d.instruction}</Text>
            {Object.entries(d.output || {}).map(([k, v]: any) => {
              const val = Array.isArray(v) ? v.map((x: any, i: number) => `${i + 1}. ${x}`).join("\n") : String(v);
              return (
                <View key={k} style={styles.field}>
                  <Text style={styles.label}>{FIELD_LABEL[k] || k}</Text>
                  <Text style={styles.value} selectable>{val}</Text>
                  {k === "prompt" ? <PrimaryButton testID={`studio-copy-prompt-${d.draft_id}`} title={copied === d.draft_id ? "Prompt copiado!" : "Copiar prompt"} variant="outline" onPress={() => copy(d.draft_id, val)} /> : null}
                </View>
              );
            })}
            {d.status === "rascunho" ? (
              <View style={styles.row}>
                <View style={{ flex: 1 }}><PrimaryButton testID={`studio-publish-${d.draft_id}`} title={d.kind === "melhoria" ? "Aprovar" : "Publicar"} onPress={() => act(d.draft_id, "publicar")} /></View>
                <View style={{ flex: 1 }}><PrimaryButton testID={`studio-discard-${d.draft_id}`} title="Descartar" variant="outline" onPress={() => act(d.draft_id, "descartar")} /></View>
              </View>
            ) : null}
          </View>
        );
      })}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  card: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  chips: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  chip: { flexDirection: "row", gap: 6, alignItems: "center", minHeight: 44, paddingHorizontal: 12, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  chipOn: { backgroundColor: colors.brandPrimary },
  chipText: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  input: { minHeight: 96, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, padding: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface, textAlignVertical: "top" },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700" },
  muted: { fontSize: fontSize.sm, color: colors.muted },
  pill: { paddingHorizontal: 10, paddingVertical: 4, borderRadius: radius.sm },
  pillText: { color: colors.onBrandPrimary, fontSize: fontSize.sm, fontWeight: "800" },
  field: { gap: 4, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.sm },
  label: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  value: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
});
