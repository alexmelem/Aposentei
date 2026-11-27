import { useCallback, useState } from "react";
import { PrivacyLink } from "@/src/components/AiNotice";
import { OfficialNotice } from "@/src/components/OfficialNotice";
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { Logo } from "@/src/components/Logo";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { PasswordInput } from "@/src/components/PasswordInput";
import { SocialLogin } from "@/src/components/SocialLogin";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";
import { api } from "@/src/utils/api";

export default function LoginScreen() {
  const insets = useSafeAreaInsets();
  const { signIn } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const onSocialError = useCallback((m: string | null) => setError(m), []);

  const emailLogin = async () => {
    setError(null); setLoading(true);
    try {
      const res = await api<{ session_token: string; user: any }>("/auth/login", {
        method: "POST", body: JSON.stringify({ email: email.trim().toLowerCase(), password }),
      });
      await signIn(res.session_token, res.user);
    } catch {
      setError("E-mail ou senha incorretos.");
    } finally { setLoading(false); }
  };

  return (
    <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={styles.root}>
      <ScrollView contentContainerStyle={[styles.scroll, { paddingTop: insets.top + spacing.lg, paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        <Pressable onPress={() => router.replace("/(auth)/signup")} style={styles.back} testID="login-back">
          <MaterialCommunityIcons name="arrow-left" size={28} color={colors.onSurface} />
          <Text style={styles.backText}>Voltar</Text>
        </Pressable>
        <View style={styles.logoWrap}><Logo size={80} /></View>
        <Text style={styles.heading}>Entrar na sua conta</Text>
        <Text style={styles.sub}>Que bom ter você de volta.</Text>

        <View style={styles.field}>
          <Text style={styles.label}>E-mail</Text>
          <TextInput testID="login-email" style={styles.input} value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" placeholder="voce@exemplo.com" placeholderTextColor={colors.muted} />
        </View>
        <View style={styles.field}>
          <Text style={styles.label}>Senha</Text>
          <PasswordInput testID="login-password" style={styles.input} value={password} onChangeText={setPassword} placeholder="Sua senha" placeholderTextColor={colors.muted} />
        </View>
        <Pressable testID="go-forgot" onPress={() => router.push({ pathname: "/(auth)/forgot", params: { email: email.trim().toLowerCase() } })} style={styles.forgot}>
          <Text style={styles.forgotText}>Esqueci minha senha</Text>
        </Pressable>

        {error ? <Text style={styles.error} testID="login-error">{error}</Text> : null}

        <PrimaryButton testID="login-submit" title="Entrar" onPress={emailLogin} loading={loading} />
        <SocialLogin onError={onSocialError} />
        <Pressable testID="go-signup" onPress={() => router.replace("/(auth)/signup")} style={styles.signupLink}>
          <Text style={styles.signupText}>Ainda não tem conta? <Text style={styles.signupTextBold}>Criar conta</Text></Text>
        </Pressable>
        <Pressable testID="go-pro-signup" onPress={() => router.push("/(auth)/cadastro-profissional" as any)} style={styles.signupLink}>
          <Text style={styles.signupText}>É advogado ou médico? <Text style={styles.signupTextBold}>Cadastre-se como profissional</Text></Text>
        </Pressable>
        <OfficialNotice testID="login-official-notice" />
        <PrivacyLink testID="login-privacy" />
        <Pressable testID="go-admin-login" onPress={() => router.push("/(auth)/admin-login")} style={styles.adminLink}>
          <MaterialCommunityIcons name="shield-lock" size={20} color={colors.muted} />
          <Text style={styles.adminText}>Acesso da equipe</Text>
        </Pressable>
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
  sub: { fontSize: fontSize.base, color: colors.muted, textAlign: "center", marginBottom: spacing.md },
  field: { gap: 6 },
  label: { fontSize: fontSize.base, fontWeight: "600", color: colors.onSurface },
  input: { backgroundColor: colors.surfaceSecondary, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, minHeight: 60, paddingHorizontal: spacing.md, fontSize: fontSize.lg, color: colors.onSurface },
  forgot: { alignSelf: "flex-end", minHeight: 44, justifyContent: "center" },
  forgotText: { fontSize: fontSize.base, color: colors.brandPrimary, fontWeight: "700", textDecorationLine: "underline" },
  error: { fontSize: fontSize.base, color: colors.error, textAlign: "center", fontWeight: "600" },
  signupLink: { padding: spacing.md, alignItems: "center" },
  signupText: { fontSize: fontSize.base, color: colors.muted },
  signupTextBold: { color: colors.brandPrimary, fontWeight: "700" },
  adminLink: { flexDirection: "row", gap: 6, alignItems: "center", justifyContent: "center", minHeight: 48 },
  adminText: { fontSize: fontSize.sm, color: colors.muted, fontWeight: "600", textDecorationLine: "underline" },
});
