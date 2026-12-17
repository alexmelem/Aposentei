import AsyncStorage from "@react-native-async-storage/async-storage";
import { OfficialBanner } from "@/src/components/OfficialNotice";
import { useCallback, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View, RefreshControl, useWindowDimensions } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { Redirect, useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { QuizPerfil } from "@/src/components/home/QuizPerfil";
import { PainelPerfil } from "@/src/components/home/PainelPerfil";
import { Vantagens } from "@/src/components/home/Vantagens";
import { Logo } from "@/src/components/Logo";
import { ListRow, Avatar } from "@/src/components/ui/ListRow";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";
import { ClienteInicio } from "@/src/components/home/ClienteInicio";
import { EscolhaInicio, chaveDireto, sessaoInicio } from "@/src/components/home/EscolhaInicio";

/** Início dos perfis profissionais: primeiro a escolha entre "Estou começando" e "Ir ao Escritório"; depois o painel e os atalhos. */
const PERFIL_NOME: Record<string, string> = { escritorio: "Advogados e escritórios", membro: "Advogados e escritórios", contabil: "Contadores", empresa: "Empresas" };

export default function Home() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { width } = useWindowDimensions();
  const wide = width >= 900;
  const { user } = useAuth();
  const [rk, setRk] = useState(0);
  useFocusEffect(useCallback(() => {  // voltou do cadastro pelo link da campanha: retoma o resgate
    if (!user) return;
    AsyncStorage.getItem("campanha_pendente").then((c) => { if (c) router.push({ pathname: "/campanha/[code]", params: { code: c } } as any); }).catch(() => {});
  }, [user, router]));
  const [pv, setPv] = useState<string | null | undefined>(undefined);
  const [escolheu, setEscolheu] = useState(sessaoInicio.escolheu);
  const pi = (user as any)?.perfil_inicial;
  const prof = ["contabil", "empresa"].includes(pi) ? (pi as "contabil" | "empresa") : ["escritorio", "membro"].includes(pi) ? "escritorio" : null;
  useFocusEffect(useCallback(() => {
    setEscolheu(sessaoInicio.escolheu);
    if (!user) { AsyncStorage.getItem("perfil_visitante").then(setPv); return; }
    // quem marcou "Ir direto ao Escritório" abre o escritório uma vez por sessão, sem escolher de novo
    if (prof && !sessaoInicio.redirecionou) AsyncStorage.getItem(chaveDireto((user as any)?.user_id)).then((d) => { sessaoInicio.redirecionou = true; if (d === "1") { sessaoInicio.escolheu = true; router.push("/escritorio" as any); } }).catch(() => {});
  }, [user, prof, router]));

  if (!user && (pv === null || pv === "consumidor" || pv === "anterior")) return <Redirect href={"/perfil-inicial" as any} />;  // dez/2026: o perfil consumidor saiu da apresentação
  if (user && pi === "cliente") return <ClienteInicio />;  // cliente de escritório: acesso simples (documentos e andamento)
  if (user && !prof) return <Redirect href={"/perfil-inicial" as any} />;  // conta antiga de consumidor: escolhe um dos perfis
  return (
    <View style={styles.root} testID="home-screen">
      <ScrollView
        contentContainerStyle={[styles.scroll, { paddingTop: insets.top + spacing.lg, paddingHorizontal: wide ? spacing.xl : spacing.lg }]}
        refreshControl={<RefreshControl refreshing={false} onRefresh={() => setRk((k) => k + 1)} tintColor={colors.brandPrimary} />}
      >
        <OfficialBanner testID="home-official-banner" />
        <View style={styles.top}>
          <Logo size={44} horizontal />
          <Pressable testID="home-avatar" accessibilityRole="button" accessibilityLabel="Abrir minha conta" onPress={() => router.push("/(tabs)/profile" as any)} hitSlop={8}>
            <Avatar size={48} />
          </Pressable>
        </View>

        <View style={styles.headBlock}>
          <Text style={[styles.h1, wide && { fontSize: 44, lineHeight: 52 }]} testID="home-question">{prof === "contabil" ? "Painel da contabilidade" : prof === "empresa" ? "Painel da empresa" : prof === "escritorio" ? "Painel do escritório" : "O que você quer resolver hoje?"}</Text>
          <Text style={styles.lead}>{user?.name ? `Olá, ${user.name.split(" ")[0]}. ` : ""}Escolha por onde começar.</Text>
          {!user ? <Text testID="home-entrar" onPress={() => router.push("/(auth)/pin" as any)} style={[styles.lead, { color: colors.brandPrimary, fontWeight: "700", textDecorationLine: "underline", minHeight: 44 }]} accessibilityRole="link">Já tem conta? Entrar</Text> : null}
        </View>

        <EscolhaInicio wide={wide} />
        {escolheu ? (<>
        {prof ? <PainelPerfil kind={prof} rk={rk} /> : null}
        <Pressable testID="home-trocar-perfil" accessibilityRole="button" accessibilityLabel="Trocar de perfil" onPress={() => router.push("/perfil-inicial" as any)}
          style={({ pressed }) => [styles.trocar, pressed && { opacity: 0.8 }]}>
          <MaterialCommunityIcons name="account-switch" size={22} color={colors.brandPrimary} />
          <Text style={styles.trocarT}>Perfil: {PERFIL_NOME[String(prof || pv || "escritorio")]}</Text>
          <Text style={styles.trocarL}>Trocar perfil</Text>
        </Pressable>
        <QuizPerfil perfil={String(prof || pv || "escritorio")} testID="home-quiz" />
        <Vantagens perfil={String(prof || pv || "escritorio")} />
        <View testID="home-shortcuts">
          <Text style={styles.h2}>Atalhos</Text>
          <ListRow testID="go-escritorio" title="Ir ao Escritório" sub="Clientes, serviços, CRM e calendário" onPress={() => router.push("/escritorio" as any)} />
          <ListRow testID="go-adicionais" title="Adicionais" sub="Comprar créditos e serviços adicionais" onPress={() => router.push("/adicionais" as any)} />
          <ListRow testID="go-comecar" title="Estou começando" sub="Passo a passo para iniciar as demandas" onPress={() => router.push("/comecar" as any)} />
          <ListRow testID="go-support" title="Falar com o suporte" sub="Tire suas dúvidas por mensagem" onPress={() => router.push((user ? "/support" : "/(auth)/ajuda") as any)} />
        </View>
        </>) : null}
      </ScrollView>
    </View>
  );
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
