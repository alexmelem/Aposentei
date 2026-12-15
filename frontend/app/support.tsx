import { useCallback, useRef, useState } from "react";
import { ActivityIndicator, FlatList, Linking, Pressable, StyleSheet, Text, TextInput, View, AppState } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { router, useFocusEffect, useLocalSearchParams } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { ListenButton } from "@/src/components/ListenButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL } from "@/src/utils/api";

type Msg = { message_id: string; sender: "user" | "ai" | "team"; text: string; handoff?: boolean; interest?: "juridico" | "medico" | null; mode?: "chat" | "video" | null; created_at: string };

const LINKS: { label: string; icon: string; url?: string; rota?: string }[] = [
  { label: "Termos de Uso", icon: "file-document-outline", url: "/api/termos" },
  { label: "Privacidade", icon: "shield-lock-outline", url: "/api/privacidade" },
  { label: "Isenção de responsabilidade", icon: "scale-balance", url: "/api/isencao" },
  { label: "Meus dados de contato", icon: "card-account-phone-outline", rota: "/contact" },
  { label: "Excluir minha conta", icon: "account-remove-outline", url: "/api/excluir-conta" },
];

function TermosFormularios() {
  return (
    <View style={styles.links} testID="support-links">
      <Text style={styles.linksTitle}>Termos e formulários</Text>
      <View style={styles.linksRow}>
        {LINKS.map((l) => (
          <Pressable key={l.label} testID={`support-link-${l.icon}`} style={styles.link} accessibilityRole="link"
            onPress={() => (l.rota ? router.push(l.rota as any) : Linking.openURL(`${API_URL}${l.url}`))}>
            <MaterialCommunityIcons name={l.icon as any} size={20} color={colors.brandPrimary} />
            <Text style={styles.linkText}>{l.label}</Text>
          </Pressable>
        ))}
      </View>
    </View>
  );
}

const SUGGESTIONS = ["Qual benefício eu tenho direito?", "Quais documentos preciso?", "Como assino a procuração?"];

export default function Support() {
  const insets = useSafeAreaInsets();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const listRef = useRef<FlatList>(null);

  const { topic } = useLocalSearchParams<{ topic?: string }>();
  useFocusEffect(useCallback(() => {
    const load = () => api<Msg[]>("/support/chat").then((r) => setMsgs((m) => (m.some((x) => x.message_id.startsWith("tmp_")) ? m : r))).catch(() => {});
    load();
    const t = setInterval(() => { if (AppState.currentState === "active") load(); }, 8000);  // respostas da equipe aparecem sozinhas (só com o app em uso)
    return () => clearInterval(t);
  }, []));

  const send = useCallback(async (raw?: string) => {
    const t = (raw ?? text).trim();
    if (!t || sending) return;
    setSending(true); setText(""); setError(null);
    const temp: Msg = { message_id: `tmp_${Date.now()}`, sender: "user", text: t, created_at: new Date().toISOString() };
    setMsgs((m) => [...m, temp]);
    try {
      const r = await api<{ user: Msg; reply: Msg }>("/support/chat", { method: "POST", body: JSON.stringify({ text: t }) });
      setMsgs((m) => [...m.filter((x) => x.message_id !== temp.message_id), r.user, ...(r.reply ? [r.reply] : [])]);
    } catch (e: any) {
      setMsgs((m) => m.filter((x) => x.message_id !== temp.message_id));
      setText(t); setError(e?.message === "muitas_mensagens" ? "Muitas mensagens seguidas. Espere um minutinho." : "Não consegui responder agora. Tente de novo.");
    } finally { setSending(false); }
  }, [text, sending]);

  return (
    <View style={styles.root}>
      <ScreenHeader title={topic === "planos" ? "Dúvidas sobre a contratação" : "Atendimento"} />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <FlatList
          ref={listRef}
          data={msgs}
          keyExtractor={(m) => m.message_id}
          onContentSizeChange={() => listRef.current?.scrollToEnd({ animated: true })}
          contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, flexGrow: 1 }}
          ListHeaderComponent={<TermosFormularios />}
          ListEmptyComponent={
            <View style={styles.empty} testID="support-empty">
              <MaterialCommunityIcons name="robot-happy" size={56} color={colors.brandPrimary} />
              <Text style={styles.emptyTitle}>Olá! Sou a atendente virtual.</Text>
              <Text style={styles.emptyText}>Escreva sua dúvida ou toque em uma das perguntas abaixo.</Text>
              {SUGGESTIONS.map((s, i) => (
                <Pressable key={s} testID={`support-suggestion-${i}`} style={styles.chip} onPress={() => send(s)}>
                  <Text style={styles.chipText}>{s}</Text>
                </Pressable>
              ))}
            </View>
          }
          renderItem={({ item }) => (
            <View style={[styles.bubble, item.sender === "user" ? styles.mine : styles.theirs]} testID={`support-msg-${item.sender}`}>
              {item.sender === "team" ? <Text style={styles.teamLabel}>Equipe Aposentei!</Text> : null}
              <Text style={[styles.bubbleText, item.sender === "user" && { color: colors.onBrandPrimary }]}>{item.text}</Text>
              {item.sender === "ai" ? <ListenButton text={item.text} testID={`support-listen-${item.message_id}`} /> : null}
            </View>
          )}
          ListFooterComponent={sending ? <View style={[styles.bubble, styles.theirs]}><ActivityIndicator color={colors.brandPrimary} /></View> : null}
        />
        {error ? <Text style={styles.error} testID="support-error">{error}</Text> : null}
        <View style={[styles.inputBar, { paddingBottom: insets.bottom + spacing.sm }]}>
          <TextInput testID="support-input" style={styles.input} value={text} onChangeText={setText} placeholder="Escreva sua dúvida..." placeholderTextColor={colors.muted} multiline />
          <Pressable testID="support-send" onPress={() => send()} style={[styles.send, sending && { opacity: 0.6 }]} disabled={sending}>
            <MaterialCommunityIcons name="send" size={26} color={colors.onBrandPrimary} />
            <Text style={styles.sendText}>Enviar</Text>
          </Pressable>
        </View>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  links: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, marginBottom: spacing.sm },
  linksTitle: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  linksRow: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  link: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  linkText: { fontSize: 16, fontWeight: "700", color: colors.brandPrimary },
  teamLabel: { fontSize: 16, fontWeight: "800", color: colors.brandPrimary },
  root: { flex: 1, backgroundColor: colors.surface },
  empty: { alignItems: "center", gap: spacing.sm, marginTop: spacing.lg },
  emptyTitle: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  emptyText: { fontSize: fontSize.base, color: colors.muted, textAlign: "center", marginBottom: spacing.sm },
  chip: { minHeight: 52, justifyContent: "center", paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignSelf: "stretch" },
  chipText: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary, textAlign: "center" },
  bubble: { maxWidth: "88%", padding: spacing.md, borderRadius: radius.md, gap: spacing.sm },
  mine: { alignSelf: "flex-end", backgroundColor: colors.brandPrimary },
  theirs: { alignSelf: "flex-start", backgroundColor: colors.surfaceTertiary, alignItems: "flex-start" },
  bubbleText: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  handoff: { flexDirection: "row", gap: spacing.sm, alignItems: "center", minHeight: 48, paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: colors.success },
  handoffText: { color: colors.onBrandPrimary, fontSize: fontSize.base, fontWeight: "800" },
  error: { color: colors.error, textAlign: "center", fontSize: fontSize.base, fontWeight: "700", paddingHorizontal: spacing.md },
  inputBar: { flexDirection: "row", gap: spacing.sm, paddingHorizontal: spacing.md, paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.border, alignItems: "flex-end" },
  input: { flex: 1, minHeight: 64, maxHeight: 140, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, paddingVertical: spacing.sm, fontSize: fontSize.lg, color: colors.onSurface, backgroundColor: colors.surfaceSecondary },
  send: { minHeight: 64, paddingHorizontal: spacing.md, backgroundColor: colors.brandPrimary, borderRadius: radius.md, alignItems: "center", justifyContent: "center" },
  sendText: { color: colors.onBrandPrimary, fontSize: 16, fontWeight: "700" },
});
