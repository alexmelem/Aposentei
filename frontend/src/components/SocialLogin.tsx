import { useEffect, useState } from "react";
import { Platform, StyleSheet, Text, View } from "react-native";
import * as Linking from "expo-linking";
import * as WebBrowser from "expo-web-browser";
import * as AppleAuthentication from "expo-apple-authentication";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";
import { api, API_URL, WEB_BASE } from "@/src/utils/api";
import { getSource, takeFacebookReturn } from "@/src/utils/source";

WebBrowser.maybeCompleteAuthSession();

/** Botões "Entrar com Apple / Google / Facebook" — usados na tela de criar conta e na de entrar. */
export function SocialLogin({ onError }: { onError: (m: string | null) => void }) {
  const { signIn, exchangeGoogle } = useAuth();
  const [fbOn, setFbOn] = useState(false);
  const [appleOn, setAppleOn] = useState(false);
  useEffect(() => { if (Platform.OS === "ios") AppleAuthentication.isAvailableAsync().then(setAppleOn).catch(() => {}); }, []);

  useEffect(() => {
    const fbExchange = async (ticket: string) => {
      try {
        const res = await api<{ session_token: string; user: any }>("/auth/facebook/exchange", { method: "POST", body: JSON.stringify({ ticket }) });
        await signIn(res.session_token, res.user);
      } catch { onError("Falha no login com Facebook."); }
    };
    api<{ facebook: boolean }>("/auth/providers").then((p) => setFbOn(!!p.facebook)).catch(() => {});
    const r = takeFacebookReturn();
    if (r.ticket) fbExchange(r.ticket);
    else if (r.error) onError("Login com Facebook cancelado.");
  }, [signIn, onError]);

  const appleLogin = async () => {
    onError(null);
    try {
      const c = await AppleAuthentication.signInAsync({ requestedScopes: [AppleAuthentication.AppleAuthenticationScope.FULL_NAME, AppleAuthentication.AppleAuthenticationScope.EMAIL] });
      const name = [c.fullName?.givenName, c.fullName?.familyName].filter(Boolean).join(" ");
      const res = await api<{ session_token: string; user: any }>("/auth/apple", { method: "POST", body: JSON.stringify({ identity_token: c.identityToken, name: name || null, source: await getSource() }) });
      await signIn(res.session_token, res.user);
    } catch (e: any) { if (e?.code !== "ERR_REQUEST_CANCELED") onError("Falha no login com a Apple."); }
  };

  const googleLogin = async () => {
    const redirectUrl = Platform.OS === "web" ? window.location.origin + WEB_BASE + "/" : Linking.createURL("");
    const authUrl = `https://auth.emergentagent.com/?redirect=${encodeURIComponent(redirectUrl)}`;
    if (Platform.OS === "web") { window.location.href = authUrl; return; }
    onError(null);
    const result = await WebBrowser.openAuthSessionAsync(authUrl, redirectUrl);
    const url = (result as any)?.url || (await Linking.getInitialURL()) || "";
    if (/[?#&]session_id=/.test(url)) {
      if (!(await exchangeGoogle(url))) onError("Falha no login com Google.");
    } else if (result.type === "cancel") onError("Login com Google cancelado.");
  };

  const facebookLogin = async () => {
    onError(null);
    const src = (await getSource()) || "";
    const back = Platform.OS === "web" ? window.location.origin + WEB_BASE + "/" : Linking.createURL("");
    const start = `${API_URL}/api/auth/facebook/start?return_to=${encodeURIComponent(back)}&source=${encodeURIComponent(src)}`;
    if (Platform.OS === "web") { window.location.href = start; return; }
    const result = await WebBrowser.openAuthSessionAsync(start, back);
    const m = ((result as any)?.url || "").match(/[?&]fb_ticket=([^&#]+)/);
    if (m) {
      try {
        const res = await api<{ session_token: string; user: any }>("/auth/facebook/exchange", { method: "POST", body: JSON.stringify({ ticket: decodeURIComponent(m[1]) }) });
        await signIn(res.session_token, res.user);
      } catch { onError("Falha no login com Facebook."); }
    } else onError("Login com Facebook cancelado.");
  };

  return (
    <View style={{ gap: spacing.md }}>
      <View style={styles.divider}><View style={styles.line} /><Text style={styles.orText}>ou</Text><View style={styles.line} /></View>
      {appleOn ? (
        <AppleAuthentication.AppleAuthenticationButton testID="login-apple" buttonType={AppleAuthentication.AppleAuthenticationButtonType.CONTINUE}
          buttonStyle={AppleAuthentication.AppleAuthenticationButtonStyle.BLACK} cornerRadius={12} style={{ height: 56, alignSelf: "stretch" }} onPress={appleLogin} />
      ) : null}
      <PrimaryButton testID="login-google" title="Continuar com Google" variant="outline" onPress={googleLogin}
        icon={<MaterialCommunityIcons name="google" size={24} color={colors.brandPrimary} />} />
      {fbOn ? (
        <PrimaryButton testID="login-facebook" title="Continuar com Facebook" variant="outline" onPress={facebookLogin}
          icon={<MaterialCommunityIcons name="facebook" size={24} color="#1877F2" />} />
      ) : null}
    </View>
  );
}

const styles = StyleSheet.create({
  divider: { flexDirection: "row", alignItems: "center", gap: spacing.sm, marginVertical: spacing.sm },
  line: { flex: 1, height: 1, backgroundColor: colors.border },
  orText: { color: colors.muted, fontSize: fontSize.base },
});
