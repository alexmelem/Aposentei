import { useState } from "react";
import { Modal, Platform, Pressable, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "./PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const MOTIVOS = ["Ofensiva ou imprópria", "Informação errada", "Outro motivo"];

/** Botão "Denunciar resposta" para respostas geradas automaticamente (exigência da Play Store). */
export function ReportAnswer({ screen, content, testID = "report-answer" }: { screen: string; content: string; testID?: string }) {
  const [open, setOpen] = useState(false);
  const insets = useSafeAreaInsets();
  const bottom = Math.max(insets.bottom, Platform.OS === "android" ? 56 : 0);
  const [motivo, setMotivo] = useState<string | null>(null);
  const [extra, setExtra] = useState("");
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const close = () => { setOpen(false); setMotivo(null); setExtra(""); setErr(null); };
  const send = async () => {
    if (!motivo) return setErr("Escolha um motivo.");
    setBusy(true); setErr(null);
    try {
      await api("/ai/report", { method: "POST", body: JSON.stringify({ screen, content: content.slice(0, 4000), motivo: extra.trim() ? `${motivo}: ${extra.trim()}` : motivo }) });
      setSent(true); close();
    } catch { setErr("Não foi possível enviar. Tente de novo."); } finally { setBusy(false); }
  };

  if (!content?.trim()) return null;
  return (
    <>
      {sent ? (
        <Text style={styles.sent} testID={`${testID}-sent`}>Obrigado! Recebemos sua denúncia e nossa equipe vai analisar.</Text>
      ) : (
        <Pressable testID={testID} onPress={() => setOpen(true)} style={styles.link} accessibilityRole="button" accessibilityLabel="Denunciar resposta" hitSlop={8}>
          <MaterialCommunityIcons name="flag-outline" size={20} color={colors.muted} />
          <Text style={styles.linkT}>Denunciar resposta</Text>
        </Pressable>
      )}
      <Modal visible={open} transparent animationType="slide" statusBarTranslucent navigationBarTranslucent onRequestClose={close}>
        <KeyboardAvoidingView behavior="padding" style={styles.backdrop}>
          <View style={[styles.sheet, { paddingBottom: bottom + spacing.md }]} testID={`${testID}-sheet`}>
            <Text style={styles.h}>Denunciar resposta</Text>
            <Text style={styles.t}>Algo nesta resposta está errado ou é ofensivo? Conte para nós.</Text>
            {MOTIVOS.map((m, i) => (
              <Pressable key={m} testID={`${testID}-motivo-${i}`} onPress={() => { setMotivo(m); setErr(null); }} style={[styles.opt, motivo === m && styles.optOn]} accessibilityRole="radio" accessibilityState={{ selected: motivo === m }}>
                <MaterialCommunityIcons name={motivo === m ? "radiobox-marked" : "radiobox-blank"} size={26} color={colors.brandPrimary} />
                <Text style={styles.optT}>{m}</Text>
              </Pressable>
            ))}
            <TextInput testID={`${testID}-extra`} style={styles.input} value={extra} onChangeText={setExtra} placeholder="Quer explicar? (opcional)" placeholderTextColor={colors.muted} multiline maxLength={400} />
            {err ? <Text style={styles.err}>{err}</Text> : null}
            <PrimaryButton testID={`${testID}-send`} title="Enviar denúncia" onPress={send} loading={busy} />
            <PrimaryButton testID={`${testID}-cancel`} title="Cancelar" variant="outline" onPress={close} />
          </View>
        </KeyboardAvoidingView>
      </Modal>
    </>
  );
}

const styles = StyleSheet.create({
  link: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44, alignSelf: "flex-start" },
  linkT: { fontSize: fontSize.sm, color: colors.muted, textDecorationLine: "underline" },
  sent: { fontSize: fontSize.sm, color: colors.success, fontWeight: "700" },
  backdrop: { flex: 1, justifyContent: "flex-end", backgroundColor: "rgba(0,0,0,0.45)" },
  sheet: { backgroundColor: colors.surface, padding: spacing.lg, gap: spacing.sm, borderTopLeftRadius: radius.lg, borderTopRightRadius: radius.lg },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  opt: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 52, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  optOn: { borderColor: colors.brandPrimary },
  optT: { fontSize: fontSize.base, color: colors.onSurface, fontWeight: "600" },
  input: { minHeight: 60, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, padding: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surfaceSecondary },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600" },
});
