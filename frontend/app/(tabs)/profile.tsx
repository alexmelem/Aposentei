import { IrDiretoEscritorio } from "@/src/components/IrDiretoEscritorio";
import { ParceiroLink } from "@/src/components/ParceiroLink";
import { useCallback, useState } from "react";
import { openPrivacy, TERMS_URL } from "@/src/components/AiNotice";
import { OfficialNotice } from "@/src/components/OfficialNotice";
import { Linking, Platform, ScrollView, StyleSheet, Text, View, Pressable, TextInput, useWindowDimensions } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { ListRow, SectionLabel, Avatar } from "@/src/components/ui/ListRow";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";
import { api } from "@/src/utils/api";
import { compraApple, compraNoApp } from "@/src/utils/compras";

const PFIELDS = [
  { key: "cpf", label: "CPF", ph: "Só números", kb: "number-pad" },
  { key: "phone", label: "Telefone com DDD", ph: "(11) 99999-9999", kb: "phone-pad" },
  { key: "rg", label: "RG", ph: "Número do RG", kb: "default" },
  { key: "estado_civil", label: "Estado civil", ph: "Ex: casado(a)", kb: "default" },
  { key: "profissao", label: "Profissão", ph: "Ex: aposentado, pedreiro", kb: "default" },
];
const ROLE_SUB: Record<string, string> = { admin: "Equipe Aposentei", lawyer: "Advogado(a)", doctor: "Médico(a)" };

/** Aba Conta no estilo da referência: cabeçalho com avatar, seções em caixa alta, linhas com divisória e "Sair da conta" em destaque. */
export default function Profile() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { width } = useWindowDimensions();
  const { user, signOut, setUser } = useAuth();
  const func = (user as any)?.perfil_inicial === "funcionario";  // funcionário: Conta só com dados, PIN, ajuda e privacidade
  const [adhesion, setAdhesion] = useState<any>(null);
  const [office, setOffice] = useState<{ id: string; plano?: any; renova?: string } | null>(null);
  const [pf, setPf] = useState<Record<string, string>>(() => Object.fromEntries(PFIELDS.map((f) => [f.key, ((user as any)?.[f.key] as string) || ""])));
  const [dados, setDados] = useState(false);
  const [saving, setSaving] = useState(false);
  const [pmsg, setPmsg] = useState<{ ok: boolean; text: string } | null>(null);

  const saveProfile = async () => {
    setSaving(true); setPmsg(null);
    try { const u = await api("/profile", { method: "PUT", body: JSON.stringify(pf) }); setUser?.(u); setPmsg({ ok: true, text: "Dados salvos!" }); }
    catch (e: any) { setPmsg({ ok: false, text: e.message === "cpf_invalido" ? "CPF precisa ter 11 números." : e.message === "cpf_em_uso" ? "Este CPF já está em outra conta. Fale com o suporte." : "Não foi possível salvar." }); }
    finally { setSaving(false); }
  };

  useFocusEffect(useCallback(() => {
    api("/adhesion").then(setAdhesion).catch(() => {});
    api<any[]>("/offices/mine").then(async (m) => {
      const id = m?.[0]?.office_id;
      if (!id) return setOffice(null);
      const b = await api<any>("/office/billing", { headers: { "X-Office-Id": id } }).catch(() => null);
      const code = b?.assinatura?.plano;
      const p = code ? (b.catalogo.ilimitados || []).find((x: any) => x.plano === code) || b.catalogo.planos?.[code] : null;
      setOffice({ id, plano: code ? { code, ...(p || {}), nome: p?.nome || "Plano ativo" } : null, renova: b?.assinatura?.pago_ate });
    }).catch(() => setOffice(null));
  }, []));

  const [delAsk, setDelAsk] = useState(false);
  const [delBusy, setDelBusy] = useState(false);
  const [delErr, setDelErr] = useState<string | null>(null);
  const deleteAccount = async () => {
    setDelBusy(true); setDelErr(null);
    try { await api("/account/hard-delete", { method: "POST", body: JSON.stringify({ confirm: true }) }); await signOut(); }
    catch { setDelErr("Não foi possível excluir agora. Tente de novo."); setDelBusy(false); }
  };
  const goPlans = () => router.push({ pathname: "/planos", params: office ? { office: office.id } : {} } as any);

  return (
    <ScrollView style={styles.root} contentContainerStyle={[styles.scroll, { paddingTop: insets.top + spacing.lg, paddingHorizontal: width >= 900 ? spacing.xl : spacing.lg }]}>
      {(user as any)?.perfil_inicial === "funcionario" ? (
        <Pressable testID="profile-voltar-portal" onPress={() => router.replace("/portal-funcionario" as any)} style={styles.link} accessibilityRole="button">
          <Text style={{ color: colors.brandPrimary, fontWeight: "800" }}>‹ Voltar à Área do Funcionário</Text>
        </Pressable>
      ) : null}
      <Text style={styles.title} accessibilityRole="header">Conta</Text>
      <View style={styles.head}>
        <Avatar size={88} />
        <View style={{ flex: 1, minWidth: 0 }}>
          <Text style={styles.name} testID="profile-name">{user?.name}</Text>
          <Text style={styles.email} numberOfLines={1} ellipsizeMode="middle">{ROLE_SUB[user?.role || ""] ? `${ROLE_SUB[user?.role || ""]} · ` : ""}{user?.email}</Text>
        </View>
      </View>

      {office ? (
        <View testID="profile-plan">
          <SectionLabel>Seu plano</SectionLabel>
          <View style={styles.planRow}>
            <View style={styles.pill}><Text style={styles.pillT}>{office.plano ? office.plano.nome.replace("Plano ", "") : "Sem plano"}</Text></View>
            {office.renova ? <Text style={styles.muted}>Renovação em {new Date(office.renova).toLocaleDateString("pt-BR", { day: "numeric", month: "long" })}</Text> : null}
          </View>
          <Text style={styles.muted}>{office.plano ? (office.plano.creditos != null ? `${office.plano.creditos} créditos por ciclo.` : "Serviços liberados na assinatura.") : "Escolha um plano para o seu escritório."}</Text>
          <Pressable testID="profile-change-plan" onPress={goPlans} accessibilityRole="button" style={styles.link}>
            <Text style={styles.linkT}>{office.plano ? "Mudar de plano" : "Escolher plano"}</Text>
          </Pressable>
        </View>
      ) : null}

      <View>
        <SectionLabel>Meus dados</SectionLabel>
        <ParceiroLink />
        <ListRow testID="profile-data-toggle" title="Dados pessoais" sub="CPF, telefone, RG e profissão" onPress={() => setDados(!dados)} />
        {dados ? (
          <View style={styles.form}>
            <Text style={styles.muted}>Precisamos destes dados para o advogado falar com você, para a procuração e para os pagamentos.</Text>
            {PFIELDS.map((f) => (
              <View key={f.key} style={{ gap: 4 }}>
                <Text style={styles.fieldLabel}>{f.label}</Text>
                <TextInput testID={`profile-${f.key}`} style={styles.input} value={pf[f.key] || ""} onChangeText={(v) => setPf({ ...pf, [f.key]: v })} placeholder={f.ph} keyboardType={f.kb as any} placeholderTextColor={colors.muted} />
              </View>
            ))}
            {pmsg ? <Text style={[styles.muted, { color: pmsg.ok ? colors.success : colors.error, fontWeight: "700" }]} testID="profile-save-msg">{pmsg.text}</Text> : null}
            <PrimaryButton testID="profile-save" title="Salvar meus dados" onPress={saveProfile} loading={saving} />
          </View>
        ) : null}
        <ListRow testID="profile-contact" title="Contatos e endereço" onPress={() => router.push("/contact")} />
        {!func ? <><ListRow testID="profile-funcoes" title="Minhas funções contratadas" sub="Andamento, resultados, próximo passo e plano" onPress={() => router.push("/minhas-funcoes" as any)} /></> : null}
        <ListRow testID="profile-docs" title="Meus documentos" onPress={() => router.push("/documents")} />
        <ListRow testID="profile-portal-funcionario" title="Área do Funcionário" sub="Bater ponto, contracheques, férias, informes e PPP" onPress={() => router.push("/portal-funcionario" as any)} />
        {!func ? <>{compraApple() || Platform.OS === "android" ? <ListRow testID="profile-assinar-loja" title="Assinatura" sub={Platform.OS === "android" ? "Pelo Google Play" : "Compra no App com a Apple"} onPress={() => router.push("/assinar-loja" as any)} /> : null}</> : null}
        {!func ? <>{compraNoApp() ? <ListRow testID="profile-billing" title="Pagamentos e boletos" onPress={() => router.push("/billing")} /> : null}</> : null}
        <ListRow testID="profile-pin" title="PIN e senha" sub="Entrar com CPF e PIN ou CPF e senha" onPress={() => router.push("/pin-config" as any)} />
        {!func ? <><ListRow testID="profile-estornos" title="Meus serviços e estornos" sub="Desistência em 7 dias e acompanhamento" onPress={() => router.push("/estornos" as any)} /></> : null}
        {!func ? <><ListRow testID="profile-levar-advogado" title="Levar meu caso a um advogado" sub="Você escolhe o que compartilhar" onPress={() => router.push("/levar-advogado" as any)} /></> : null}
        {!func ? <>{adhesion ? <ListRow testID="profile-open-adhesion" title="Meu contrato" sub={`${adhesion.installments}x de ${Number(adhesion.installment_value || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" })}`} onPress={() => router.push("/(onboarding)/adhesion")} /> : null}</> : null}
      </View>

      <View>
        <SectionLabel>Preferências</SectionLabel>
        {!func ? <>{(user as any)?.perfil_inicial !== "cliente" ? <IrDiretoEscritorio /> : null}</> : null}
        {!func ? <>{compraNoApp() && (user as any)?.perfil_inicial !== "cliente" ? <ListRow testID="profile-adicionais" title="Adicionais" sub="Comprar créditos e serviços adicionais" onPress={() => router.push("/adicionais" as any)} /> : null}</> : null}
        {!func ? <><ListRow testID="profile-office" title="Dados do escritório" sub="Equipe, clientes, casos e marca própria" onPress={() => router.push("/escritorio" as any)} /></> : null}
        {!func ? <>{compraNoApp() ? <ListRow testID="profile-plans" title="Planos para escritório" sub="Escritório, Pro e Multi" onPress={goPlans} /> : null}</> : null}
        {!func ? <>{compraNoApp() ? <ListRow testID="profile-referral" title="Indique e ganhe" onPress={() => router.push("/referral")} /> : null}</> : null}
        {!func ? <><ListRow testID="profile-govbr" title="Como usar o Meu INSS" onPress={() => router.push("/govbr")} /></> : null}
        <ListRow testID="profile-privacy" title="Privacidade e dados" onPress={openPrivacy} />
        <ListRow testID="profile-ia" title="Uso de inteligência artificial" sub={(user as any)?.ia_consent_at ? "Aceito · toque para ver ou retirar" : "Aceite pendente"} onPress={() => router.push("/consentimento-ia" as any)} />
        {user?.role === "admin" ? <ListRow testID="profile-admin" title="Painel da equipe" onPress={() => router.push("/admin")} /> : null}
      </View>

      <View>
        <SectionLabel>Ajuda</SectionLabel>
        <ListRow testID="profile-support" title="Ajuda e suporte" sub="Mensagem para a equipe, guia do app e atendente" onPress={() => router.push("/help" as any)} />
        <ListRow testID="profile-terms" title="Termos e privacidade" onPress={() => Linking.openURL(TERMS_URL)} />
        <ListRow testID="profile-fontes" title="Termo de isenção, aviso legal e fontes oficiais" sub="Ver aviso legal e todas as fontes oficiais" onPress={() => router.push("/fontes")} />
      </View>

      <Pressable testID="logout-button" onPress={signOut} accessibilityRole="button" style={styles.link}>
        <Text style={styles.linkT}>Sair da conta</Text>
      </Pressable>

      <OfficialNotice testID="profile-official-notice" />

      {!user?.real_role && !["admin", "doctor", "lawyer"].includes(user?.role || "") && !delAsk ? (
        <Pressable testID="profile-delete-account" onPress={() => setDelAsk(true)} style={styles.link} accessibilityRole="button">
          <Text style={styles.delText}>Excluir meus dados agora</Text>
        </Pressable>
      ) : delAsk ? (
        <View style={styles.delBox} testID="profile-delete-box">
          <Text style={styles.fieldLabel}>Excluir os seus dados agora?</Text>
          <Text style={styles.muted}>A exclusão é imediata e definitiva: apagamos a sua conta, os seus documentos (CNIS, PPP e outros), as análises e os cálculos. Não dá para desfazer.</Text>
          {delErr ? <Text style={[styles.muted, { color: colors.error, fontWeight: "700" }]}>{delErr}</Text> : null}
          <PrimaryButton testID="profile-delete-confirm" title="Sim, excluir minha conta" variant="danger" loading={delBusy} onPress={deleteAccount} />
          <PrimaryButton testID="profile-delete-cancel" title="Cancelar" variant="outline" onPress={() => setDelAsk(false)} />
        </View>
      ) : null}
    </ScrollView>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { gap: spacing.md, paddingBottom: spacing.xxl, width: "100%", maxWidth: 1800, alignSelf: "center" },
  title: { fontSize: 34, fontWeight: "800", color: colors.onSurface },
  head: { flexDirection: "row", alignItems: "center", gap: spacing.lg, paddingVertical: spacing.md, borderBottomWidth: 1, borderBottomColor: colors.divider },
  name: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  email: { fontSize: fontSize.sm, color: colors.muted, marginTop: 2 },
  planRow: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.md, marginVertical: spacing.sm },
  pill: { paddingHorizontal: spacing.lg, minHeight: 48, justifyContent: "center", borderRadius: radius.pill, backgroundColor: colors.brandTertiary },
  pillT: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  muted: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  link: { minHeight: 48, justifyContent: "center", alignSelf: "flex-start" },
  linkT: { fontSize: fontSize.base, fontWeight: "600", color: colors.brandPrimary },
  form: { gap: spacing.sm, paddingVertical: spacing.md, borderBottomWidth: 1, borderBottomColor: colors.divider },
  input: { minHeight: 56, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.base, color: colors.onSurface, backgroundColor: colors.surfaceSecondary },
  fieldLabel: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  delText: { fontSize: fontSize.sm, color: colors.error, fontWeight: "600", textDecorationLine: "underline" },
  delBox: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.error },
});
