import { useCallback, useEffect, useRef, useState } from "react";
import { FlatList, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useLocalSearchParams } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Msg = { message_id: string; sender: "user" | "lawyer"; text: string; created_at: string };

export default function Chat() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const insets = useSafeAreaInsets();
  const [msgs, setMsgs] = useState<Msg[]>([]);
  const [name, setName] = useState("Advogado");
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const listRef = useRef<FlatList>(null);

  const load = useCallback(async () => {
    try { setMsgs(await api<Msg[]>(`/chat/${id}`)); } catch {}
  }, [id]);

  useEffect(() => {
    load();
    api(`/lawyers/${id}`).then((l: any) => setName(l.name)).catch(() => {});
  }, [id, load]);

  const send = async () => {
    const t = text.trim();
    if (!t || sending) return;
    setSending(true); setText("");
    try { await api("/chat", { method: "POST", body: JSON.stringify({ lawyer_id: id, text: t }) }); await load(); }
    catch { setText(t); } finally { setSending(false); }
  };

  return (
    <View style={styles.root}>
      <ScreenHeader title={name} />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <FlatList
          ref={listRef}
          data={msgs}
          keyExtractor={(m) => m.message_id}
          onContentSizeChange={() => listRef.current?.scrollToEnd({ animated: true })}
          contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, flexGrow: 1 }}
          ListEmptyComponent={<Text style={styles.empty} testID="chat-empty">Escreva sua dúvida abaixo. O advogado vai responder.</Text>}
          renderItem={({ item }) => (
            <View style={[styles.bubble, item.sender === "user" ? styles.mine : styles.theirs]}>
              <Text style={[styles.bubbleText, item.sender === "user" && { color: colors.onBrandPrimary }]}>{item.text}</Text>
            </View>
          )}
        />
        <View style={[styles.inputBar, { paddingBottom: insets.bottom + spacing.sm }]}>
          <TextInput testID="chat-input" style={styles.input} value={text} onChangeText={setText} placeholder="Escreva aqui..." placeholderTextColor={colors.muted} multiline />
          <Pressable testID="chat-send" onPress={send} style={styles.send} disabled={sending}>
            <MaterialCommunityIcons name="send" size={26} color={colors.onBrandPrimary} />
            <Text style={styles.sendText}>Enviar</Text>
          </Pressable>
        </View>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  empty: { fontSize: fontSize.base, color: colors.muted, textAlign: "center", marginTop: spacing.xl },
  bubble: { maxWidth: "85%", padding: spacing.md, borderRadius: radius.md },
  mine: { alignSelf: "flex-end", backgroundColor: colors.brandPrimary },
  theirs: { alignSelf: "flex-start", backgroundColor: colors.surfaceTertiary },
  bubbleText: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  inputBar: { flexDirection: "row", gap: spacing.sm, paddingHorizontal: spacing.md, paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.border, alignItems: "flex-end" },
  input: { flex: 1, minHeight: 64, maxHeight: 140, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, paddingVertical: spacing.sm, fontSize: fontSize.lg, color: colors.onSurface, backgroundColor: colors.surfaceSecondary },
  send: { minHeight: 64, paddingHorizontal: spacing.md, backgroundColor: colors.brandPrimary, borderRadius: radius.md, alignItems: "center", justifyContent: "center" },
  sendText: { color: colors.onBrandPrimary, fontSize: 14, fontWeight: "700" },
});
