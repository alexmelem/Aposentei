import { SwitchProfile } from "@/src/components/SwitchProfile";
import { useCallback, useState } from "react";
import { PrivacyLink } from "@/src/components/AiNotice";
import { OfficialNotice } from "@/src/components/OfficialNotice";
import { ScrollView, StyleSheet, Text, View, Pressable, TextInput } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";
import { api } from "@/src/utils/api";

const PFIELDS = [
  { key: "cpf", label: "CPF", ph: "Só números", kb: "number-pad" },
  { key: "phone", label: "Telefone com DDD", ph: "(11) 99999-9999", kb: "phone-pad" },
  { key: "rg", label: "RG", ph: "Número do RG", kb: "default" },
  { key: "estado_civil", label: "Estado civil", ph: "Ex: casado(a)", kb: "default" },
  { key: "profissao", label: "Profissão", ph: "Ex: aposentado, pedreiro", kb: "default" },
];

export default function Profile() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { user, signOut, setUser } = useAuth();
  const [adhesion, setAdhesion] = useState<any>(null);
  const [pf, setPf] = useState<Record<string, string>>(() => Object.fromEntries(PFIELDS.map((f) => [f.key, ((user as any)?.[f.key] as string) || ""])));
  const [saving, setSaving] = useState(false);
  const [pmsg, setPmsg] = useState<{ ok: boolean; text: string } | null>(null);

  const saveProfile = async () => {
    setSaving(true); setPmsg(null);
    try { const u = await api("/profile", { method: "PUT", body: JSON.stringify(pf) }); setUser?.(u); setPmsg({ ok: true, text: "Dados salvos!" }); }
    catch (e: any) { setPmsg({ ok: false, text: e.message === "cpf_invalido" ? "CPF precisa ter 11 números." : "Não foi possível salvar." }); }
    finally { setSaving(false); }
  };

  useFocusEffect(useCallback(() => { api("/adhesion").then(setAdhesion).catch(() => {}); }, []));

  const [delAsk, setDelAsk] = useState(false);
  const [delBusy, setDelBusy] = useState(false);
  const [delErr, setDelErr] = useState<string | null>(null);
  const deleteAccount = async () => {
    setDelBusy(true); setDelErr(null);
    try { await api("/account/hard-delete", { method: "POST", body: JSON.stringify({ confirm: true }) }); await signOut(); }
    catch { setDelErr("Não foi possível excluir agora. Tente de novo."); setDelBusy(false); }
  };

  return (
    <ScrollView style={styles.root} contentContainerStyle={{ padding: spacing.md, paddingTop: insets.top + spacing.md, gap: spacing.md, paddingBottom: spacing.xxl }}>
      <Text style={styles.title}>Meu Perfil</Text>
      <View style={styles.card}>
        <View style={styles.avatar}><Text style={styles.avatarText}>{(user?.name || "?").charAt(0).toUpperCase()}</Text></View>
        <View style={{ flex: 1 }}>
          <Text style={styles.name} testID="profile-name">{user?.name}</Text>
          <Text style={styles.email} numberOfLines={1} ellipsizeMode="middle">{user?.email}</Text>
        </View>
      </View>

      <View style={styles.box}>
        <Text style={styles.boxTitle}>Meu contrato</Text>
        {adhesion ? (
          <Text style={styles.boxText} testID="profile-adhesion">
            {adhesion.with_lawyer ? "Apoio Jurídico Completo" : "Contratação da Equipe de Suporte Administrativo"}: {adhesion.installments}x de {Number(adhesion.installment_value || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}. Só paga quando o benefício for concedido.
          </Text>
        ) : (
          <Text style={styles.boxText}>Você ainda não aceitou os termos.</Text>
        )}
        <PrimaryButton testID="profile-open-adhesion" title={adhesion ? "Ver termos" : "Ver valores e aceitar"} variant="outline" onPress={() => router.push("/(onboarding)/adhesion")} />
      </View>

      <Item icon="card-account-phone" label="Meus contatos e endereço" onPress={() => router.push("/contact")} testID="profile-contact" />
      <Item icon="file-document-multiple" label="Meus documentos" onPress={() => router.push("/documents")} testID="profile-docs" />
      <Item icon="cash-multiple" label="Pagamentos e boletos" onPress={() => router.push("/billing")} testID="profile-billing" />
      <Item icon="shield-account" label="Como usar o Meu INSS" onPress={() => router.push("/govbr")} testID="profile-govbr" />
      <Item icon="calendar-clock" label="Minhas reuniões" onPress={() => router.push("/appointments")} testID="profile-appointments" />
      {user?.role === "admin" ? <Item icon="shield-lock" label="Painel da equipe" onPress={() => router.push("/admin")} testID="profile-admin" /> : null}

      <View style={styles.box}>
        <Text style={styles.boxTitle}>Meus dados</Text>
        <Text style={styles.boxText}>Precisamos destes dados para o advogado falar com você, para a procuração e para os boletos.</Text>
        {PFIELDS.map((f) => (
          <View key={f.key} style={{ gap: 4 }}>
            <Text style={styles.fieldLabel}>{f.label}</Text>
            <TextInput testID={`profile-${f.key}`} style={styles.input} value={pf[f.key] || ""} onChangeText={(v) => setPf({ ...pf, [f.key]: v })} placeholder={f.ph} keyboardType={f.kb as any} placeholderTextColor={colors.muted} />
          </View>
        ))}
        {pmsg ? <Text style={[styles.boxText, { color: pmsg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="profile-save-msg">{pmsg.text}</Text> : null}
        <PrimaryButton testID="profile-save" title="Salvar meus dados" onPress={saveProfile} loading={saving} />
      </View>

      <PrimaryButton testID="profile-referral" title="Indique e ganhe desconto" variant="outline" onPress={() => router.push("/referral")}
        icon={<MaterialCommunityIcons name="gift" size={24} color={colors.brandPrimary} />} />
      <PrivacyLink testID="profile-privacy" />
      <SwitchProfile />
      <PrimaryButton testID="logout-button" title="Sair da conta" variant="danger" onPress={signOut}
        icon={<MaterialCommunityIcons name="logout" size={24} color="#FFFFFF" />} />

      {user?.role !== "admin" ? <OfficialNotice testID="profile-official-notice" /> : null}

      {!user?.real_role && !["admin", "doctor", "lawyer"].includes(user?.role || "") && !delAsk ? (
        <Pressable testID="profile-delete-account" onPress={() => setDelAsk(true)} style={styles.delLink} accessibilityRole="button">
          <Text style={styles.delText}>Excluir Meus Dados Agora</Text>
        </Pressable>
      ) : delAsk ? (
        <View style={[styles.box, { borderColor: colors.error }]} testID="profile-delete-box">
          <Text style={styles.boxTitle}>Excluir os seus dados agora?</Text>
          <Text style={styles.boxText}>A exclusão é imediata e definitiva: apagamos a sua conta, os seus documentos (CNIS, PPP e outros), as análises e os cálculos. Não dá para desfazer.</Text>
          {delErr ? <Text style={[styles.boxText, { color: colors.error, fontWeight: "700" }]}>{delErr}</Text> : null}
          <PrimaryButton testID="profile-delete-confirm" title="Sim, excluir minha conta" variant="danger" loading={delBusy} onPress={deleteAccount} />
          <PrimaryButton testID="profile-delete-cancel" title="Cancelar" variant="outline" onPress={() => setDelAsk(false)} />
        </View>
      ) : null}
    </ScrollView>
  );
}

function Item({ icon, label, onPress, testID }: { icon: any; label: string; onPress: () => void; testID: string }) {
  return (
    <Pressable testID={testID} onPress={onPress} style={styles.item}>
      <MaterialCommunityIcons name={icon} size={30} color={colors.brandPrimary} />
      <Text style={styles.itemText}>{label}</Text>
      <MaterialCommunityIcons name="chevron-right" size={28} color={colors.muted} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  title: { fontSize: fontSize.xxl, fontWeight: "800", color: colors.onSurface },
  card: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.md, backgroundColor: colors.surfaceSecondary, borderRadius: radius.md },
  avatar: { width: 64, height: 64, borderRadius: 32, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  avatarText: { color: colors.onBrandPrimary, fontSize: fontSize.xl, fontWeight: "800" },
  name: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  email: { fontSize: fontSize.sm, color: colors.muted },
  box: { padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, gap: spacing.sm },
  boxTitle: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  boxText: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.md, minHeight: 72, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  itemText: { flex: 1, fontSize: fontSize.lg, fontWeight: "600", color: colors.onSurface },
  input: { minHeight: 56, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.lg, color: colors.onSurface, backgroundColor: colors.surfaceSecondary },
  fieldLabel: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  delLink: { minHeight: 48, alignItems: "center", justifyContent: "center" },
  delText: { fontSize: fontSize.base, color: colors.error, fontWeight: "700", textDecorationLine: "underline" },
});
