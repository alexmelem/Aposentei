import { useCallback, useEffect, useState } from "react";
import { StyleSheet, Switch, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { PrimaryButton } from "../PrimaryButton";

type St = { configured: boolean; ativo?: boolean; modelos?: { simples: string; dificil: string; imagem: string }; hint?: string; last_error?: string | null; last_error_at?: string | null; platform_model: string };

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
    try { await api("/admin/ai/gemini-key", { method: "PUT", body: JSON.stringify({ api_key: key.trim() }) }); setKey(""); setMsg({ ok: true, t: "Chave testada e salva. O Gemini passa a ser a IA principal; a IA da Emergent entra sozinha se ele falhar ou atingir o limite." }); load(); }
    catch { setMsg({ ok: false, t: "A chave não funcionou. Confira no Google AI Studio e tente de novo." }); } finally { setBusy(false); }
  };
  const toggle = async (ativo: boolean) => {
    setBusy(true); setMsg(null);
    try { await api("/admin/ai/gemini-ativo", { method: "PUT", body: JSON.stringify({ ativo }) }); setMsg({ ok: true, t: ativo ? "Gemini ligado como IA principal." : "Gemini desligado: o app usa só a IA da Emergent." }); load(); }
    catch { setMsg({ ok: false, t: "Não foi possível mudar agora." }); } finally { setBusy(false); }
  };
  const remove = async () => {
    setBusy(true); setMsg(null);
    try { await api("/admin/ai/gemini-key", { method: "DELETE" }); setMsg({ ok: true, t: "Gemini desconectado. O app usa só a IA da plataforma." }); load(); }
    catch { setMsg({ ok: false, t: "Não foi possível desconectar agora." }); } finally { setBusy(false); }
  };
  return (
    <View style={styles.card} testID="gemini-key-card">
      <Text style={styles.h}>Gemini próprio (opcional)</Text>
      <Text style={styles.muted}>Com a chave do Google AI Studio da equipe, o Gemini é a IA principal (leituras, chat, peças e imagens). A IA da Emergent ({st?.platform_model || "Claude Sonnet 5.5"}) fica de reserva: entra sozinha quando o Gemini falhar ou atingir o limite, e a equipe é avisada. Depois de uma falha, o app usa a reserva por 5 minutos antes de tentar o Gemini de novo.</Text>
      <Text style={styles.t} testID="gemini-key-status">{st?.configured ? `Conectado (chave ${st.hint || ""})` : "Não conectado"}</Text>
      {st?.last_error ? <Text style={[styles.muted, { color: colors.error }]} testID="gemini-key-error">Última falha: {st.last_error}</Text> : null}
      <TextInput testID="gemini-key-input" style={styles.input} value={key} onChangeText={setKey} autoCapitalize="none" autoCorrect={false} secureTextEntry
        placeholder="Chave da API do Gemini" placeholderTextColor={colors.muted} />
      <PrimaryButton testID="gemini-key-save" title="Testar e salvar" loading={busy} disabled={key.trim().length < 20} onPress={save} />
      {st?.configured ? (
        <View style={styles.row}>
          <View style={{ flex: 1 }}>
            <Text style={styles.t}>Usar o Gemini como IA principal</Text>
            <Text style={styles.muted}>Leitura, chat e textos curtos: {st.modelos?.simples}. Peças e relatórios: {st.modelos?.dificil}. Imagens: {st.modelos?.imagem}. Só entra quando a IA da Emergent falhar.</Text>
          </View>
          <Switch testID="gemini-ativo" value={st.ativo !== false} onValueChange={toggle} disabled={busy} />
        </View>
      ) : null}
      {st?.configured ? <PrimaryButton testID="gemini-key-remove" title="Desconectar o Gemini" variant="outline" onPress={remove} /> : null}
      {msg ? <Text style={[styles.muted, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="gemini-key-msg">{msg.t}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  muted: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 21 },
  input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.sm, color: colors.onSurface, fontSize: fontSize.base },
});
