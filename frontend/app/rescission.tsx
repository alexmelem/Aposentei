import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const money = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

/** Cliente pede a rescisão do contrato; a multa (0%, 30% ou 50%) é calculada e cobrada automaticamente. */
export default function Rescission() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [info, setInfo] = useState<any>(null);
  const [motivo, setMotivo] = useState("");
  const [agree, setAgree] = useState(false);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  useFocusEffect(useCallback(() => {
    api<any>("/rescission").then(setInfo).catch((e) => setErr(e.message === "sem_contrato" ? "Você ainda não tem contrato para rescindir." : "Não foi possível carregar agora."));
  }, []));

  const submit = async () => {
    if (!agree) return setErr("Marque que você está ciente para continuar.");
    setBusy(true); setErr(null);
    try { const d = await api<any>("/rescission", { method: "POST", body: JSON.stringify({ confirm: true, motivo }) }); setInfo({ done: d }); }
    catch (e: any) { setErr(e.message === "cpf_obrigatorio" ? "Cadastre seu CPF no Perfil antes." : e.message === "cobranca_indisponivel" ? "Não foi possível gerar a cobrança agora. Tente mais tarde." : "Não foi possível registrar. Tente de novo."); }
    finally { setBusy(false); }
  };

  const q = info?.quote;
  const done = info?.done;
  return (
    <View style={styles.root}>
      <ScreenHeader title="Rescindir contrato" />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
          {!info && !err ? <ActivityIndicator size="large" color={colors.brandPrimary} /> : null}
          {done ? (
            <View style={styles.done} testID="rescission-done">
              <MaterialCommunityIcons name="file-cancel" size={56} color={colors.brandPrimary} />
              <Text style={styles.big}>Rescisão registrada</Text>
              <Text style={styles.t}>Nossa equipe vai cancelar o seu pedido no INSS.{done.fine > 0 ? ` A multa de ${money(done.fine)} (${done.pct}%) está em Meu financeiro — pague por boleto, PIX ou cartão.` : " Não há multa a pagar."}</Text>
              {done.fine > 0 ? <PrimaryButton testID="rescission-go-billing" title="Ver em Meu financeiro" onPress={() => router.push("/billing")} /> : null}
            </View>
          ) : q ? (
            <>
              <View style={styles.card} testID="rescission-quote">
                <Text style={styles.h}>Quanto custa rescindir</Text>
                <Text style={styles.fine} testID="rescission-fine">{q.fine > 0 ? `Multa: ${money(q.fine)}` : "Sem multa"}</Text>
                {q.fine > 0 ? <Text style={styles.t}>{q.pct}% de {money(q.base)} (valor contratado).</Text> : null}
                <Text style={styles.t}>{q.reason}</Text>
              </View>
              <View style={styles.warn}>
                <MaterialCommunityIcons name="alert" size={28} color={colors.warning} />
                <Text style={styles.t}>Ao rescindir, nossa equipe deixa de acompanhar o seu caso e pode desistir/cancelar o pedido no INSS.</Text>
              </View>
              <Text style={styles.label}>Por que quer rescindir? (opcional)</Text>
              <TextInput testID="rescission-motivo" style={styles.input} value={motivo} onChangeText={setMotivo} multiline placeholder="Conte para a gente" placeholderTextColor={colors.muted} />
              <Pressable testID="rescission-agree" onPress={() => setAgree(!agree)} style={styles.check} accessibilityRole="checkbox" accessibilityState={{ checked: agree }}>
                <MaterialCommunityIcons name={agree ? "checkbox-marked" : "checkbox-blank-outline"} size={36} color={colors.brandPrimary} />
                <Text style={styles.t}>Estou ciente{q.fine > 0 ? ` da multa de ${money(q.fine)}` : ""} e quero rescindir o contrato.</Text>
              </Pressable>
              {err ? <Text style={styles.err} testID="rescission-error">{err}</Text> : null}
              <PrimaryButton testID="rescission-submit" title="Confirmar rescisão" onPress={submit} loading={busy} />
              <PrimaryButton testID="rescission-cancel" title="Voltar, quero continuar" variant="outline" onPress={() => router.back()} />
            </>
          ) : err ? <Text style={styles.err} testID="rescission-error">{err}</Text> : null}
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  done: { alignItems: "center", gap: spacing.md, padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.brandTertiary },
  warn: { flexDirection: "row", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  big: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  fine: { fontSize: fontSize.xl, fontWeight: "900", color: colors.brandPrimary },
  t: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  label: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 80, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, padding: spacing.sm, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surface, textAlignVertical: "top" },
  check: { flexDirection: "row", gap: spacing.sm, alignItems: "center", minHeight: 64 },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700", textAlign: "center" },
});
