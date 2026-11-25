import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { PrimaryButton } from "@/src/components/PrimaryButton";

type Row = { user_id: string; name?: string; email?: string; last: string; at: string; waiting: boolean };
type Msg = { message_id: string; sender: string; text: string; created_at: string };

/** Equipe responde as dúvidas sobre os planos (a IA responde antes; quando a equipe entra, a IA espera 30 minutos). */
export function SupportChatsPanel({ bottom }: { bottom: number }) {
  const [rows, setRows] = useState<Row[] | null>(null);
  const [open, setOpen] = useState<Row | null>(null);
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(async () => { try { setRows(await api<Row[]>("/admin/support-chats")); } catch { setRows([]); } }, []);
  useEffect(() => { load(); }, [load]);
  const openChat = useCallback(async (r: Row) => { setOpen(r); setErr(null); try { setMsgs(await api<Msg[]>(`/admin/support-chats/${r.user_id}`)); } catch { setMsgs([]); } }, []);
  const send = async () => {
    if (!open || !text.trim()) return;
    setBusy(true); setErr(null);
    try { await api(`/admin/support-chats/${open.user_id}`, { method: "POST", body: JSON.stringify({ text: text.trim() }) }); setText(""); await openChat(open); load(); }
    catch { setErr("Não foi possível enviar."); } finally { setBusy(false); }
  };
  if (open) return (
    <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: bottom + spacing.xl }} keyboardShouldPersistTaps="handled" testID="support-admin-chat">
      <PrimaryButton testID="support-admin-back" title="← Voltar para a lista" variant="outline" onPress={() => { setOpen(null); load(); }} />
      <Text style={styles.h}>{open.name || open.email || "Cliente"}</Text>
      {msgs.map((m) => (
        <View key={m.message_id} style={[styles.bubble, m.sender === "user" ? styles.other : styles.me]}>
          <Text style={styles.who}>{m.sender === "user" ? "Cliente" : m.sender === "team" ? "Equipe" : "IA"}</Text>
          <Text style={styles.t}>{m.text}</Text>
        </View>
      ))}
      <TextInput testID="support-admin-input" style={styles.input} value={text} onChangeText={setText} multiline placeholder="Responder como equipe" placeholderTextColor={colors.muted} maxLength={2000} />
      {err ? <Text style={styles.err}>{err}</Text> : null}
      <PrimaryButton testID="support-admin-send" title="Enviar resposta" loading={busy} disabled={!text.trim()} onPress={send} />
    </ScrollView>
  );
  return (
    <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: bottom + spacing.xl }} refreshControl={<RefreshControl refreshing={false} onRefresh={load} tintColor={colors.brandPrimary} />}>
      {!rows ? <ActivityIndicator color={colors.brandPrimary} /> : !rows.length ? <Text style={styles.t}>Nenhuma dúvida ainda.</Text> : rows.map((r) => (
        <Pressable key={r.user_id} testID={`support-admin-row-${r.user_id}`} onPress={() => openChat(r)} style={[styles.row, r.waiting && { borderColor: colors.warning }]}>
          <Text style={styles.b}>{r.name || r.email || "Cliente"}{r.waiting ? "  • aguardando equipe" : ""}</Text>
          <Text style={styles.small} numberOfLines={2}>{r.last}</Text>
        </Pressable>
      ))}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface },
  b: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
  who: { fontSize: 13, fontWeight: "800", color: colors.brandPrimary },
  row: { gap: 4, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, minHeight: 56 },
  bubble: { maxWidth: "88%", padding: spacing.sm, borderRadius: radius.md, gap: 2 },
  me: { alignSelf: "flex-end", backgroundColor: colors.surfaceSecondary },
  other: { alignSelf: "flex-start", borderWidth: 1, borderColor: colors.border },
  input: { minHeight: 80, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, padding: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, textAlignVertical: "top" },
  err: { color: colors.error, fontWeight: "700" },
});
