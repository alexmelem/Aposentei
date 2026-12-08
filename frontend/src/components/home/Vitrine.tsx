import AsyncStorage from "@react-native-async-storage/async-storage";
import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";
import { catalogoConsumidor } from "@/src/utils/perfil";
import { useAssinaturaDesde } from "@/src/utils/assinaturaDesde";

const ATO_SUB: Record<string, string> = {
  "Entender o meu caso": "Diagnóstico e relatório do seu CNIS",
  "Conferir o que já foi concedido": "Revisão e pagamento não recebido",
  "Projetar o resultado": "Simulação do seu benefício",
  Agir: "Recurso, perícia e acompanhamento",
};
// Destino real de cada serviço do consumidor (antes todos abriam o atendimento)
export const DESTINO: Record<string, { pathname: string; params?: any }> = {
  "diagnostico-caso": { pathname: "/(onboarding)/quiz" },
  "relatorio-caso": { pathname: "/conferencia" },
  "relatorio-caso-especial": { pathname: "/conferencia" },
  "revisao-beneficio": { pathname: "/conferencia" },
  "pagamento-nao-recebido": { pathname: "/conferencia" },
  "simulacao-beneficio": { pathname: "/cnis" },
  "recurso-negativa": { pathname: "/(tabs)/documentos" },
  "preparacao-pericia": { pathname: "/(tabs)/documentos" },
  "acompanhamento-caso": { pathname: "/(tabs)/meu-caso" },
};
// grátis sem conta: só a triagem; o teste grátis e os demais pedem conta
export const GRATIS_SEM_CONTA = ["diagnostico-caso"];
const rotulo = (i: any, teste: string | null) => (GRATIS_SEM_CONTA.includes(i.slug) ? "Grátis, sem conta" : i.slug === teste ? "Teste grátis com conta" : "Na assinatura");
const PROF_T: Record<string, string> = { escritorio: "Serviços para advogados e escritórios", contabil: "Serviços para contadores", empresa: "Serviços para empresas" };
const brl = (c?: number | null) => (c == null ? "" : c === 0 ? "Gratuito" : `R$ ${(c / 100).toFixed(2).replace(".", ",").replace(",00", "")}`);
const slug = (t: string) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-");

/** "Caminhos" da tela inicial: os quatro atos do consumidor; tocar abre os serviços daquele ato, com preço em real (nunca crédito). */
export function Vitrine() {
  const router = useRouter();
  const [itens, setItens] = useState<any[]>([]);
  const [aberto, setAberto] = useState<string | null>(null);
  const [prof, setProf] = useState<string | null>(null);  // visitante que escolheu perfil profissional
  const [teste, setTeste] = useState<string | null>(null);
  const { user } = useAuth();
  const desde = useAssinaturaDesde();
  useEffect(() => {
    // visitante: usa o perfil escolhido antes da tela inicial
    (user ? Promise.resolve(user) : AsyncStorage.getItem("perfil_visitante").then((p) => ({ perfil_inicial: p })))
      .then((u: any) => {
        const p = !user && ["escritorio", "contabil", "empresa"].includes(u?.perfil_inicial) ? u.perfil_inicial : null;
        setProf(p);
        return api<any>(p ? `/catalogo?perfil=${p}` : catalogoConsumidor(u));
      }).then((r) => { setTeste(r.teste_gratis || null); setItens(r.itens || []); }).catch(() => {});
  }, [user]);
  if (!itens.length) return null;
  if (prof) return (
    <View testID="home-vitrine-prof" style={{ gap: spacing.sm }}>
      <Text style={s.h}>{PROF_T[prof]}</Text>
      <Text style={s.sub}>O que é grátis você usa já, sem conta. Os demais pedem a criação da conta.</Text>
      {[...itens].sort((a, b) => Number(GRATIS_SEM_CONTA.includes(b.slug)) - Number(GRATIS_SEM_CONTA.includes(a.slug))).map((i) => (
        <Pressable key={i.slug} testID={`vitrine-prof-${i.slug}`} accessibilityRole="button" accessibilityLabel={`${i.nome}. ${rotulo(i, teste)}`}
          style={({ pressed }) => [s.item, pressed && { borderColor: colors.brandPrimary }]}
          onPress={() => router.push((i.slug === "diagnostico-caso" && prof === "escritorio" ? { pathname: "/(onboarding)/quiz", params: { modo: "advogado" } } : { pathname: "/previa/[slug]", params: { slug: i.slug, perfil: prof } }) as any)}>
          <Text style={s.nome}>{i.nome}</Text>
          {i.descricao ? <Text style={s.anual} numberOfLines={2}>{i.descricao}</Text> : null}
          <View style={s.precoBox}><Text style={s.preco}>{rotulo(i, teste)}</Text></View>
        </Pressable>
      ))}
      <Pressable testID="vitrine-prof-entrar" accessibilityRole="button" onPress={() => router.push({ pathname: "/(auth)/pin", params: { modo: "criar" } } as any)}
        style={({ pressed }) => [s.cta, pressed && { opacity: 0.8 }]}>
        <Text style={s.ctaT}>Criar conta ou entrar</Text>
      </Pressable>
    </View>
  );
  const atos: string[] = [];
  itens.forEach((i) => { if (!atos.includes(i.ato)) atos.push(i.ato); });
  return (
    <View testID="home-vitrine">
      <Text style={s.h}>Caminhos</Text>
      <Pressable testID="vitrine-ilimitado" accessibilityRole="button" onPress={() => router.push("/ilimitado" as any)}
        style={({ pressed }) => [s.item, { borderColor: colors.brandPrimary, marginBottom: spacing.sm }, pressed && { opacity: 0.8 }]}>
        <Text style={s.nome}>Assinatura — todos os serviços pagos</Text>
        <Text style={s.anual}>Use todos os serviços para você sem pagar por serviço.</Text>
        {desde ? <View style={s.precoBox}><Text style={s.preco} testID="vitrine-ilimitado-preco">a partir de {desde}</Text></View> : null}
      </Pressable>
      {atos.map((ato, idx) => {
        const on = aberto === ato;
        return (
          <View key={ato} style={[s.ato, idx === atos.length - 1 && !on && { borderBottomWidth: 0 }]}>
            <Pressable testID={`caminho-${slug(ato)}`} accessibilityRole="button" accessibilityState={{ expanded: on }} accessibilityLabel={`${ato}. ${ATO_SUB[ato] || ""}`}
              onPress={() => setAberto(on ? null : ato)} style={({ pressed }) => [s.row, pressed && { opacity: 0.7 }]}>
              <View style={{ flex: 1, minWidth: 0 }}>
                <Text style={s.t}>{ato}</Text>
                {ATO_SUB[ato] ? <Text style={s.sub}>{ATO_SUB[ato]}</Text> : null}
              </View>
              <MaterialCommunityIcons name={on ? "chevron-down" : "chevron-right"} size={28} color={colors.muted} />
            </Pressable>
            {on ? (
              <View style={s.items}>
                {itens.filter((i) => i.ato === ato).map((i) => (
                  <Pressable key={i.slug} testID={`vitrine-${i.slug}`} accessibilityRole="button" accessibilityLabel={`${i.nome}. ${brl(i.preco_centavos ?? i.preco_mensal_centavos)}`}
                    style={({ pressed }) => [s.item, pressed && { borderColor: colors.brandPrimary }]}
                    onPress={() => router.push({ pathname: "/servico/[slug]", params: { slug: i.slug } } as any)}>
                    <Text style={s.nome}>{i.nome}</Text>
                    {i.descricao ? <Text style={s.anual} numberOfLines={3}>{i.descricao}</Text> : null}
                    <View style={s.precoBox}>
                      <Text style={s.preco}>{i.modelo === "assinatura" ? `${brl(i.preco_mensal_centavos)}/mês` : brl(i.preco_centavos)}</Text>
                      {i.modelo === "assinatura" ? <Text style={s.anual}>ou {brl(i.preco_anual_centavos)} por ano</Text> : null}
                    </View>
                  </Pressable>
                ))}
              </View>
            ) : null}
          </View>
        );
      })}
    </View>
  );
}

const s = StyleSheet.create({
  h: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface, marginBottom: spacing.xs },
  ato: { borderBottomWidth: 1, borderBottomColor: colors.divider },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 76, paddingVertical: spacing.md },
  t: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  sub: { fontSize: fontSize.sm, color: colors.muted, marginTop: 4, lineHeight: 22 },
  items: { gap: spacing.sm, paddingBottom: spacing.md },
  item: { flexDirection: "row", flexWrap: "wrap", alignItems: "center", gap: spacing.sm, minHeight: 64, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border },
  nome: { flexGrow: 1, flexShrink: 1, flexBasis: 160, fontSize: fontSize.base, fontWeight: "600", color: colors.onSurface },
  precoBox: { alignItems: "flex-end" },
  preco: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandTertiary },
  anual: { fontSize: 14, color: colors.muted },
  cta: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", marginTop: spacing.sm },
  ctaT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
});
