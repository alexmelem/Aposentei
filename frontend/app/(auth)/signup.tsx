import { useCallback, useState } from "react";
import { PrivacyLink } from "@/src/components/AiNotice";
import { OfficialNotice } from "@/src/components/OfficialNotice";
import { SocialLogin } from "@/src/components/SocialLogin";
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { Logo } from "@/src/components/Logo";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { PasswordInput } from "@/src/components/PasswordInput";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";
import { api, savedRef } from "@/src/utils/api";
import { getSource, clearSource } from "@/src/utils/source";
import { trackSignUp } from "@/src/utils/analytics";

export default function SignupScreen() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { signIn } = useAuth();
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [phone, setPhone] = useState("");
  const [refCode, setRefCode] = useState(savedRef);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [terms, setTerms] = useState(false);
  const onSocialError = useCallback((m: string | null) => setError(m), []);

  const submit = async () => {
    setError(null);
    if (name.trim().length < 2) return setError("Diga seu nome.");
    if (password.length < 6) return setError("Senha deve ter 6 letras ou mais.");
    const ph = phone.replace(/\D/g, "");
    if (ph.length < 10 || ph.length > 11) return setError("Digite o telefone com DDD.");
    setLoading(true);
    try {
      const res = await api<{ session_token: string; user: any }>("/auth/signup", {
        method: "POST", body: JSON.stringify({ name: name.trim(), email: email.trim().toLowerCase(), password, phone: ph, source: await getSource(), referral_code: refCode.trim() || undefined, accept_terms: terms }),
      });
      await signIn(res.session_token, res.user);
      trackSignUp("email");
      clearSource();
    } catch (e: any) {
      const m = String(e.message || ""); setError(m.includes("email_already") ? "Este e-mail já tem conta." : m.includes("telefone") ? "Telefone inválido. Confira o DDD." : "Não foi possível criar conta.");
    } finally { setLoading(false); }
  };

  return (
    <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={styles.root}>
      <ScrollView contentContainerStyle={[styles.scroll, { paddingTop: insets.top + spacing.lg, paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        <View style={styles.logoWrap}><Logo size={80} /></View>
        <Text style={styles.heading}>Criar sua conta</Text>
        <Text style={styles.sub}>É rápido. Vamos cuidar do seu pedido no INSS com você.</Text>
        <View style={styles.field}><Text style={styles.label}>Seu nome</Text>
          <TextInput testID="signup-name" style={styles.input} value={name} onChangeText={setName} placeholder="Como quer ser chamado" placeholderTextColor={colors.muted} /></View>
        <View style={styles.field}><Text style={styles.label}>E-mail</Text>
          <TextInput testID="signup-email" style={styles.input} value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" placeholder="voce@exemplo.com" placeholderTextColor={colors.muted} /></View>
        <View style={styles.field}><Text style={styles.label}>Telefone com DDD</Text>
          <TextInput testID="signup-phone" style={styles.input} value={phone} onChangeText={setPhone} keyboardType="phone-pad" autoComplete="tel" placeholder="(91) 98888-7777" placeholderTextColor={colors.muted} maxLength={16} /></View>
        <View style={styles.field}><Text style={styles.label}>Senha (6+ letras)</Text>
          <PasswordInput testID="signup-password" style={styles.input} value={password} onChangeText={setPassword} placeholder="Sua senha" placeholderTextColor={colors.muted} /></View>
        {error ? <Text style={styles.error} testID="signup-error">{error}</Text> : null}
        <TextInput testID="signup-referral" style={styles.input} value={refCode} onChangeText={(v) => setRefCode(v.toUpperCase())} autoCapitalize="characters" placeholder="Código de indicação (opcional)" placeholderTextColor={colors.muted} />
        <Pressable testID="signup-terms" onPress={() => setTerms(!terms)} style={styles.terms} accessibilityRole="checkbox" accessibilityState={{ checked: terms }}>
          <MaterialCommunityIcons name={terms ? "checkbox-marked" : "checkbox-blank-outline"} size={26} color={colors.brandPrimary} />
          <Text style={styles.termsT}>Li e aceito os Termos de Uso: o Aposentei! é um software de simulação e conferência por IA. Não presta advocacia, consulta médica nem serviço de despachante.</Text>
        </Pressable>
        <PrimaryButton testID="signup-submit" title="Criar conta" onPress={submit} loading={loading} disabled={!terms} />
        <PrivacyLink testID="signup-privacy" prefix="Ao criar a conta, você concorda com os " />
        <Pressable testID="go-login" onPress={() => router.replace("/(auth)/login")} style={styles.loginLink}>
          <Text style={styles.loginText}>Já tem conta? <Text style={styles.loginBold}>Entrar</Text></Text>
        </Pressable>
        <SocialLogin onError={onSocialError} />
        <OfficialNotice testID="signup-official-notice" />
        <Pressable testID="go-admin-login" onPress={() => router.push("/(auth)/admin-login")} style={styles.adminLink}>
          <MaterialCommunityIcons name="shield-lock" size={20} color={colors.muted} />
          <Text style={styles.adminText}>Acesso da equipe</Text>
        </Pressable>
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  terms: { flexDirection: "row", alignItems: "flex-start", gap: spacing.sm, minHeight: 44 },
  termsT: { flex: 1, fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 21 },
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { paddingHorizontal: spacing.lg, gap: spacing.md },
  back: { flexDirection: "row", alignItems: "center", gap: 6, paddingVertical: spacing.sm },
  backText: { fontSize: fontSize.base, color: colors.onSurface, fontWeight: "600" },
  logoWrap: { alignItems: "center", marginBottom: spacing.sm },
  heading: { fontSize: fontSize.xxl, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  sub: { fontSize: fontSize.base, color: colors.muted, textAlign: "center", marginBottom: spacing.md },
  field: { gap: 6 },
  label: { fontSize: fontSize.base, fontWeight: "600", color: colors.onSurface },
  input: { backgroundColor: colors.surfaceSecondary, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, minHeight: 60, paddingHorizontal: spacing.md, fontSize: fontSize.lg, color: colors.onSurface },
  error: { fontSize: fontSize.base, color: colors.error, textAlign: "center", fontWeight: "600" },
  loginLink: { minHeight: 56, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", padding: spacing.sm },
  loginText: { fontSize: fontSize.lg, color: colors.onSurface },
  loginBold: { color: colors.brandPrimary, fontWeight: "800" },
  adminLink: { flexDirection: "row", gap: 6, alignItems: "center", justifyContent: "center", minHeight: 48 },
  adminText: { fontSize: fontSize.sm, color: colors.muted, fontWeight: "600", textDecorationLine: "underline" },
});
