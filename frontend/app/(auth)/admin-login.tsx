import { useState } from "react";
import { ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { KeyboardAvoidingView } from "react-native-keyboard-controller";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { Logo } from "@/src/components/Logo";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { PasswordInput } from "@/src/components/PasswordInput";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";
import { api } from "@/src/utils/api";

export default function AdminLogin() {
  const insets = useSafeAreaInsets();
  const { signIn } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const submit = async () => {
    setError(null); setLoading(true);
    try {
      const res = await api<{ session_token: string; user: any }>("/auth/login", { method: "POST", body: JSON.stringify({ email: email.trim().toLowerCase(), password }) });
      if (res.user.role !== "admin") { setError("Esta conta não é da equipe administrativa."); return; }
      await signIn(res.session_token, res.user);
    } catch { setError("E-mail ou senha incorretos."); } finally { setLoading(false); }
  };

  return (
    <View style={styles.root}>
      <ScreenHeader title="Acesso da equipe" />
      <KeyboardAvoidingView behavior="padding" style={{ flex: 1 }}>
        <ScrollView contentContainerStyle={{ padding: spacing.lg, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
          <View style={{ alignItems: "center" }}><Logo size={80} /></View>
          <View style={styles.badge}><MaterialCommunityIcons name="shield-lock" size={24} color={colors.onBrandPrimary} /><Text style={styles.badgeText}>Área do administrador</Text></View>
          <Text style={styles.label}>E-mail</Text>
          <TextInput testID="admin-login-email" style={styles.input} value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" placeholder="equipe@..." placeholderTextColor={colors.muted} />
          <Text style={styles.label}>Senha</Text>
          <PasswordInput testID="admin-login-password" style={styles.input} value={password} onChangeText={setPassword} placeholder="Senha" placeholderTextColor={colors.muted} onSubmitEditing={submit} />
          {error ? <Text style={styles.err} testID="admin-login-error">{error}</Text> : null}
          <PrimaryButton testID="admin-login-submit" title="Entrar no painel" onPress={submit} loading={loading} />
        </ScrollView>
      </KeyboardAvoidingView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  badge: { flexDirection: "row", gap: spacing.sm, alignItems: "center", justifyContent: "center", backgroundColor: colors.brandPrimary, padding: spacing.sm, borderRadius: radius.md },
  badgeText: { color: colors.onBrandPrimary, fontSize: fontSize.base, fontWeight: "800" },
  label: { fontSize: fontSize.base, fontWeight: "600", color: colors.onSurface },
  input: { backgroundColor: colors.surfaceSecondary, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, minHeight: 60, paddingHorizontal: spacing.md, fontSize: fontSize.lg, color: colors.onSurface },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "600", textAlign: "center" },
});
