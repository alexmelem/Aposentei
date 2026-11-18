import { useCallback, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View, RefreshControl } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { Logo } from "@/src/components/Logo";
import { HelpButton } from "@/src/components/HelpButton";
import { AnalysisBubble } from "@/src/components/AnalysisBubble";
import { OfficialNotice } from "@/src/components/OfficialNotice";
import { useConfig } from "@/src/utils/config";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";
import { api } from "@/src/utils/api";

type TriageOut = { triage_id: string; recommended_benefit?: string | null; benefit_name?: string | null; created_at: string };
type Adhesion = { adhesion_id: string; with_lawyer: boolean; installments: number; installment_value?: number } | null;

export default function Home() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { user } = useAuth();
  const cfg = useConfig();
  const [triage, setTriage] = useState<TriageOut | null>(null);
  const [adhesion, setAdhesion] = useState<Adhesion>(null);
  const [docsCount, setDocsCount] = useState(0);
  const [apptsCount, setApptsCount] = useState(0);
  const [refreshing, setRefreshing] = useState(false);
  const [story, setStory] = useState<string | null>(null);
  const [pending, setPending] = useState<{ key: string; title: string; text: string; route: string }[]>([]);
  const [retire, setRetire] = useState<{ date: string; rule?: string; future: boolean; today: string; prebooked?: boolean } | null>(null);

  const load = useCallback(async () => {
    setRefreshing(true);
    try {
      api<any>("/retirement").then(setRetire).catch(() => {});
      api<any>("/testimonial").then((r) => setStory(r.eligible ? (r.testimonial?.status || "novo") : null)).catch(() => {});
      const [t, a, d, ap, g] = await Promise.all([
        api<TriageOut | null>("/triage/latest").catch(() => null),
        api<Adhesion>("/adhesion").catch(() => null),
        api<any[]>("/documents").catch(() => []),
        api<any[]>("/appointments").catch(() => []),
        api<any[]>("/pending").catch(() => []),
      ]);
      setTriage(t); setAdhesion(a); setDocsCount(d?.length || 0); setApptsCount(ap?.length || 0); setPending(g || []);
    } finally { setRefreshing(false); }
  }, []);

  useFocusEffect(useCallback(() => { load(); }, [load]));

  const step = triage ? (adhesion ? (docsCount > 0 ? 3 : 2) : 1) : 0;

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

        {retire?.future ? (
          <Pressable testID="home-countdown" style={styles.countdown} onPress={() => router.push("/cnis")} accessibilityRole="button">
            <MaterialCommunityIcons name="calendar-clock" size={40} color={colors.accent} />
            <View style={{ flex: 1 }}>
              <Text style={styles.countLabel}>Falta para a sua aposentadoria</Text>
              <Text style={styles.countValue} testID="home-countdown-value">{countdown(retire.today, retire.date)}</Text>
              <Text style={styles.countSub}>Data provável: {retire.date.split("-").reverse().join("/")}{retire.prebooked ? " · pedido já contratado" : ""}. Previsão sujeita à documentação.</Text>
            </View>
            <MaterialCommunityIcons name="chevron-right" size={28} color={colors.onBrandSecondary} />
          </Pressable>
        ) : null}

        {pending.map((it) => (
          <Pressable key={it.key} testID={`home-pending-${it.key}`} style={styles.pending} onPress={() => router.push(it.route as any)} accessibilityRole="button">
            <MaterialCommunityIcons name="alert-circle" size={32} color={colors.warning} />
            <View style={{ flex: 1 }}>
              <Text style={styles.pendingTitle}>Pendente: {it.title}</Text>
              <Text style={styles.actionSub}>{it.text}</Text>
            </View>
            <MaterialCommunityIcons name="chevron-right" size={28} color={colors.muted} />
          </Pressable>
        ))}

        {story === "novo" ? (
          <ActionCard testID="go-testimonial" icon="star-circle" color={colors.success}
            title="Conte sua história" subtitle="Seu benefício saiu! Deixe seu depoimento"
            onPress={() => router.push("/testimonial")} />
        ) : null}

        {/* Big CTA voice */}
        <Pressable testID="home-voice-ask" style={styles.heroCard} onPress={() => router.push("/voice")}>
          <View style={styles.heroIcon}><MaterialCommunityIcons name="microphone" size={46} color="#FFFFFF" /></View>
          <View style={{ flex: 1 }}>
            <Text style={styles.heroTitle}>{cfg?.welcome_title || "Falar com o atendente"}</Text>
            <Text style={styles.heroSub}>{cfg?.welcome_text || "Toque, fale o que está acontecendo e nós te ajudamos"}</Text>
          </View>
          <MaterialCommunityIcons name="chevron-right" size={32} color="#FFFFFF" />
        </Pressable>

        <HelpButton step="Início" testID="home-help" />

        {/* Progress tracker */}
        <View style={styles.progressCard}>
          <Text style={styles.sectionTitle}>Como está seu pedido</Text>
          <Step n={1} label="Fazer a triagem" done={step >= 1} active={step === 0} />
          <Step n={2} label="Aceitar os termos" done={step >= 2} active={step === 1} />
          <Step n={3} label="Enviar seus documentos" done={step >= 3} active={step === 2} />
          <Step n={4} label="Pedido pronto para o INSS" done={false} active={step >= 3} />
        </View>

        <Text style={styles.sectionTitle}>O que você quer fazer</Text>

        <ActionCard testID="go-support" icon="headset" color={colors.success}
          title="Atendimento e Suporte" subtitle="Tire suas dúvidas na hora"
          onPress={() => router.push("/support")} />

        {!triage ? (
          <ActionCard testID="go-triage" icon="clipboard-list" color={colors.brandPrimary}
            title="Descobrir meu pedido" subtitle="Perguntas de Sim ou Não"
            onPress={() => router.push("/(onboarding)/quiz")} />
        ) : (
          <ActionCard testID="go-analysis" icon="clipboard-check" color={colors.brandPrimary}
            title="Minha análise" subtitle={triage.benefit_name || "Ver resultado"}
            onPress={() => router.push("/analysis")} />
        )}

        {String(triage?.recommended_benefit || "").startsWith("aposentadoria") ? (
          <ActionCard testID="go-cnis" icon="calculator" color={colors.brandPrimary}
            title="Quando vou me aposentar?" subtitle="Enviar CNIS e ver a data provável"
            onPress={() => router.push("/cnis")} />
        ) : null}

        <ActionCard testID="go-referral" icon="gift" color={colors.brandPrimary}
          title="Indique e ganhe" subtitle="Desconto para você e seu amigo"
          onPress={() => router.push("/referral")} />

        <ActionCard testID="go-documents" icon="file-document-multiple" color={colors.brandSecondary}
          title="Enviar documentos" subtitle={`${docsCount} documento(s) enviados`}
          onPress={() => router.push("/documents")} />

        <ActionCard testID="go-govbr" icon="shield-account" color={colors.warning}
          title="Como entrar no Meu INSS" subtitle="Passo-a-passo didático"
          onPress={() => router.push("/govbr")} />

        <ActionCard testID="go-notifications" icon="bell-ring" color={colors.brandSecondary}
          title="Andamento do pedido" subtitle="Avisos semanais da equipe"
          onPress={() => router.push("/notifications")} />

        <ActionCard testID="go-billing" icon="cash-multiple" color={colors.success}
          title="Meu financeiro" subtitle="Boletos e desconto automático"
          onPress={() => router.push("/billing")} />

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

function Step({ n, label, done, active }: { n: number; label: string; done: boolean; active: boolean }) {
  return (
    <View style={styles.stepRow}>
      <View style={[styles.stepBullet, done && { backgroundColor: colors.success }, active && !done && { backgroundColor: colors.brandPrimary }]}>
        {done ? <MaterialCommunityIcons name="check" size={22} color="#FFFFFF" /> : <Text style={styles.stepNum}>{n}</Text>}
      </View>
      <Text style={[styles.stepLabel, (done || active) && { color: colors.onSurface, fontWeight: "700" }]}>{label}</Text>
    </View>
  );
}

function ActionCard({ title, subtitle, icon, color, onPress, testID }: { title: string; subtitle: string; icon: any; color: string; onPress: () => void; testID?: string }) {
  return (
    <Pressable testID={testID} onPress={onPress} style={({ pressed }) => [styles.action, { opacity: pressed ? 0.85 : 1 }]}>
      <View style={[styles.actionIcon, { backgroundColor: color }]}>
        <MaterialCommunityIcons name={icon} size={32} color="#FFFFFF" />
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
  countdown: { flexDirection: "row", gap: spacing.md, alignItems: "center", padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.brandSecondary },
  countLabel: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onBrandSecondary },
  countValue: { fontSize: fontSize.xl, fontWeight: "900", color: colors.accent },
  countSub: { fontSize: fontSize.sm, color: colors.onBrandSecondary, lineHeight: 22 },
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { paddingHorizontal: spacing.md, gap: spacing.md },
  header: { flexDirection: "row", alignItems: "center", gap: spacing.md, marginBottom: spacing.sm },
  hello: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface },
  subHello: { fontSize: fontSize.sm, color: colors.muted, fontWeight: "600" },
  heroCard: { backgroundColor: colors.brandPrimary, borderRadius: radius.lg, padding: spacing.lg, flexDirection: "row", alignItems: "center", gap: spacing.md, minHeight: 110 },
  heroIcon: { width: 68, height: 68, borderRadius: 34, backgroundColor: "rgba(255,255,255,0.18)", alignItems: "center", justifyContent: "center" },
  heroTitle: { color: "#FFFFFF", fontSize: fontSize.lg, fontWeight: "800" },
  heroSub: { color: "#E3ECFF", fontSize: fontSize.sm, marginTop: 2 },
  progressCard: { backgroundColor: colors.surfaceSecondary, borderRadius: radius.md, padding: spacing.md, gap: spacing.sm },
  sectionTitle: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, marginTop: spacing.sm },
  stepRow: { flexDirection: "row", alignItems: "center", gap: spacing.md, paddingVertical: 6 },
  stepBullet: { width: 36, height: 36, borderRadius: 18, backgroundColor: colors.border, alignItems: "center", justifyContent: "center" },
  stepNum: { color: colors.onSurface, fontWeight: "800", fontSize: 16 },
  stepLabel: { flex: 1, fontSize: fontSize.base, color: colors.muted },
  action: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.md, backgroundColor: colors.surface, borderWidth: 2, borderColor: colors.border, borderRadius: radius.md, minHeight: 84 },
  actionIcon: { width: 56, height: 56, borderRadius: 16, alignItems: "center", justifyContent: "center" },
  actionTitle: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  actionSub: { fontSize: fontSize.sm, color: colors.muted, marginTop: 2 },
  pending: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.md, minHeight: 72, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning, backgroundColor: colors.surface },
  pendingTitle: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
});
