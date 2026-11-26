import { useState } from "react";
import { ActivityIndicator, Linking, StyleSheet, Text, TextInput, View } from "react-native";
import { useLocalSearchParams } from "expo-router";
import { KeyboardAwareScrollView } from "react-native-keyboard-controller";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Advogado: a IA escreve um rascunho de petição a partir da conversa e dos documentos do cliente; o advogado revisa e salva. */
export default function LawyerPetition() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const insets = useSafeAreaInsets();
  const [text, setText] = useState("");
  const [busy, setBusy] = useState<"draft" | "save" | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const hasPh = /\[\s*preencher/i.test(text);

  const draft = async () => {
    setBusy("draft"); setMsg(null);
    try { const r = await api<{ text: string }>(`/lawyer/clients/${id}/petition-draft`, { method: "POST" }); setText(r.text); setMsg({ ok: true, t: "Rascunho pronto. Revise tudo antes de salvar." }); }
    catch { setMsg({ ok: false, t: "A IA não conseguiu escrever agora. Tente de novo em instantes." }); } finally { setBusy(null); }
  };
  const save = async () => {
    setBusy("save"); setMsg(null);
    try {
      const r = await api<{ url: string; drive: boolean }>(`/lawyer/clients/${id}/petition`, { method: "POST", body: JSON.stringify({ text }) });
      setMsg({ ok: true, t: r.drive ? "Petição salva em Word (.docx) na pasta do cliente e no Google Drive." : "Petição salva em Word (.docx) na pasta do cliente." });
      Linking.openURL(r.url);
    } catch { setMsg({ ok: false, t: "Não foi possível salvar. Confira se o texto tem pelo menos 200 caracteres." }); } finally { setBusy(null); }
  };

  return (
    <View style={[styles.root, { paddingBottom: insets.bottom }]}>
      <ScreenHeader title="Petição com IA" />
      <KeyboardAwareScrollView contentContainerStyle={styles.body} bottomOffset={24} keyboardShouldPersistTaps="handled" testID="petition-screen">
        <Text style={styles.lead}>A IA lê a análise, a conversa com o cliente e os documentos enviados, e escreve um rascunho. Você revisa, completa e assina.</Text>
        <PrimaryButton testID="petition-draft" title={text ? "Gerar de novo" : "Gerar rascunho"} variant={text ? "outline" : undefined} loading={busy === "draft"} disabled={!!busy} onPress={draft} />
        {busy === "draft" ? (
          <View style={styles.wait}><ActivityIndicator color={colors.brandPrimary} /><Text style={styles.small}>Lendo a conversa e os documentos… pode levar até 1 minuto.</Text></View>
        ) : null}
        {msg ? <Text style={[styles.msg, { color: msg.ok ? colors.success : colors.error }]} testID="petition-msg">{msg.t}</Text> : null}
        {text ? (<>
          {hasPh ? <Text style={styles.warn} testID="petition-placeholder-warn">Ainda há trechos [preencher]. Complete antes de protocolar.</Text> : null}
          <TextInput testID="petition-text" style={styles.input} value={text} onChangeText={setText} multiline textAlignVertical="top" />
          <PrimaryButton testID="petition-save" title="Salvar em Word" loading={busy === "save"} disabled={!!busy || text.trim().length < 200} onPress={save} />
          {msg && busy === null && text ? <Text style={[styles.msg, { color: msg.ok ? colors.success : colors.error }]} testID="petition-msg-bottom">{msg.t}</Text> : null}
          <Text style={styles.small}>O arquivo Word fica na pasta do cliente, só para você e a equipe. O cliente não vê.</Text>
        </>) : null}
      </KeyboardAwareScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  body: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl },
  lead: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  wait: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21, flexShrink: 1 },
  msg: { fontSize: fontSize.sm, fontWeight: "700", lineHeight: 21 },
  warn: { fontSize: fontSize.sm, fontWeight: "700", color: colors.warning },
  input: { minHeight: 420, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, padding: spacing.md, fontSize: fontSize.base, lineHeight: 26, color: colors.onSurface },
});
