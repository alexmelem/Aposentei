import AsyncStorage from "@react-native-async-storage/async-storage";
import { OfficialBanner } from "@/src/components/OfficialNotice";
import { useCallback, useState } from "react";
import { Platform, Pressable, ScrollView, StyleSheet, Text, View, RefreshControl, useWindowDimensions } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { Redirect, useFocusEffect, useRouter } from "expo-router";
import { PrazoRecurso } from "@/src/components/prazos/PrazoRecurso";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { OutrosPerfis } from "@/src/components/home/OutrosPerfis";
import { Vitrine } from "@/src/components/home/Vitrine";
import { ConsultasLista } from "@/src/components/consultas/ConsultasLista";
import { QuizPerfil } from "@/src/components/home/QuizPerfil";
import { PainelPerfil } from "@/src/components/home/PainelPerfil";
import { Vantagens } from "@/src/components/home/Vantagens";
import { Logo } from "@/src/components/Logo";
import { AposenteiTelaServicosTrilha } from "@/src/screens/AposenteiTelaServicosTrilha";
import { ListRow, Avatar } from "@/src/components/ui/ListRow";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";
import { api } from "@/src/utils/api";
import { compraNoApp } from "@/src/utils/compras";

type TriageOut = { triage_id: string; recommended_benefit?: string | null; benefit_name?: string | null; created_at: string };

/** Tela inicial no estilo das referências: pergunta grande, cartão "continuar de onde parei", Caminhos em linhas e atalhos. */
const PERFIL_NOME: Record<string, string> = { consumidor: "Você e sua família", anterior: "Você e sua família", escritorio: "Advogados e escritórios", membro: "Advogados e escritórios", contabil: "Contadores", empresa: "Empresas" };

export default function Home() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { width } = useWindowDimensions();
  const wide = width >= 900;
  const { user } = useAuth();
  const [triage, setTriage] = useState<TriageOut | null>(null);
  const [docsCount, setDocsCount] = useState(0);
  const [refreshing, setRefreshing] = useState(false);
  const [story, setStory] = useState<string | null>(null);
  const [check, setCheck] = useState<{ total: number; done: number; pending: number; ready: boolean; items: { key: string; title: string; done: boolean }[] } | null>(null);
  const [more, setMore] = useState(false);
  const [rk, setRk] = useState(0);
  const [caseInfo, setCaseInfo] = useState<{ status_label?: string; protocolo?: string } | null>(null);
  useFocusEffect(useCallback(() => {  // voltou do cadastro pelo link da campanha: retoma o resgate
    if (!user) return;
    AsyncStorage.getItem("campanha_pendente").then((c) => { if (c) router.push({ pathname: "/campanha/[code]", params: { code: c } } as any); }).catch(() => {});
  }, [user, router]));
  const [retire, setRetire] = useState<{ date: string; rule?: string; future: boolean; today: string; prebooked?: boolean } | null>(null);

  const ehProf = ["contabil", "empresa"].includes((user as any)?.perfil_inicial);
  const load = useCallback(async () => {
    if (!user || !ehProf) return;  // visitante e consumidor (Início = Serviços e Trilha) não usam estes dados
    setRefreshing(true);
    try {
      api<any>("/retirement").then(setRetire).catch(() => {});
      api<any>("/testimonial").then((r) => setStory(r.eligible ? (r.testimonial?.status || "novo") : null)).catch(() => {});
      const [t, d, g] = await Promise.all([
        api<TriageOut | null>("/triage/latest").catch(() => null),
        api<any[]>("/documents").catch(() => []),
        api<any>("/checklist").catch(() => null),
      ]);
      api<any>("/case").then(setCaseInfo).catch(() => {});
      setTriage(t); setDocsCount(d?.length || 0); setCheck(g);
    } finally { setRefreshing(false); }
  }, [user, ehProf]);

  useFocusEffect(useCallback(() => { load(); }, [load]));
  // visitante: antes da tela inicial escolhe o perfil, que define os serviços mostrados
  const [pv, setPv] = useState<string | null | undefined>(undefined);
  useFocusEffect(useCallback(() => { if (!user) AsyncStorage.getItem("perfil_visitante").then(setPv); }, [user]));

  if (!user && pv === null) return <Redirect href={"/perfil-inicial" as any} />;
  if (Platform.OS === "web" && ["escritorio", "membro", "contabil", "empresa"].includes((user as any)?.perfil_inicial)) return <Redirect href={"/escritorio" as any} />;  // profissional abre no espaço dele
  const prof = ["contabil", "empresa"].includes((user as any)?.perfil_inicial) ? ((user as any).perfil_inicial as "contabil" | "empresa") : null;
  // consumidor com conta: o Início é a tela de Serviços e Trilha do próprio atendimento (visitante segue com a vitrine e o cadastro)
  if (user && !prof) return <AposenteiTelaServicosTrilha casoId="meu-caso" perfilInicial="consumidor" jaPossuiContaCadastrada />;
  const nextTodo = check?.items.find((i) => !i.done);
  const cont = caseInfo?.status_label
    ? { title: "Andamento do meu pedido", sub: caseInfo.status_label, to: "/notifications" }
    : triage
      ? { title: "Meu pedido", sub: nextTodo ? `Próximo passo: ${nextTodo.title}` : check?.ready ? "Tudo entregue" : "Veja o que falta", to: "/checklist" }
      : { title: "Entender o meu caso", sub: "Grátis. Responda algumas perguntas simples", to: user ? "/analysis" : "/(onboarding)/quiz" };

  return (
    <View style={styles.root} testID="home-screen">
      <ScrollView
        contentContainerStyle={[styles.scroll, { paddingTop: insets.top + spacing.lg, paddingHorizontal: wide ? spacing.xl : spacing.lg }]}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={() => { setRk((k) => k + 1); load(); }} tintColor={colors.brandPrimary} />}
      >
        <OfficialBanner testID="home-official-banner" />
        <View style={styles.top}>
          <Logo size={44} horizontal />
          <Pressable testID="home-avatar" accessibilityRole="button" accessibilityLabel="Abrir minha conta" onPress={() => router.push("/(tabs)/profile" as any)} hitSlop={8}>
            <Avatar size={48} />
          </Pressable>
        </View>

        <View style={styles.headBlock}>
          <Text style={[styles.h1, wide && { fontSize: 44, lineHeight: 52 }]} testID="home-question">{prof === "contabil" ? "Painel da contabilidade" : prof === "empresa" ? "Painel da empresa" : "O que você quer resolver hoje?"}</Text>
          <Text style={styles.lead}>{user?.name ? `Olá, ${user.name.split(" ")[0]}. ` : ""}{prof ? "Suas ferramentas estão logo abaixo." : "Escolha por onde começar."}</Text>
          {user && !prof ? <PrazoRecurso testID="home-prazo" /> : null}
          {user && !prof ? <ConsultasLista modo="consumidor" limite={3} titulo="Em andamento" verTodas={() => router.push("/consultas" as any)} testID="home-consultas" /> : null}
          {!user ? <Text testID="home-entrar" onPress={() => router.push("/(auth)/pin" as any)} style={[styles.lead, { color: colors.brandPrimary, fontWeight: "700", textDecorationLine: "underline", minHeight: 44 }]} accessibilityRole="link">Já tem conta? Entrar</Text> : null}
          {!user ? (
            <Pressable testID="home-gratis" onPress={() => router.push("/gratis" as any)} accessibilityRole="button"
              style={({ pressed }) => [{ gap: 4, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.success, backgroundColor: colors.surfaceSecondary, marginTop: spacing.sm }, pressed && { opacity: 0.85 }]}>
              <Text style={{ fontSize: fontSize.lg, fontWeight: "800", color: colors.success }}>Usar grátis, sem conta</Text>
              <Text style={[styles.lead, { color: colors.onSurface }]}>Serviços que não precisam de cadastro: descobrir o seu direito, Meu INSS passo a passo e mais.</Text>
            </Pressable>
          ) : null}
        </View>

        {prof ? <PainelPerfil kind={prof} rk={rk} /> : null}
        {prof ? <View testID="home-bloco-pf"><Text style={styles.h2}>Serviços para pessoa física</Text><Text style={styles.lead}>Para você ou sua família, com preço de consumidor.</Text></View> : null}

        {!user && pv && pv !== "consumidor" ? null : <Pressable testID="home-continue" accessibilityRole="button" accessibilityLabel={`${cont.title}. ${cont.sub}. Continuar`}
          onPress={() => router.push(cont.to as any)} style={({ pressed }) => [styles.cont, pressed && { opacity: 0.85 }]}>
          <View style={{ flex: 1, minWidth: 0, gap: 4 }}>
            <Text style={styles.contLabel}>{triage || caseInfo ? "Continuar de onde parei" : "Comece por aqui"}</Text>
            <Text style={styles.contTitle}>{cont.title}</Text>
            <Text style={styles.contSub}>{cont.sub}</Text>
          </View>
          <Text style={styles.contGo}>{triage || caseInfo ? "Continuar" : "Começar"}</Text>
        </Pressable>}

        <Pressable testID="home-trocar-perfil" accessibilityRole="button" accessibilityLabel="Trocar de perfil" onPress={() => router.push("/perfil-inicial" as any)}
          style={({ pressed }) => [styles.trocar, pressed && { opacity: 0.8 }]}>
          <MaterialCommunityIcons name="account-switch" size={22} color={colors.brandPrimary} />
          <Text style={styles.trocarT}>Serviços para: {PERFIL_NOME[String(prof || (user as any)?.perfil_inicial || pv || "consumidor")] || "Você e sua família"}</Text>
          <Text style={styles.trocarL}>Trocar perfil</Text>
        </Pressable>
        <QuizPerfil perfil={String(prof || (user as any)?.perfil_inicial || pv || "consumidor")} testID="home-quiz" />
        <Vitrine />
        {user ? <OutrosPerfis atual={(user as any)?.perfil_inicial === "anterior" ? "consumidor" : String((user as any)?.perfil_inicial || "consumidor")} testID="home-outros-perfis" /> : null}
        <Vantagens perfil={String(prof || pv || "consumidor")} />

        <View testID="home-shortcuts">
          <Text style={styles.h2}>Atalhos</Text>
          <ListRow testID="path-documentos" title="Enviar documentos" sub={docsCount ? `${docsCount} enviado(s)` : "CNIS, PPP, laudos e carta do INSS"} onPress={() => router.push("/(tabs)/documentos" as any)} />
          <ListRow testID="go-support" title="Falar com o suporte" sub="Tire suas dúvidas por mensagem" onPress={() => router.push((user ? "/support" : "/(auth)/ajuda") as any)} />
          {more ? (<>
            {retire?.future ? <ListRow testID="home-countdown" title="Falta para a sua aposentadoria" sub={countdown(retire.today, retire.date)} onPress={() => router.push("/cnis")} /> : null}
            {triage && check && check.pending > 0 && !caseInfo ? <ListRow testID="home-pending" title={check.pending === 1 ? "Falta 1 coisa para o seu pedido" : `Faltam ${check.pending} coisas para o seu pedido`} sub={nextTodo?.title} onPress={() => router.push("/checklist")} /> : null}
            <ListRow testID="go-conferencia" title="Conferência por IA" sub="CNIS e PPP conferidos item por item" onPress={() => router.push("/conferencia" as any)} />
            {String(triage?.recommended_benefit || "").startsWith("aposentadoria") ? <ListRow testID="go-cnis" title="Quando vou me aposentar?" sub="Enviar CNIS e ver a data provável" onPress={() => router.push("/cnis")} /> : null}
            <ListRow testID="go-notifications" title="Andamento do pedido" sub="Avisos do andamento" onPress={() => router.push("/notifications")} />
            {compraNoApp() ? <ListRow testID="go-billing" title="Meu financeiro" sub="Pagamentos e boletos" onPress={() => router.push("/billing")} /> : null}
            <ListRow testID="go-govbr" title="Como entrar no Meu INSS" sub="Passo a passo" onPress={() => router.push("/govbr")} />
            {compraNoApp() ? <ListRow testID="go-referral" title="Indique e ganhe" sub="Desconto na Conferência do CNIS/PPP" onPress={() => router.push("/referral")} /> : null}
            {story ? <ListRow testID="go-testimonial" title={story === "novo" ? "Conte sua história" : "Meu depoimento"} sub={story === "novo" ? "Seu benefício saiu! Deixe seu depoimento" : story === "aprovado" ? "Publicado na nossa página" : story === "recusado" ? "Não publicado. Escreva de novo" : "Aguardando aprovação"} onPress={() => router.push("/testimonial")} /> : null}
          </>) : null}
          <Pressable testID="home-more" onPress={() => setMore(!more)} style={styles.more} accessibilityRole="button" accessibilityState={{ expanded: more }}>
            <Text style={styles.moreT}>{more ? "Mostrar menos" : "Mais opções"}</Text>
            <MaterialCommunityIcons name={more ? "chevron-up" : "chevron-down"} size={26} color={colors.brandPrimary} />
          </Pressable>
        </View>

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

const styles = StyleSheet.create({
  trocar: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surface, marginBottom: spacing.sm },
  trocarT: { flex: 1, fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  trocarL: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary, textDecorationLine: "underline" },
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { gap: spacing.xl, width: "100%", maxWidth: 1800, alignSelf: "center", paddingBottom: spacing.xxl },
  top: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", minHeight: 48 },
  headBlock: { gap: spacing.sm },
  h1: { fontSize: 34, lineHeight: 42, fontWeight: "800", color: colors.onSurface },
  lead: { fontSize: fontSize.base, color: colors.muted, lineHeight: 26 },
  cont: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.md, padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.brandTertiary, minHeight: 112 },
  contLabel: { fontSize: fontSize.sm, fontWeight: "600", color: colors.brandPrimary },
  contTitle: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  contSub: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  contGo: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary, paddingVertical: spacing.xs },
  h2: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface, marginBottom: spacing.xs },
  more: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs, minHeight: 56 },
  moreT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
});
