import { useCallback, useEffect, useState } from "react";
import { PrivacyLink } from "@/src/components/AiNotice";
import { OfficialNotice } from "@/src/components/OfficialNotice";
import { KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter } from "expo-router";
import * as Linking from "expo-linking";
import * as WebBrowser from "expo-web-browser";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { Logo } from "@/src/components/Logo";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { PasswordInput } from "@/src/components/PasswordInput";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";
import { api, API_URL } from "@/src/utils/api";
import { getSource, takeFacebookReturn } from "@/src/utils/source";
import * as AppleAuthentication from "expo-apple-authentication";

WebBrowser.maybeCompleteAuthSession();

export default function LoginScreen() {
  const insets = useSafeAreaInsets();
  const { signIn, exchangeGoogle } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fbOn, setFbOn] = useState(false);
  const [appleOn, setAppleOn] = useState(false);
  useEffect(() => { if (Platform.OS === "ios") AppleAuthentication.isAvailableAsync().then(setAppleOn).catch(() => {}); }, []);
  const appleLogin = async () => {
    setError(null);
    try {
      const c = await AppleAuthentication.signInAsync({ requestedScopes: [AppleAuthentication.AppleAuthenticationScope.FULL_NAME, AppleAuthentication.AppleAuthenticationScope.EMAIL] });
      const name = [c.fullName?.givenName, c.fullName?.familyName].filter(Boolean).join(" ");
      const res = await api<{ session_token: string; user: any }>("/auth/apple", { method: "POST", body: JSON.stringify({ identity_token: c.identityToken, name: name || null, source: await getSource() }) });
      await signIn(res.session_token, res.user);
    } catch (e: any) { if (e?.code !== "ERR_REQUEST_CANCELED") setError("Falha no login com a Apple."); }
  };

  const fbExchange = useCallback(async (ticket: string) => {
    try {
      const res = await api<{ session_token: string; user: any }>("/auth/facebook/exchange", { method: "POST", body: JSON.stringify({ ticket }) });
      await signIn(res.session_token, res.user);
    } catch { setError("Falha no login com Facebook."); }
  }, [signIn]);

  useEffect(() => {
    api<{ facebook: boolean }>("/auth/providers").then((p) => setFbOn(!!p.facebook)).catch(() => {});
    const r = takeFacebookReturn();
    if (r.ticket) fbExchange(r.ticket);
    else if (r.error) setError("Login com Facebook cancelado.");
  }, [fbExchange]);

  const facebookLogin = async () => {
    setError(null);
    const src = (await getSource()) || "";
    const back = Platform.OS === "web" ? window.location.origin + "/" : Linking.createURL("");
    const start = `${API_URL}/api/auth/facebook/start?return_to=${encodeURIComponent(back)}&source=${encodeURIComponent(src)}`;
    if (Platform.OS === "web") { window.location.href = start; return; }
    const result = await WebBrowser.openAuthSessionAsync(start, back);
    const url = (result as any)?.url || "";
    const m = url.match(/[?&]fb_ticket=([^&#]+)/);
    if (m) fbExchange(decodeURIComponent(m[1]));
    else setError("Login com Facebook cancelado.");
  };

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

  const googleLogin = async () => {
    const redirectUrl = Platform.OS === "web" ? window.location.origin + "/" : Linking.createURL("");
    const authUrl = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirectUrl)}`;
    if (Platform.OS === "web") {
      window.location.href = authUrl;
      return;
    }
    setError(null);
    const result = await WebBrowser.openAuthSessionAsync(authUrl, redirectUrl);
    const url = (result as any)?.url || (await Linking.getInitialURL()) || "";
    if (/[?#&]session_id=/.test(url)) {
      if (!(await exchangeGoogle(url))) setError("Falha no login com Google.");
    } else if (result.type === "cancel") setError("Login com Google cancelado.");
  };

  return (
    <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={styles.root}>
      <ScrollView contentContainerStyle={[styles.scroll, { paddingTop: insets.top + spacing.lg, paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        <View style={styles.logoWrap}><Logo size={92} /></View>
        <Text style={styles.heading}>Bem-vindo</Text>
        <Text style={styles.sub}>Entre para começar o seu pedido no INSS com apoio.</Text>

        <View style={styles.field}>
          <Text style={styles.label}>E-mail</Text>
          <TextInput testID="login-email" style={styles.input} value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" placeholder="voce@exemplo.com" placeholderTextColor={colors.muted} />
        </View>
        <View style={styles.field}>
          <Text style={styles.label}>Senha</Text>
          <PasswordInput testID="login-password" style={styles.input} value={password} onChangeText={setPassword} placeholder="Sua senha" placeholderTextColor={colors.muted} />
        </View>

        {error ? <Text style={styles.error} testID="login-error">{error}</Text> : null}

        <PrimaryButton testID="login-submit" title="Entrar" onPress={emailLogin} loading={loading} />
        <View style={styles.divider}><View style={styles.line} /><Text style={styles.orText}>ou</Text><View style={styles.line} /></View>
        {appleOn ? (
          <AppleAuthentication.AppleAuthenticationButton testID="login-apple" buttonType={AppleAuthentication.AppleAuthenticationButtonType.SIGN_IN}
            buttonStyle={AppleAuthentication.AppleAuthenticationButtonStyle.BLACK} cornerRadius={12} style={{ height: 56, alignSelf: "stretch" }} onPress={appleLogin} />
        ) : null}
        <PrimaryButton testID="login-google" title="Entrar com Google" variant="outline" onPress={googleLogin}
          icon={<MaterialCommunityIcons name="google" size={24} color={colors.brandPrimary} />} />
        {fbOn ? (
          <PrimaryButton testID="login-facebook" title="Entrar com Facebook" variant="outline" onPress={facebookLogin}
            icon={<MaterialCommunityIcons name="facebook" size={24} color="#1877F2" />} />
        ) : null}
        <Pressable testID="go-signup" onPress={() => router.push("/(auth)/signup")} style={styles.signupLink}>
          <Text style={styles.signupText}>Ainda não tem conta? <Text style={styles.signupTextBold}>Criar conta</Text></Text>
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
  logoWrap: { alignItems: "center", marginBottom: spacing.md },
  heading: { fontSize: fontSize.xxl, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  sub: { fontSize: fontSize.base, color: colors.muted, textAlign: "center", marginBottom: spacing.md },
  field: { gap: 6 },
  label: { fontSize: fontSize.base, fontWeight: "600", color: colors.onSurface },
  input: { backgroundColor: colors.surfaceSecondary, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, minHeight: 60, paddingHorizontal: spacing.md, fontSize: fontSize.lg, color: colors.onSurface },
  error: { fontSize: fontSize.base, color: colors.error, textAlign: "center", fontWeight: "600" },
  divider: { flexDirection: "row", alignItems: "center", gap: spacing.sm, marginVertical: spacing.sm },
  line: { flex: 1, height: 1, backgroundColor: colors.border },
  orText: { color: colors.muted, fontSize: fontSize.base },
  signupLink: { padding: spacing.md, alignItems: "center" },
  signupText: { fontSize: fontSize.base, color: colors.muted },
  signupTextBold: { color: colors.brandPrimary, fontWeight: "700" },
  adminLink: { flexDirection: "row", gap: 6, alignItems: "center", justifyContent: "center", minHeight: 48 },
  adminText: { fontSize: fontSize.sm, color: colors.muted, fontWeight: "600", textDecorationLine: "underline" },
});
