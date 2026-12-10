import { useState } from "react";
import { KeyboardAvoidingView, Platform, ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";

/** Só o nome é obrigatório; e-mail e telefone são opcionais (servem para avisos e recuperação do PIN). */
export default function CompleteProfile() {
  const insets = useSafeAreaInsets();
  const { user, setUser, signOut } = useAuth() as any;
  const needName = !(user?.name || "").trim();
  const needEmail = !(user?.email || "").includes("@");
  const needPhone = !user?.phone;
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const save = async () => {
    const body: Record<string, string> = {};
    if (needName) { if (name.trim().length < 3) return setErr("Digite o seu nome completo."); body.name = name.trim(); }
    if (needEmail && email.trim()) { if (!/^[^@\s]+@[^@\s]+\.[a-z]{2,}$/i.test(email.trim())) return setErr("Digite um e-mail válido."); body.email = email.trim(); }  // e-mail opcional (recibos e recuperação do PIN)
    if (needPhone && phone.trim()) { const d = phone.replace(/\D/g, ""); if (d.length < 10 || d.length > 11) return setErr("Digite o telefone com DDD. Ex.: (91) 98888-7777"); body.phone = d; }  // telefone opcional
    setBusy(true); setErr(null);
    try { const u = await api("/auth/me/contact", { method: "PUT", body: JSON.stringify(body) }); setUser?.(u); }
    catch (e: any) {
      const m = String(e?.message || "");
      setErr(m.includes("email_em_uso") ? "Este e-mail já está em outra conta." : m.includes("telefone") ? "Telefone inválido. Confira o DDD." : m.includes("email") ? "E-mail inválido." : "Não foi possível salvar. Tente de novo.");
    } finally { setBusy(false); }
  };

  return (
    <KeyboardAvoidingView behavior={Platform.OS === "ios" ? "padding" : undefined} style={styles.root}>
      <ScrollView contentContainerStyle={[styles.content, { paddingTop: insets.top + spacing.xl, paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        <MaterialCommunityIcons name="account-check" size={56} color={colors.brandPrimary} />
        <Text style={styles.h}>Complete o seu cadastro</Text>
        <Text style={styles.t}>Só o nome é obrigatório. Telefone e e-mail são opcionais e servem para avisar você sobre o seu pedido.</Text>
        {needName ? (<View style={styles.field}><Text style={styles.label}>Nome completo</Text>
          <TextInput testID="complete-name-input" style={styles.input} value={name} onChangeText={(v) => { setName(v); setErr(null); }} autoComplete="name" placeholder="Seu nome" placeholderTextColor={colors.muted} /></View>) : null}
        {needEmail ? (<View style={styles.field}><Text style={styles.label}>E-mail (opcional)</Text>
          <TextInput testID="complete-email-input" style={styles.input} value={email} onChangeText={(v) => { setEmail(v); setErr(null); }} keyboardType="email-address" autoCapitalize="none" autoComplete="email" placeholder="voce@exemplo.com (opcional)" placeholderTextColor={colors.muted} /></View>) : null}
        {needPhone ? (<View style={styles.field}><Text style={styles.label}>Telefone com DDD (opcional)</Text>
          <TextInput testID="complete-phone-input" style={styles.input} value={phone} onChangeText={(v) => { setPhone(v); setErr(null); }} keyboardType="phone-pad" autoComplete="tel" placeholder="(91) 98888-7777 (opcional)" placeholderTextColor={colors.muted} maxLength={16} /></View>) : null}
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
  field: { gap: spacing.xs },
  label: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 56, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.lg, color: colors.onSurface, backgroundColor: colors.surface },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700" },
});
