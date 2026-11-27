import { useCallback, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View, RefreshControl } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { Logo } from "@/src/components/Logo";
import { AnalysisBubble } from "@/src/components/AnalysisBubble";
import { OfficialNotice } from "@/src/components/OfficialNotice";
import { useConfig } from "@/src/utils/config";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";
import { api } from "@/src/utils/api";

type TriageOut = { triage_id: string; recommended_benefit?: string | null; benefit_name?: string | null; created_at: string };

function Tile({ testID, icon, color, title, sub, onPress }: { testID: string; icon: any; color: string; title: string; sub: string; onPress: () => void }) {
  return (
    <Pressable testID={testID} onPress={onPress} accessibilityRole="button" accessibilityLabel={`${title}. ${sub}`} style={({ pressed }) => [styles.tile, pressed && { opacity: 0.85 }]}>
      <View style={[styles.tileIcon, { backgroundColor: color + "18" }]}><MaterialCommunityIcons name={icon} size={28} color={color} /></View>
      <Text style={styles.tileTitle} numberOfLines={1}>{title}</Text>
      <Text style={styles.tileSub} numberOfLines={1}>{sub}</Text>
    </Pressable>
  );
}

export default function Home() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { user } = useAuth();
  const cfg = useConfig();
  const [triage, setTriage] = useState<TriageOut | null>(null);
  const [docsCount, setDocsCount] = useState(0);
  const [apptsCount, setApptsCount] = useState(0);
  const [refreshing, setRefreshing] = useState(false);
  const [story, setStory] = useState<string | null>(null);
  const [check, setCheck] = useState<{ total: number; done: number; pending: number; ready: boolean; items: { key: string; title: string; done: boolean }[] } | null>(null);
  const [more, setMore] = useState(false);
  const [hasPlan, setHasPlan] = useState<boolean | null>(null);
  const [legal, setLegal] = useState(false);
  const [caseInfo, setCaseInfo] = useState<{ status_label?: string; protocolo?: string } | null>(null);
  const [retire, setRetire] = useState<{ date: string; rule?: string; future: boolean; today: string; prebooked?: boolean } | null>(null);

  const load = useCallback(async () => {
    setRefreshing(true);
    try {
      api<any>("/retirement").then(setRetire).catch(() => {});
      api<any>("/testimonial").then((r) => setStory(r.eligible ? (r.testimonial?.status || "novo") : null)).catch(() => {});
      const [t, d, ap, g] = await Promise.all([
        api<TriageOut | null>("/triage/latest").catch(() => null),
        api<any[]>("/documents").catch(() => []),
        api<any[]>("/appointments").catch(() => []),
        api<any>("/checklist").catch(() => null),
      ]);
      api<any>("/adhesion").then((a) => { setHasPlan(!!a && !a.rescinded_at); setLegal(!!a && !a.rescinded_at && !!a.with_lawyer); }).catch(() => {});
      api<any>("/case").then(setCaseInfo).catch(() => {});
      setTriage(t); setDocsCount(d?.length || 0); setApptsCount(ap?.length || 0); setCheck(g);
    } finally { setRefreshing(false); }
  }, []);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  const nextTodo = check?.items.find((i) => !i.done);

  return (
    <View style={styles.root} testID="home-screen">
      <ScrollView
        contentContainerStyle={[styles.scroll, { paddingTop: insets.top + spacing.lg, paddingBottom: spacing.xxl }]}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={load} tintColor={colors.brandPrimary} />}
      >
        <View style={styles.header}>
          <Logo size={52} showText={false} />
          <View style={{ flex: 1 }}>
            <Text style={styles.hello}>Olá, {user?.name?.split(" ")[0] || "amigo(a)"}</Text>
            <Text style={styles.subHello}>Aposentei!</Text>
          </View>
        </View>


        <AnalysisBubble hasTriage={!!triage} />

        {caseInfo?.status_label ? (
          <ActionCard testID="home-case-status" icon="file-check" color={colors.brandPrimary}
            title={`Seu pedido: ${caseInfo.status_label}`} subtitle={caseInfo.protocolo ? `Protocolo ${caseInfo.protocolo}. Toque para ver o andamento.` : "Toque para ver o andamento."}
            onPress={() => router.push("/notifications")} />
        ) : null}

        {legal ? (
          <Pressable testID="home-legal-chat" onPress={() => router.push("/juridico" as any)} style={styles.legalCard} accessibilityRole="button">
            <MaterialCommunityIcons name="scale-balance" size={36} color={colors.onBrandPrimary} />
            <View style={{ flex: 1 }}>
              <Text style={styles.legalH}>Falar com o meu advogado</Text>
              <Text style={styles.legalT}>Chat por texto e áudio, sempre aberto no seu Plano Jurídico</Text>
            </View>
          </Pressable>
        ) : null}
        {hasPlan === false && !caseInfo ? (
          <View style={styles.planBanner} testID="home-plan-banner">
            <View style={styles.planHead}>
              <MaterialCommunityIcons name="hand-heart" size={32} color={colors.brandPrimary} />
              <View style={{ flex: 1 }}>
                <Text style={styles.planTitle}>Quer ajuda com o seu pedido?</Text>
                <Text style={styles.planSub}>Nossa equipe ou um advogado cuida de tudo.</Text>
              </View>
            </View>
            <View style={styles.payBadge} testID="home-plan-paylater">
              <MaterialCommunityIcons name="cash-clock" size={22} color={colors.success} />
              <Text style={styles.payBadgeT}>Você só paga depois que o INSS conceder o benefício e você começar a receber. Hoje: R$ 0.</Text>
            </View>
            <Pressable testID="home-plan-see" style={styles.planBtn} onPress={() => router.push("/plans")} accessibilityRole="button">
              <Text style={styles.planBtnT}>Ver os planos</Text>
              <MaterialCommunityIcons name="chevron-right" size={26} color={colors.onBrandPrimary} />
            </Pressable>
            <Pressable testID="home-plan-doubts" style={styles.planLink} onPress={() => router.push({ pathname: "/help", params: { purpose: "duvidas" } })} accessibilityRole="button">
              <MaterialCommunityIcons name="account-question" size={22} color={colors.brandPrimary} />
              <Text style={styles.planLinkT}>Tirar dúvidas com a equipe</Text>
            </Pressable>
          </View>
        ) : null}

        {triage && check && check.pending > 0 && !caseInfo ? (
          <Pressable testID="home-pending" style={styles.pending} onPress={() => router.push("/checklist")} accessibilityRole="button">
            <View style={styles.pendingBadge}><Text style={styles.pendingNum} testID="home-pending-count">{check.pending}</Text></View>
            <View style={{ flex: 1 }}>
              <Text style={styles.pendingTitle}>{check.pending === 1 ? "Falta 1 coisa para o seu pedido" : `Faltam ${check.pending} coisas para o seu pedido`}</Text>
              <Text style={styles.pendingSub}>{nextTodo ? `Próximo passo: ${nextTodo.title}. ` : ""}Toque para ver.</Text>
            </View>
            <MaterialCommunityIcons name="chevron-right" size={32} color={colors.onBrandTertiary} />
          </Pressable>
        ) : null}

        {triage && check?.ready ? (
          <ActionCard testID="home-ready" icon="check-decagram" color={colors.success}
            title="Tudo entregue" subtitle="Nossa equipe vai apresentar o seu pedido"
            onPress={() => router.push("/checklist")} />
        ) : null}

        {retire?.future ? (
          <Pressable testID="home-countdown" style={styles.countdown} onPress={() => router.push("/cnis")} accessibilityRole="button">
            <MaterialCommunityIcons name="calendar-clock" size={40} color={colors.accent} />
            <View style={{ flex: 1 }}>
              <Text style={styles.countLabel}>Falta para a sua aposentadoria</Text>
              <Text style={styles.countValue} testID="home-countdown-value">{countdown(retire.today, retire.date)}</Text>
            </View>
            <MaterialCommunityIcons name="chevron-right" size={28} color={colors.onBrandSecondary} />
          </Pressable>
        ) : null}

        {story === "novo" ? (
          <ActionCard testID="go-testimonial" icon="star-circle" color={colors.success}
            title="Conte sua história" subtitle="Seu benefício saiu! Deixe seu depoimento"
            onPress={() => router.push("/testimonial")} />
        ) : null}

        <Pressable testID="home-voice-ask" style={styles.heroCard} onPress={() => router.push("/voice")}>
          <View style={styles.heroIcon}><MaterialCommunityIcons name="microphone" size={40} color={colors.onBrandPrimary} /></View>
          <View style={{ flex: 1 }}>
            <Text style={styles.heroTitle}>{cfg?.welcome_title || "Falar com o atendente"}</Text>
            <Text style={styles.heroSub}>{cfg?.welcome_text || "Toque, fale o que está acontecendo e nós te ajudamos"}</Text>
          </View>
          <MaterialCommunityIcons name="chevron-right" size={32} color={colors.onBrandPrimary} />
        </Pressable>

        <View style={styles.grid}>
          {triage ? <Tile testID="go-checklist" icon="clipboard-check" color={colors.brandPrimary} title="Meu pedido" sub={check ? `${check.done} de ${check.total} prontos` : "O que falta"} onPress={() => router.push("/checklist")} /> : null}
          <Tile testID="go-conferencia" icon="clipboard-check-outline" color={colors.brandPrimary} title="Conferência por IA" sub="CNIS e PPP item por item" onPress={() => router.push("/conferencia" as any)} />
          <Tile testID="go-documents" icon="file-document-multiple" color={colors.brandSecondary} title="Documentos" sub={`${docsCount} enviado(s)`} onPress={() => router.push("/documents")} />
          <Tile testID="home-medical" icon="stethoscope" color={colors.brandPrimary} title="Médico e laudo" sub="Consulta ou laudo" onPress={() => router.push("/(tabs)/medico")} />
          <Tile testID="go-support" icon="headset" color={colors.success} title="Suporte" sub="Tire dúvidas" onPress={() => router.push("/support")} />
        </View>

        <Pressable testID="home-more" onPress={() => setMore(!more)} style={styles.more} accessibilityRole="button" accessibilityState={{ expanded: more }}>
          <Text style={styles.moreT}>{more ? "Mostrar menos" : "Mais opções"}</Text>
          <MaterialCommunityIcons name={more ? "chevron-up" : "chevron-down"} size={28} color={colors.brandPrimary} />
        </Pressable>

        {more ? (
          <>
            {String(triage?.recommended_benefit || "").startsWith("aposentadoria") ? (
              <ActionCard testID="go-cnis" icon="calculator" color={colors.brandPrimary}
                title="Quando vou me aposentar?" subtitle="Enviar CNIS e ver a data provável"
                onPress={() => router.push("/cnis")} />
            ) : null}

            <ActionCard testID="go-notifications" icon="bell-ring" color={colors.brandSecondary}
              title="Andamento do pedido" subtitle="Avisos semanais da equipe"
              onPress={() => router.push("/notifications")} />

            <ActionCard testID="go-billing" icon="cash-multiple" color={colors.success}
              title="Meu financeiro" subtitle="Boletos e desconto automático"
              onPress={() => router.push("/billing")} />

            <ActionCard testID="go-govbr" icon="shield-account" color={colors.warning}
              title="Como entrar no Meu INSS" subtitle="Passo-a-passo didático"
              onPress={() => router.push("/govbr")} />

            <ActionCard testID="go-referral" icon="gift" color={colors.brandPrimary}
              title="Indique e ganhe" subtitle="Desconto para você e seu amigo"
              onPress={() => router.push("/referral")} />

            {story && story !== "novo" ? (
              <ActionCard testID="go-testimonial-status" icon="star-circle" color={colors.success}
                title="Meu depoimento" subtitle={story === "aprovado" ? "Publicado na nossa página" : story === "recusado" ? "Não publicado — escreva de novo" : "Aguardando aprovação"}
                onPress={() => router.push("/testimonial")} />
            ) : null}

            {apptsCount > 0 ? (
              <ActionCard testID="go-appointments" icon="calendar-clock" color={colors.brandSecondary}
                title="Minhas reuniões" subtitle={`${apptsCount} agendada(s)`}
                onPress={() => router.push("/appointments")} />
            ) : null}
          </>
        ) : null}

        <OfficialNotice testID="home-official-notice" />
      </ScrollView>
    </View>
  );
}

/** "27 meses e 12 dias" entre duas datas ISO (aaaa-mm-dd). */
function countdown(from: string, to: string) {
  const [y1, m1, d1] = from.split("-").map(Number);
  const [y2, m2, d2] = to.split("-").map(Number);
  let months = (y2 - y1) * 12 + (m2 - m1);
  let days = d2 - d1;
  if (days < 0) { months -= 1; days += new Date(y2, m2 - 1, 0).getDate(); }
  const mm = months > 0 ? `${months} ${months === 1 ? "mês" : "meses"}` : "";
  const dd = `${days} ${days === 1 ? "dia" : "dias"}`;
  return mm ? `${mm} e ${dd}` : dd;
}

function ActionCard({ title, subtitle, icon, color, onPress, testID }: { title: string; subtitle: string; icon: any; color: string; onPress: () => void; testID?: string }) {
  return (
    <Pressable testID={testID} onPress={onPress} style={({ pressed }) => [styles.action, { opacity: pressed ? 0.85 : 1 }]}>
      <View style={[styles.actionIcon, { backgroundColor: color }]}>
        <MaterialCommunityIcons name={icon} size={32} color={colors.onBrandPrimary} />
      </View>
      <View style={{ flex: 1 }}>
        <Text style={styles.actionTitle}>{title}</Text>
        <Text style={styles.actionSub}>{subtitle}</Text>
      </View>
      <MaterialCommunityIcons name="chevron-right" size={28} color={colors.muted} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  legalCard: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.brandPrimary, minHeight: 72 },
  legalH: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onBrandPrimary },
  legalT: { fontSize: fontSize.sm, color: colors.onBrandPrimary },
  planBanner: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border },
  planHead: { flexDirection: "row", gap: spacing.sm, alignItems: "center" },
  planTitle: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  planSub: { fontSize: fontSize.base, color: colors.muted, lineHeight: 24 },
  payBadge: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  payBadgeT: { flex: 1, fontSize: fontSize.sm, fontWeight: "700", color: colors.success, lineHeight: 22 },
  planBtn: { minHeight: 56, borderRadius: radius.md, backgroundColor: colors.brandPrimary, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 4 },
  planBtnT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onBrandPrimary },
  planLink: { minHeight: 48, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: 6 },
  planLinkT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  countdown: { flexDirection: "row", gap: spacing.md, alignItems: "center", padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.brandSecondary },
  countLabel: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onBrandSecondary },
  countValue: { fontSize: fontSize.xl, fontWeight: "900", color: colors.accent },
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { paddingHorizontal: spacing.md, gap: spacing.lg },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  tile: { flexBasis: "47%", flexGrow: 1, gap: 4, padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary, minHeight: 112 },
  tileIcon: { width: 44, height: 44, borderRadius: 14, alignItems: "center", justifyContent: "center", marginBottom: 4 },
  tileTitle: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  tileSub: { fontSize: fontSize.sm, color: colors.muted },
  header: { flexDirection: "row", alignItems: "center", gap: spacing.md, marginBottom: spacing.sm },
  hello: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  subHello: { fontSize: fontSize.sm, color: colors.muted, fontWeight: "600" },
  heroCard: { backgroundColor: colors.brandPrimary, borderRadius: radius.lg, padding: spacing.lg, flexDirection: "row", alignItems: "center", gap: spacing.md, minHeight: 96 },
  heroIcon: { width: 60, height: 60, borderRadius: 30, backgroundColor: "rgba(255,255,255,0.18)", alignItems: "center", justifyContent: "center" },
  heroTitle: { color: colors.onBrandPrimary, fontSize: fontSize.lg, fontWeight: "800" },
  heroSub: { color: colors.onBrandPrimary, fontSize: fontSize.sm, marginTop: 2 },
  action: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.md, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, minHeight: 72 },
  actionIcon: { width: 48, height: 48, borderRadius: 14, alignItems: "center", justifyContent: "center" },
  actionTitle: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  actionSub: { fontSize: fontSize.sm, color: colors.muted, marginTop: 2 },
  pending: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.md, minHeight: 80, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.warning, backgroundColor: colors.brandTertiary },
  pendingBadge: { width: 44, height: 44, borderRadius: 22, backgroundColor: colors.warning, alignItems: "center", justifyContent: "center" },
  pendingNum: { color: colors.surface, fontSize: fontSize.xl, fontWeight: "900" },
  pendingTitle: { fontSize: fontSize.lg, fontWeight: "900", color: colors.onBrandTertiary },
  pendingSub: { fontSize: fontSize.base, color: colors.onBrandTertiary, marginTop: 2, lineHeight: 24 },
  more: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs, minHeight: 48 },
  moreT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
});
