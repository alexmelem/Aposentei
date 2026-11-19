import { useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ListenButton } from "@/src/components/ListenButton";
import { ReportAnswer } from "@/src/components/ReportAnswer";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Outras formas de entender uma pergunta: ouvir, explicar mais fácil, exemplo e pedir ajuda nesta pergunta. */
export function UnderstandTools({ text, extra, helpStep, testID = "understand" }: { text: string; extra?: string; helpStep: string; testID?: string }) {
  const [busy, setBusy] = useState<string | null>(null);
  const [out, setOut] = useState<{ mode: string; texto: string } | null>(null);
  const [err, setErr] = useState(false);

  const explain = async (mode: "simples" | "exemplo") => {
    setBusy(mode); setErr(false);
    try { const r = await api<{ texto: string }>("/ai/explain", { method: "POST", body: JSON.stringify({ text, mode }) }); setOut({ mode, texto: r.texto }); }
    catch { setErr(true); } finally { setBusy(null); }
  };

  return (
    <View style={styles.wrap} testID={testID}>
      <Text style={styles.title}>Não entendeu? Escolha uma ajuda:</Text>
      <ListenButton text={text + (extra ? ". " + extra : "")} testID={`${testID}-listen`} />
      <View style={styles.row}>
        <Tool testID={`${testID}-simple`} icon="lightbulb-on" label="Explicar mais fácil" busy={busy === "simples"} onPress={() => explain("simples")} />
        <Tool testID={`${testID}-example`} icon="account-voice" label="Ver um exemplo" busy={busy === "exemplo"} onPress={() => explain("exemplo")} />
      </View>
      {out ? (
        <View style={styles.answer} testID={`${testID}-answer`} accessibilityLiveRegion="polite">
          <Text style={styles.answerLabel}>{out.mode === "exemplo" ? "Exemplo" : "Explicando de outro jeito"}</Text>
          <Text style={styles.answerText}>{out.texto}</Text>
          <ReportAnswer screen="Explicação" content={out.texto} testID="understand-report" />
          <ListenButton text={out.texto} testID={`${testID}-answer-listen`} />
        </View>
      ) : null}
      {err ? <Text style={styles.err}>Não consegui explicar agora. Use o botão “Preciso de ajuda” abaixo.</Text> : null}
    </View>
  );
}

function Tool({ icon, label, onPress, busy, testID }: { icon: any; label: string; onPress: () => void; busy: boolean; testID: string }) {
  return (
    <Pressable testID={testID} onPress={onPress} disabled={busy} style={styles.tool} accessibilityRole="button" accessibilityLabel={label}>
      {busy ? <ActivityIndicator color={colors.brandPrimary} /> : <MaterialCommunityIcons name={icon} size={26} color={colors.brandPrimary} />}
      <Text style={styles.toolText}>{label}</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  title: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  row: { flexDirection: "row", gap: spacing.sm },
  tool: { flex: 1, minHeight: 64, alignItems: "center", justifyContent: "center", gap: 4, padding: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  toolText: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary, textAlign: "center" },
  answer: { gap: 6, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandTertiary, alignItems: "flex-start" },
  answerLabel: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onBrandTertiary },
  answerText: { fontSize: fontSize.lg, color: colors.onSurface, lineHeight: 30 },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600" },
});
