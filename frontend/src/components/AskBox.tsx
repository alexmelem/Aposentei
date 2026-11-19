import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { streamSSE } from "@/src/utils/stream";
import { MicButton } from "./MicButton";
import { ReportAnswer } from "./ReportAnswer";

/** Caixa para o cliente responder/perguntar à IA sobre a orientação mostrada. */
export function AskBox({ context, testID = "ask-box" }: { context: string; testID?: string }) {
  const [q, setQ] = useState("");
  const [items, setItems] = useState<{ q: string; a: string }[]>([]);
  const [busy, setBusy] = useState(false);

  const send = async (spoken?: string) => {
    const question = (spoken ?? q).trim();
    if (!question || busy) return;
    setQ(""); setBusy(true);
    const idx = items.length;
    setItems((x) => [...x, { q: question, a: "" }]);
    const history = items.map((x) => `Cliente: ${x.q}\nVocê: ${x.a}`).join("\n");
    try {
      await streamSSE("/ai/ask", { question, context: `Orientação que você deu ao cliente:\n${context}\n${history}` },
        (d) => setItems((x) => x.map((it, i) => (i === idx ? { ...it, a: it.a + d } : it))));
    } catch {
      setItems((x) => x.map((it, i) => (i === idx ? { ...it, a: "Não consegui responder agora. Tente de novo." } : it)));
    } finally { setBusy(false); }
  };

  return (
    <View style={styles.wrap} testID={testID}>
      <Text style={styles.h}>Quer responder ou perguntar algo?</Text>
      <Text style={styles.hint}>Escreva abaixo ou toque em “Responder falando”.</Text>
      {items.map((it, i) => (
        <View key={i} style={{ gap: 6 }}>
          <Text style={styles.q}>Você: {it.q}</Text>
          {it.a ? <Text style={styles.a} testID={`${testID}-answer-${i}`}>{it.a.replace(/\*\*/g, "")}</Text> : <ActivityIndicator color={colors.brandPrimary} />}
          {it.a && !(busy && i === items.length - 1) ? <ReportAnswer screen="Perguntas sobre a orientação" content={`Pergunta: ${it.q}\nResposta: ${it.a}`} testID={`${testID}-report-${i}`} /> : null}
        </View>
      ))}
      <View style={styles.row}>
        <TextInput testID={`${testID}-input`} style={styles.input} value={q} onChangeText={setQ} placeholder="Escreva aqui..." placeholderTextColor={colors.muted}
          multiline onSubmitEditing={() => send()} />
        <Pressable testID={`${testID}-send`} onPress={() => send()} disabled={!q.trim() || busy} accessibilityLabel="Enviar"
          style={[styles.send, (!q.trim() || busy) && { opacity: 0.5 }]}>
          <MaterialCommunityIcons name="send" size={26} color={colors.onBrandPrimary} />
        </Pressable>
      </View>
      <MicButton testID={`${testID}-mic`} onText={(t) => send(t)} />
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  hint: { fontSize: fontSize.sm, color: colors.muted },
  q: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  a: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-end" },
  input: { flex: 1, minHeight: 52, maxHeight: 140, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, paddingVertical: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface },
  send: { width: 52, height: 52, borderRadius: 26, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
});
