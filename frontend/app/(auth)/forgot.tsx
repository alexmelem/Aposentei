import { useState } from "react";
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useLocalSearchParams, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { Logo } from "@/src/components/Logo";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { PasswordInput } from "@/src/components/PasswordInput";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Esqueci minha senha: recebe um código de 6 números por e-mail e cria uma nova senha. */
export default function ForgotScreen() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const params = useLocalSearchParams<{ email?: string }>();
  const [email, setEmail] = useState(params.email || "");
  const [step, setStep] = useState<"email" | "code" | "done">("email");
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [sent, setSent] = useState(false);

  const send = async () => {
    setError(null);
    if (!/^\S+@\S+\.\S+$/.test(email.trim())) return setError("Digite o e-mail da sua conta.");
    setLoading(true);
    try { await api("/auth/forgot", { method: "POST", body: JSON.stringify({ email: email.trim().toLowerCase() }) }); if (step === "code") setError(null); setSent(step === "code"); setStep("code"); }
    catch { setError("Não foi possível enviar agora. Tente de novo."); } finally { setLoading(false); }
  };
  const reset = async () => {
    setError(null);
    if (code.trim().length !== 6) return setError("Digite os 6 números do código.");
    if (password.length < 6) return setError("A nova senha deve ter 6 letras ou mais.");
    setLoading(true);
    try { await api("/auth/reset", { method: "POST", body: JSON.stringify({ email: email.trim().toLowerCase(), code: code.trim(), password }) }); setStep("done"); }
    catch { setError("Código errado ou vencido. Confira o e-mail ou peça um novo código."); } finally { setLoading(false); }
  };

  return (
    <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={styles.root}>
      <ScrollView contentContainerStyle={[styles.scroll, { paddingTop: insets.top + spacing.lg, paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        <Pressable onPress={() => router.replace("/(auth)/login")} style={styles.back} testID="forgot-back">
          <MaterialCommunityIcons name="arrow-left" size={28} color={colors.onSurface} />
          <Text style={styles.backText}>Voltar</Text>
        </Pressable>
        <View style={styles.logoWrap}><Logo size={72} /></View>
        <Text style={styles.heading}>Criar uma nova senha</Text>

        {step === "email" ? (
          <>
            <Text style={styles.sub}>Digite o e-mail da sua conta. Vamos mandar um código de 6 números.</Text>
            <View style={styles.field}><Text style={styles.label}>E-mail</Text>
              <TextInput testID="forgot-email" style={styles.input} value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" placeholder="voce@exemplo.com" placeholderTextColor={colors.muted} /></View>
            {error ? <Text style={styles.error} testID="forgot-error">{error}</Text> : null}
            <PrimaryButton testID="forgot-send" title="Enviar código" onPress={send} loading={loading} />
          </>
        ) : step === "code" ? (
          <>
            <Text style={styles.sub} testID="forgot-sent">Se existir uma conta com {email.trim().toLowerCase()}, enviamos um código. Veja também a caixa de spam. O código vale por 15 minutos.</Text>
            <View style={styles.field}><Text style={styles.label}>Código de 6 números</Text>
              <TextInput testID="forgot-code" style={[styles.input, styles.code]} value={code} onChangeText={(v) => setCode(v.replace(/\D/g, "").slice(0, 6))} keyboardType="number-pad" placeholder="000000" placeholderTextColor={colors.muted} /></View>
            <View style={styles.field}><Text style={styles.label}>Nova senha (6+ letras)</Text>
              <PasswordInput testID="forgot-password" style={styles.input} value={password} onChangeText={setPassword} placeholder="Nova senha" placeholderTextColor={colors.muted} /></View>
            {error ? <Text style={styles.error} testID="forgot-error">{error}</Text> : null}
            <PrimaryButton testID="forgot-reset" title="Salvar nova senha" onPress={reset} loading={loading} />
            {sent ? <Text style={styles.ok} testID="forgot-resent">Mandamos outro código. Se não chegar, espere 15 minutos para pedir de novo.</Text> : null}
            <PrimaryButton testID="forgot-resend" title="Não recebi: mandar outro código" variant="outline" loading={loading} onPress={send} />
          </>
        ) : (
          <>
            <Text style={styles.ok} testID="forgot-done">Pronto! Sua senha foi trocada. Entre com a nova senha.</Text>
            <PrimaryButton testID="forgot-go-login" title="Entrar" onPress={() => router.replace("/(auth)/login")} />
          </>
        )}
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { paddingHorizontal: spacing.lg, gap: spacing.md },
  back: { flexDirection: "row", alignItems: "center", gap: 6, paddingVertical: spacing.sm, minHeight: 48 },
  backText: { fontSize: fontSize.base, color: colors.onSurface, fontWeight: "600" },
  logoWrap: { alignItems: "center", marginBottom: spacing.sm },
  heading: { fontSize: fontSize.xxl, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  sub: { fontSize: fontSize.base, color: colors.muted, textAlign: "center", lineHeight: 26 },
  field: { gap: 6 },
  label: { fontSize: fontSize.base, fontWeight: "600", color: colors.onSurface },
  input: { backgroundColor: colors.surfaceSecondary, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, minHeight: 60, paddingHorizontal: spacing.md, fontSize: fontSize.lg, color: colors.onSurface },
  code: { fontSize: fontSize.xl, letterSpacing: 8, textAlign: "center" },
  error: { fontSize: fontSize.base, color: colors.error, textAlign: "center", fontWeight: "600" },
  ok: { fontSize: fontSize.lg, color: colors.success, textAlign: "center", fontWeight: "700" },
});
