import AsyncStorage from "@react-native-async-storage/async-storage";
import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, useWindowDimensions, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";
import { catalogoConsumidor } from "@/src/utils/perfil";
import { useAssinaturaDesde } from "@/src/utils/assinaturaDesde";
import { compraNoApp } from "@/src/utils/compras";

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

type Obj = { t: string; sub: string; icon: string; slugs?: string[] };
// objetivos do consumidor seguem o "ato" do catálogo; nos perfis profissionais, agrupados pelo que o profissional quer resolver
const OBJ_PF: Record<string, Omit<Obj, "t">> = {  // chaves iguais ao "ato" do catálogo
  "Entender o caso": { sub: "Descobrir o direito e conferir o caso", icon: "magnify" },
  "Conferir a prova": { sub: "CNIS, carteira, PPP, carta e pagamentos", icon: "file-search-outline" },
  "Calcular": { sub: "Quando e com quanto se aposentar, guias em atraso", icon: "chart-line" },
  "Pedir e recorrer": { sub: "Pedido, recurso, perícia, BPC e acompanhamento", icon: "gavel" },
  "Entregar": { sub: "Documentos, notas e obrigações", icon: "send-check-outline" },
  "Fechar o financeiro": { sub: "Isenção de IR e restituição", icon: "cash-refund" },
};
const OBJ_PROF: Record<string, Obj[]> = {
  escritorio: [
    { t: "Atender e diagnosticar", sub: "Primeiro atendimento e leitura do CNIS", icon: "account-search", slugs: ["diagnostico-caso", "leitura-cnis", "leitura-cnis-ppp", "correcao-vinculos"] },
    { t: "Planejar", sub: "Aposentadoria e planejamento do empresário", icon: "chart-line", slugs: ["simulacao-aposentadoria", "planejamento-empresario", "guia-contribuicao-atraso"] },
    { t: "Recorrer e ajuizar", sub: "Recurso, perícia e ação", icon: "gavel", slugs: ["recurso-indeferimento", "peca-judicial-recurso", "acao-justica", "preparacao-pericia", "acompanhamento-caso"] },
    { t: "Revisar o concedido", sub: "Carta, pagamento e revisão", icon: "cash-check", slugs: ["conferencia-carta", "conferencia-pagamento", "requerimento-pagamento", "analise-revisao", "peticao-revisao"] },
    { t: "Tributário e empresas", sub: "Isenção, restituição e auto", icon: "cash-refund", slugs: ["isencao-ir-doenca-grave", "restituicao-teto", "mapa-auto-infracao"] },
  ],
  contabil: [
    { t: "Folha e eSocial", sub: "Folha do mês e conferências", icon: "file-table", slugs: ["folha-pagamento", "conferencia-evento-folha", "conferencia-retencao", "conferencia-compensacao"] },
    { t: "Fiscalização", sub: "Exposição, auto e defesa", icon: "shield-check", slugs: ["auditoria-exposicao", "mapa-auto-infracao", "tese-defensiva-auto", "guia-defesa-administrativa"] },
    { t: "Custo e risco", sub: "Desoneração, passivo e equipe", icon: "chart-bar", slugs: ["simulacao-desoneracao", "diagnostico-passivo", "mapa-envelhecimento", "mapa-tecnico-tempo-especial", "planejamento-empresario"] },
    { t: "Trabalhador", sub: "Benefício, recurso e perícia do funcionário", icon: "account-hard-hat", slugs: ["revisao-beneficio-trabalhador", "requerimento-beneficio-trabalhador", "recurso-indeferimento-trabalhador", "simulacao-aposentadoria-trabalhador", "preparacao-pericia-trabalhador"] },
    { t: "Imposto e contribuição", sub: "Isenção, restituição e guias", icon: "cash-refund", slugs: ["conferencia-enquadramento", "isencao-ir-doenca-grave", "restituicao-teto", "guia-contribuicao-atraso"] },
  ],
  empresa: [
    { t: "Folha e eSocial", sub: "Folha do mês e conferência", icon: "file-table", slugs: ["folha-pagamento", "conferencia-evento-folha"] },
    { t: "Fiscalização", sub: "Exposição, auto e defesa", icon: "shield-check", slugs: ["auditoria-exposicao", "mapa-auto-infracao", "guia-orientacao-defesa"] },
    { t: "Risco e planejamento", sub: "Passivo, equipe e sócios", icon: "chart-bar", slugs: ["diagnostico-passivo", "mapa-envelhecimento", "planejamento-empresario"] },
    { t: "Impostos da empresa", sub: "Notas, anexo, alíquota e regime", icon: "receipt-text-check", slugs: ["conferencia-enquadramento"] },
  ],
};
const PROF_T: Record<string, string> = { escritorio: "advogados e escritórios", contabil: "contadores", empresa: "empresas" };
const brl = (c?: number | null) => (c == null ? "" : c === 0 ? "Gratuito" : `R$ ${(c / 100).toFixed(2).replace(".", ",").replace(",00", "")}`);
// ícone de cada serviço pelo assunto do nome/slug (o primeiro que combinar)
const ICONES: [RegExp, string][] = [
  [/cnis|vinculo|ctps/, "file-account-outline"], [/pericia/, "stethoscope"], [/recurso|peca|(^|-)acao(-|$)|tese|defesa/, "gavel"],
  [/pagamento|carta|revisao/, "cash-check"], [/simulacao|planejamento|aposentadoria/, "chart-line"], [/requerimento-beneficio/, "file-send-outline"], [/bpc-loas/, "hand-heart-outline"], [/auxilio-acidente/, "bandage"], [/folha|esocial|evento/, "file-table-outline"],
  [/isencao|restituicao|imposto|enquadramento|retencao|compensacao/, "cash-refund"], [/guia|contribuicao/, "receipt-text-outline"],
  [/auto-infracao|exposicao|auditoria|fiscal/, "shield-search"], [/passivo|envelhecimento|desoneracao|risco/, "chart-bar"],
  [/especial|ppp/, "hard-hat"], [/acompanhamento/, "timeline-clock-outline"], [/diagnostico|relatorio|caso/, "clipboard-search-outline"],
];
const NOVOS = ["bpc-loas", "auxilio-acidente"];  // serviços novos ganham o selo "Novo"
export const iconeDe = (i: any) => ICONES.find(([r]) => r.test(i.slug))?.[1] || "file-document-outline";
const slugify = (t: string) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "-");

/** Serviços por objetivo: cartões grandes para escolher o objetivo e, dentro dele, os serviços em cartões deslizantes. */
export function Vitrine() {
  const router = useRouter();
  const { width } = useWindowDimensions();
  const [itens, setItens] = useState<any[]>([]);
  const [aberto, setAberto] = useState<string | null>(null);
  const [prof, setProf] = useState<string | null>(null);  // visitante que escolheu perfil profissional
  const [teste, setTeste] = useState<string | null>(null);
  const [larg, setLarg] = useState(0);  // largura real do painel (no computador a barra lateral ocupa parte da tela)
  const { user } = useAuth();
  const desde = useAssinaturaDesde();
  useEffect(() => {
    (user ? Promise.resolve(user) : AsyncStorage.getItem("perfil_visitante").then((p) => ({ perfil_inicial: p })))
      .then((u: any) => {
        const p = !user && ["escritorio", "contabil", "empresa"].includes(u?.perfil_inicial) ? u.perfil_inicial : null;
        setProf(p); setAberto(null);
        return api<any>(p ? `/catalogo?perfil=${p}` : catalogoConsumidor(u));
      }).then((r) => { setTeste(r.teste_gratis || null); setItens(r.itens || []); }).catch(() => {});
  }, [user]);
  if (!itens.length) return null;

  const porSlug = Object.fromEntries(itens.map((i) => [i.slug, i]));
  let objs: (Obj & { lista: any[] })[];
  if (prof) {
    const usados = new Set<string>();
    objs = (OBJ_PROF[prof] || []).map((o) => { const l = (o.slugs || []).map((x) => porSlug[x]).filter(Boolean); l.forEach((i) => usados.add(i.slug)); return { ...o, lista: l }; });
    const resto = itens.filter((i) => !usados.has(i.slug));
    if (resto.length) objs.push({ t: "Outros serviços", sub: "Mais ferramentas do perfil", icon: "dots-grid", lista: resto });
  } else {
    const atos: string[] = [];
    itens.forEach((i) => { if (!atos.includes(i.ato)) atos.push(i.ato); });
    objs = atos.map((a) => ({ t: a, sub: OBJ_PF[a]?.sub || "", icon: OBJ_PF[a]?.icon || "star-outline", lista: itens.filter((i) => i.ato === a) }));
  }
  objs = objs.filter((o) => o.lista.length);
  const col = width >= 900 ? 3 : 2;
  const scol = (larg || width) >= 1000 ? 4 : (larg || width) >= 640 ? 3 : 2;  // serviços em grade de cartões com ícone
  const abrir = (i: any) => router.push((prof
    ? (i.slug === "diagnostico-caso" && prof === "escritorio" ? { pathname: "/(onboarding)/quiz", params: { modo: "advogado" } } : { pathname: "/previa/[slug]", params: { slug: i.slug, perfil: prof } })
    : { pathname: "/servico/[slug]", params: { slug: i.slug } }) as any);
  const rotulo = (i: any) => GRATIS_SEM_CONTA.includes(i.slug) ? (prof ? "Grátis, sem conta" : "Gratuito") : prof ? (i.slug === teste ? "Teste grátis com conta" : i.usa_ia === false ? "Sem custo de IA" : "Usa créditos de IA")
    : i.modelo === "assinatura" ? `${brl(i.preco_mensal_centavos)}/mês` : i.creditos_ia === 0 ? "Na assinatura · sem crédito" : "Na assinatura · 1 crédito";
  const sel = objs.find((o) => o.t === aberto);

  return (
    <View testID={prof ? "home-vitrine-prof" : "home-vitrine"} style={{ gap: spacing.md }} onLayout={(e) => setLarg(e.nativeEvent.layout.width)}>
      <Text style={s.h}>{prof ? `Serviços para ${PROF_T[prof]}` : "O que você quer resolver?"}</Text>
      {compraNoApp() || prof ? (
      <Pressable testID="vitrine-ilimitado" accessibilityRole="button" onPress={() => router.push((prof ? { pathname: "/(auth)/pin", params: { modo: "criar" } } : "/ilimitado") as any)}
        style={({ pressed }) => [s.banner, pressed && { opacity: 0.9 }]}>
        <MaterialCommunityIcons name="crown-outline" size={30} color={colors.onBrandPrimary} />
        <View style={{ flex: 1, minWidth: 0 }}>
          <Text style={s.bannerT}>Assinatura: todos os serviços</Text>
          <Text style={s.bannerS} testID="vitrine-ilimitado-preco">Básico, Intermediário ou Pró{desde ? ` · a partir de ${desde}` : ""}</Text>
        </View>
        <MaterialCommunityIcons name="chevron-right" size={26} color={colors.onBrandPrimary} />
      </Pressable>
      ) : null}
      {Array.from({ length: Math.ceil(objs.length / col) }).map((_, r) => {
        const linha = objs.slice(r * col, r * col + col);
        return (
          <View key={r} style={{ gap: spacing.sm }}>
            <View style={s.grid}>
              {linha.map((o) => {
                const on = aberto === o.t;
                return (
                  <Pressable key={o.t} testID={`caminho-${slugify(o.t)}`} accessibilityRole="button" accessibilityState={{ expanded: on }} accessibilityLabel={`${o.t}. ${o.sub}`}
                    onPress={() => setAberto(on ? null : o.t)} style={({ pressed }) => [s.obj, { width: `${(100 - 2 * (col - 1)) / col}%` as any }, on && s.objOn, pressed && { opacity: 0.85 }]}>
                    <View style={[s.ic, on && { backgroundColor: colors.brandPrimary }]}><MaterialCommunityIcons name={o.icon as any} size={26} color={on ? colors.onBrandPrimary : colors.brandPrimary} /></View>
                    <Text style={s.objT}>{o.t}</Text>
                    <Text style={s.objS}>{o.sub}</Text>
                    <Text style={s.objN}>{o.lista.length} {o.lista.length === 1 ? "serviço" : "serviços"}{!prof ? (o.lista.every((i) => GRATIS_SEM_CONTA.includes(i.slug)) ? " · gratuito" : " · na assinatura") : ""}</Text>
                  </Pressable>
                );
              })}
            </View>
            {sel && linha.includes(sel) ? (
              <View testID={`objetivo-${slugify(sel.t)}`} style={s.painel}>
                <View style={s.painelTopo}>
                  <MaterialCommunityIcons name={sel.icon as any} size={20} color={colors.brandPrimary} />
                  <View style={{ flex: 1 }}>
                    <Text style={s.painelT}>{sel.t}</Text>
                    <Text style={s.painelN}>{sel.lista.length} {sel.lista.length === 1 ? "opção" : "opções"} · toque para abrir</Text>
                  </View>
                </View>
                <View style={s.gridS}>
                  {sel.lista.map((i, k) => (
                    <View key={i.slug} style={[s.card, { width: `${(100 - 2 * (scol - 1)) / scol}%` as any }, k === 0 && s.cardTop]}>
                    <Pressable testID={`vitrine-${prof ? "prof-" : ""}${i.slug}`} accessibilityRole="button" accessibilityLabel={`${i.nome}. ${rotulo(i)}`} onPress={() => abrir(i)}
                      style={({ pressed }) => [{ gap: spacing.xs }, pressed && { opacity: 0.85 }]}>
                      {NOVOS.includes(i.slug) ? <View style={[s.selo, s.seloNovo]} testID={`vitrine-novo-${i.slug}`}><MaterialCommunityIcons name="new-box" size={14} color={colors.onBrandPrimary} /><Text style={[s.seloT, { color: colors.onBrandPrimary }]}>Novo</Text></View> : null}
                      {k === 0 ? <View style={s.selo}><MaterialCommunityIcons name="star" size={14} color={colors.onAccent} /><Text style={s.seloT}>Comece aqui</Text></View> : null}
                      <View style={s.icS}><MaterialCommunityIcons name={iconeDe(i) as any} size={28} color={colors.brandPrimary} /></View>
                      <Text style={s.nome}>{i.nome.split(" — ")[0]}</Text>
                      {i.nome.includes(" — ") ? <Text style={s.gancho}>{i.nome.split(" — ")[1]}</Text> : null}
                      {i.descricao ? <Text style={s.desc}><Text style={s.descR}>O que faz: </Text>{i.descricao}</Text> : null}
                    </Pressable>
                      <MaisInfo i={i} prof={!!prof} testID={`vitrine-info-${i.slug}`} />
                      <View style={{ flex: 1 }} />
                      <Pressable onPress={() => abrir(i)} accessibilityRole="link" accessibilityLabel={`Ver o serviço ${i.nome.split(" — ")[0]}`} style={{ gap: 4 }} testID={`vitrine-ver-${i.slug}`}>
                        <Text style={s.preco}>{rotulo(i)}</Text>
                        <View style={s.ver}><Text style={s.verT}>Ver o serviço</Text><MaterialCommunityIcons name="arrow-right" size={18} color={colors.brandPrimary} /></View>
                      </Pressable>
                    </View>
                  ))}
                </View>
              </View>
            ) : null}
          </View>
        );
      })}
      {sel ? null : <Text style={s.dica}>Toque num objetivo para ver os serviços.</Text>}
      {prof ? (
        <Pressable testID="vitrine-prof-entrar" accessibilityRole="button" onPress={() => router.push({ pathname: "/(auth)/pin", params: { modo: "criar" } } as any)}
          style={({ pressed }) => [s.cta, pressed && { opacity: 0.8 }]}>
          <Text style={s.ctaT}>Criar conta ou entrar</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

/** Botão da lâmpada: abre e fecha as informações completas do serviço, sem cortar o texto. */
function MaisInfo({ i, prof, testID }: { i: any; prof: boolean; testID: string }) {
  const [on, setOn] = useState(false);
  const recebe = prof ? i.resultado_profissional : i.resultado_cliente;
  const itens = [
    recebe ? ["O que você recebe", recebe] : null,
    prof && i.resultado_cliente ? [i.rotulo_cliente || "Para o seu cliente", i.resultado_cliente] : null,
    i.vantagem_plano ? ["Na assinatura", i.vantagem_plano] : null,
    ["Custo", i.usa_ia === false || i.creditos_ia === 0 ? "Incluído na assinatura, sem gastar crédito." : "Usa 1 crédito de IA da sua assinatura."],
  ].filter(Boolean) as string[][];
  return (
    <View style={{ gap: spacing.xs }}>
      <Pressable testID={testID} onPress={() => setOn((x) => !x)} accessibilityRole="button" accessibilityState={{ expanded: on }} hitSlop={6} style={[s.info, on && s.infoOn]}>
        <MaterialCommunityIcons name={on ? "lightbulb-on" : "lightbulb-on-outline"} size={18} color={on ? colors.onBrandPrimary : colors.brandPrimary} />
        <Text style={[s.infoT, on && { color: colors.onBrandPrimary }]} numberOfLines={1}>{on ? "Fechar" : "Mais info"}</Text>
      </Pressable>
      {on ? (
        <View style={s.balao} testID={`${testID}-texto`}>
          {itens.map(([t, x]) => <Text key={t} style={s.desc}><Text style={s.descR}>{t}: </Text>{x}</Text>)}
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  seloNovo: { backgroundColor: colors.success },
  gancho: { fontSize: 16, fontWeight: "700", color: colors.onBrandTertiary, lineHeight: 19 },
  descR: { fontWeight: "800", color: colors.onSurface },
  info: { flexDirection: "row", alignItems: "center", gap: 6, alignSelf: "flex-start", minHeight: 36, paddingHorizontal: spacing.sm, borderRadius: radius.pill, backgroundColor: colors.brandTertiary },
  infoOn: { backgroundColor: colors.brandPrimary },
  infoT: { fontSize: 16, fontWeight: "800", color: colors.brandPrimary },
  balao: { gap: 6, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.brandTertiary, borderLeftWidth: 4, borderLeftColor: colors.brandPrimary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  banner: { flexDirection: "row", alignItems: "center", gap: spacing.md, padding: spacing.md, minHeight: 72, borderRadius: radius.lg, backgroundColor: colors.brandPrimary },
  bannerT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
  bannerS: { fontSize: fontSize.sm, color: colors.onBrandPrimary, marginTop: 2 },
  grid: { flexDirection: "row", flexWrap: "wrap", columnGap: "2%" as any, rowGap: spacing.sm },
  obj: { minHeight: 150, padding: spacing.md, gap: 6, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border },
  objOn: { borderColor: colors.brandPrimary, borderWidth: 2, backgroundColor: colors.brandTertiary },
  ic: { width: 44, height: 44, borderRadius: 22, alignItems: "center", justifyContent: "center", backgroundColor: colors.brandTertiary },
  objT: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, lineHeight: 26 },
  objS: { fontSize: 16, color: colors.muted, lineHeight: 19 },
  objN: { fontSize: 16, fontWeight: "700", color: colors.onBrandTertiary },
  painel: { gap: spacing.sm, padding: spacing.sm, paddingBottom: spacing.md, borderRadius: radius.lg, backgroundColor: colors.brandTertiary, borderWidth: 1, borderColor: colors.brandPrimary },
  gridS: { flexDirection: "row", flexWrap: "wrap", columnGap: "2%" as any, rowGap: spacing.sm },
  painelTopo: { flexDirection: "row", alignItems: "center", gap: spacing.xs, paddingHorizontal: spacing.xs, minHeight: 32 },
  painelT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  painelN: { fontSize: 16, color: colors.onBrandTertiary },
  cardTop: { borderColor: colors.accent, borderWidth: 2 },
  selo: { flexDirection: "row", alignItems: "center", gap: 4, alignSelf: "flex-start", paddingHorizontal: spacing.sm, paddingVertical: 2, borderRadius: 12, backgroundColor: colors.accent },
  seloT: { fontSize: 16, fontWeight: "800", color: colors.onAccent },
  icS: { width: 52, height: 52, borderRadius: radius.md, alignItems: "center", justifyContent: "center", backgroundColor: colors.brandTertiary },
  card: { minHeight: 200, padding: spacing.sm, gap: spacing.xs, borderRadius: radius.lg, backgroundColor: colors.surface, borderWidth: 1, borderColor: colors.border },
  nome: { fontSize: 16, fontWeight: "800", color: colors.onSurface, lineHeight: 20 },
  desc: { fontSize: 16, color: colors.onSurface, lineHeight: 20 },
  preco: { fontSize: 16, fontWeight: "800", color: colors.onBrandTertiary },
  ver: { flexDirection: "row", alignItems: "center", gap: 4, minHeight: 32 },
  verT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  dica: { fontSize: fontSize.sm, color: colors.muted, textAlign: "center" },
  cta: { minHeight: 52, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  ctaT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
});
