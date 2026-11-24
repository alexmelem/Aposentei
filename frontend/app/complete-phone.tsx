import { useState } from "react";
import { KeyboardAvoidingView, Platform, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";

/** Quem entrou com Google, Apple ou Facebook informa o telefone antes de continuar. */
export default function CompletePhone() {
  const insets = useSafeAreaInsets();
  const { setUser, signOut } = useAuth() as any;
  const [phone, setPhone] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const save = async () => {
    const d = phone.replace(/\D/g, "");
    if (d.length < 10 || d.length > 11) return setErr("Digite o telefone com DDD. Ex.: (91) 98888-7777");
    setBusy(true); setErr(null);
    try { const u = await api("/auth/me/phone", { method: "PUT", body: JSON.stringify({ phone: d }) }); setUser?.(u); }
    catch { setErr("Telefone inválido. Confira o DDD e o número."); } finally { setBusy(false); }
  };

  return (
    <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={styles.root}>
      <ScrollView contentContainerStyle={[styles.content, { paddingTop: insets.top + spacing.xl, paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        <MaterialCommunityIcons name="cellphone-message" size={56} color={colors.brandPrimary} />
        <Text style={styles.h}>Qual é o seu telefone?</Text>
        <Text style={styles.t}>Usamos para avisar você sobre o seu pedido no INSS.</Text>
        <TextInput testID="complete-phone-input" style={styles.input} value={phone} onChangeText={(v) => { setPhone(v); setErr(null); }} keyboardType="phone-pad" autoComplete="tel" placeholder="(91) 98888-7777" placeholderTextColor={colors.muted} maxLength={16} />
        {err ? <Text style={styles.err} testID="complete-phone-error">{err}</Text> : null}
        <PrimaryButton testID="complete-phone-save" title="Continuar" onPress={save} loading={busy} />
        <PrimaryButton testID="complete-phone-logout" title="Sair" variant="outline" onPress={() => signOut?.()} />
      </ScrollView>
    </KeyboardAvoidingView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  content: { padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: 520, alignSelf: "center" },
  h: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.muted, lineHeight: 24 },
  input: { minHeight: 56, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.lg, color: colors.onSurface, backgroundColor: colors.surface },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700" },
});
