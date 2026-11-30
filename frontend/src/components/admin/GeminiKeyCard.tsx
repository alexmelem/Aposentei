import { useCallback, useEffect, useState } from "react";
import { StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { PrimaryButton } from "../PrimaryButton";

type St = { configured: boolean; hint?: string; last_error?: string | null; last_error_at?: string | null; platform_model: string };

/** Equipe conecta a própria assinatura do Gemini (opcional). Sem ela ou se falhar, o app usa a IA da plataforma. */
export function GeminiKeyCard() {
  const [st, setSt] = useState<St | null>(null);
  const [key, setKey] = useState("");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const load = useCallback(() => { api<St>("/admin/ai/gemini-key").then(setSt).catch(() => {}); }, []);
  useEffect(load, [load]);
  const save = async () => {
    setBusy(true); setMsg(null);
    try { await api("/admin/ai/gemini-key", { method: "PUT", body: JSON.stringify({ api_key: key.trim() }) }); setKey(""); setMsg({ ok: true, t: "Chave testada e salva. O Gemini passa a ser usado primeiro." }); load(); }
    catch { setMsg({ ok: false, t: "A chave não funcionou. Confira no Google AI Studio e tente de novo." }); } finally { setBusy(false); }
  };
  const remove = async () => {
    setBusy(true); setMsg(null);
    try { await api("/admin/ai/gemini-key", { method: "DELETE" }); setMsg({ ok: true, t: "Gemini desconectado. O app usa só a IA da plataforma." }); load(); }
    catch { setMsg({ ok: false, t: "Não foi possível desconectar agora." }); } finally { setBusy(false); }
  };
  return (
    <View style={styles.card} testID="gemini-key-card">
      <Text style={styles.h}>Gemini próprio (opcional)</Text>
      <Text style={styles.muted}>IA da plataforma: {st?.platform_model || "Claude Sonnet 5.5"}. Se a equipe tiver assinatura do Gemini, cole aqui a chave do Google AI Studio. Se ela falhar ou acabar o limite, a IA da plataforma assume e a equipe é avisada.</Text>
      <Text style={styles.t} testID="gemini-key-status">{st?.configured ? `Conectado (chave ${st.hint || ""})` : "Não conectado"}</Text>
      {st?.last_error ? <Text style={[styles.muted, { color: colors.error }]} testID="gemini-key-error">Última falha: {st.last_error}</Text> : null}
      <TextInput testID="gemini-key-input" style={styles.input} value={key} onChangeText={setKey} autoCapitalize="none" autoCorrect={false} secureTextEntry
        placeholder="Chave da API do Gemini" placeholderTextColor={colors.muted} />
      <PrimaryButton testID="gemini-key-save" title="Testar e salvar" loading={busy} disabled={key.trim().length < 20} onPress={save} />
      {st?.configured ? <PrimaryButton testID="gemini-key-remove" title="Desconectar o Gemini" variant="outline" onPress={remove} /> : null}
      {msg ? <Text style={[styles.muted, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="gemini-key-msg">{msg.t}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  muted: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.sm, color: colors.onSurface, fontSize: fontSize.base },
});
