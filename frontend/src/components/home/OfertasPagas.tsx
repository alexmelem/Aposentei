import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import Animated, { Easing, useReducedMotion, useAnimatedStyle, useSharedValue, withDelay, withRepeat, withSequence, withTiming } from "react-native-reanimated";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";
import { catalogoConsumidor } from "@/src/utils/perfil";

// O diagnóstico gratuito diz só se há conformidade com o direito e como dar entrada; o resto (datas, valores, revisão, recurso) é serviço pago.
const OFERTAS: { slug: string; balao: string; acao: string; mensal?: boolean }[] = [
  { slug: "simulacao-beneficio", balao: "Quer saber a data provável e quanto vai receber?", acao: "Ver minha simulação" },
  { slug: "relatorio-caso", balao: "Quer o relatório completo, com o que falta comprovar?", acao: "Pedir meu relatório" },
  { slug: "relatorio-caso-especial", balao: "Trabalhou com ruído, calor ou produto químico? Some o tempo especial ao seu relatório.", acao: "Incluir atividade especial" },
  { slug: "revisao-beneficio", balao: "Já recebe benefício? Confira se o valor está certo.", acao: "Conferir meu benefício" },
  { slug: "pagamento-nao-recebido", balao: "Tem valor que o INSS não pagou?", acao: "Conferir os pagamentos" },
  { slug: "recurso-negativa", balao: "O INSS negou seu pedido? Monte o recurso passo a passo.", acao: "Preparar o recurso" },
  { slug: "preparacao-pericia", balao: "Vai passar por perícia? Chegue preparado.", acao: "Preparar a perícia" },
  { slug: "guia-contribuicao-atraso", balao: "Tem INSS atrasado (como sócio ou autônomo)? Veja o valor mês a mês e a guia pronta.", acao: "Calcular o atrasado" },
  { slug: "acompanhamento-caso", balao: "Quer que a gente acompanhe o seu pedido todo mês?", acao: "Acompanhar meu caso", mensal: true },
];
/** Serviços que se conectam: depois de um serviço, o próximo deixa o resultado mais completo. */
export const CONECTADOS: Record<string, string[]> = {
  "diagnostico-caso": ["relatorio-caso", "simulacao-beneficio"],
  "relatorio-caso": ["relatorio-caso-especial", "simulacao-beneficio", "acompanhamento-caso"],
  "relatorio-caso-especial": ["simulacao-beneficio", "acompanhamento-caso"],
  "simulacao-beneficio": ["relatorio-caso", "acompanhamento-caso"],
  "revisao-beneficio": ["pagamento-nao-recebido", "acompanhamento-caso"],
  "pagamento-nao-recebido": ["revisao-beneficio", "acompanhamento-caso"],
  "recurso-negativa": ["relatorio-caso", "preparacao-pericia", "acompanhamento-caso"],
  "preparacao-pericia": ["recurso-negativa", "acompanhamento-caso"],
  "acompanhamento-caso": ["relatorio-caso", "simulacao-beneficio"],
  "planejamento-empresario": ["guia-contribuicao-atraso", "simulacao-beneficio"],
  conferencia: ["relatorio-caso-especial", "simulacao-beneficio", "revisao-beneficio", "acompanhamento-caso"],
};
const brl = (c?: number | null) => (c == null ? "" : `R$ ${(c / 100).toFixed(2).replace(".", ",").replace(",00", "")}`);

function Balao({ o, i, preco, onPress }: { o: (typeof OFERTAS)[number]; i: number; preco?: number; onPress: () => void }) {
  const y = useSharedValue(12);
  const op = useSharedValue(0);
  const pulse = useSharedValue(1);
  const calmo = useReducedMotion();  // respeita "reduzir movimento" do aparelho
  useEffect(() => {
    if (calmo) { op.value = 1; y.value = 0; return; }
    op.value = withDelay(i * 120, withTiming(1, { duration: 380 }));
    y.value = withDelay(i * 120, withTiming(0, { duration: 380, easing: Easing.out(Easing.cubic) }));
    pulse.value = withDelay(900 + i * 200, withRepeat(withSequence(withTiming(1.04, { duration: 650 }), withTiming(1, { duration: 650 })), -1, false));
  }, [i, op, y, pulse, calmo]);
  const ent = useAnimatedStyle(() => ({ opacity: op.value, transform: [{ translateY: y.value }] }));
  const pul = useAnimatedStyle(() => ({ transform: [{ scale: pulse.value }] }));
  return (
    <Animated.View style={[s.balao, ent]} testID={`oferta-${o.slug}`}>
      <View style={s.bico} />
      <Text style={s.t}>{o.balao}</Text>
      <Animated.View style={pul}>
        <Pressable testID={`oferta-acao-${o.slug}`} accessibilityRole="button" onPress={onPress} style={({ pressed }) => [s.btn, pressed && { opacity: 0.85 }]}>
          <Text style={s.btnT}>{o.acao}{preco ? ` · ${brl(preco)}${o.mensal ? "/mês" : ""}` : ""}</Text>
          <MaterialCommunityIcons name="arrow-right" size={22} color={colors.onBrandPrimary} />
        </Pressable>
      </Animated.View>
    </Animated.View>
  );
}

export function OfertasPagas({ slugs, titulo = "Próximo passo", testID = "ofertas-pagas" }: { slugs?: string[]; titulo?: string; testID?: string }) {
  const router = useRouter();
  const [preco, setPreco] = useState<Record<string, number> | null>(null);
  const { user } = useAuth();
  useEffect(() => { api<any>(catalogoConsumidor(user)).then((r) => setPreco(Object.fromEntries((r.itens || []).map((i: any) => [i.slug, i.modelo === "assinatura" ? i.preco_mensal_centavos : 0])))).catch(() => setPreco({})); }, [user]);
  // só oferece o que está na vitrine deste perfil (o semelhante do perfil profissional fica no espaço dele)
  const lista = (slugs ? slugs.map((x) => OFERTAS.find((o) => o.slug === x)).filter(Boolean) as typeof OFERTAS : OFERTAS.slice(0, 6)).filter((o) => !preco || o.slug in preco);
  if (!preco) return null;
  if (!lista.length) return null;
  return (
    <View style={s.wrap} testID={testID}>
      <Text style={s.h}>{titulo}</Text>
      {lista.map((o, i) => <Balao key={o.slug} o={o} i={i} preco={preco![o.slug]} onPress={() => router.push({ pathname: "/servico/[slug]", params: { slug: o.slug } } as any)} />)}
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { gap: spacing.md, alignSelf: "stretch" },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  balao: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderTopLeftRadius: 4, backgroundColor: colors.brandTertiary },
  bico: { position: "absolute", top: 0, left: -6, width: 12, height: 12, backgroundColor: colors.brandTertiary, transform: [{ rotate: "45deg" }] },
  t: { fontSize: fontSize.base, lineHeight: 24, fontWeight: "600", color: colors.onSurface },
  btn: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.xs, minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, paddingHorizontal: spacing.md },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary, flexShrink: 1, textAlign: "center" },
});
