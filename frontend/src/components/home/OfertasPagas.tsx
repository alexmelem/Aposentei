import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

// O diagnóstico gratuito diz só se há conformidade com o direito e como dar entrada; o resto (datas, valores, revisão, recurso) é serviço pago.
const OFERTAS: { slug: string; balao: string; acao: string }[] = [
  { slug: "simulacao-beneficio", balao: "Quer saber a data provável e quanto vai receber?", acao: "Ver minha simulação" },
  { slug: "relatorio-caso", balao: "Quer o relatório completo, com o que falta comprovar?", acao: "Pedir meu relatório" },
  { slug: "revisao-beneficio", balao: "Já recebe benefício? Confira se o valor está certo.", acao: "Conferir meu benefício" },
  { slug: "pagamento-nao-recebido", balao: "Tem valor que o INSS não pagou?", acao: "Conferir os pagamentos" },
  { slug: "recurso-negativa", balao: "O INSS negou seu pedido? Monte o recurso passo a passo.", acao: "Preparar o recurso" },
  { slug: "preparacao-pericia", balao: "Vai passar por perícia? Chegue preparado.", acao: "Preparar a perícia" },
];
const brl = (c?: number | null) => (c == null ? "" : `R$ ${(c / 100).toFixed(2).replace(".", ",").replace(",00", "")}`);

export function OfertasPagas({ slugs, testID = "ofertas-pagas" }: { slugs?: string[]; testID?: string }) {
  const router = useRouter();
  const [preco, setPreco] = useState<Record<string, number>>({});
  useEffect(() => { api<any>("/catalogo?perfil=consumidor").then((r) => setPreco(Object.fromEntries((r.itens || []).map((i: any) => [i.slug, i.preco_centavos])))).catch(() => {}); }, []);
  const lista = OFERTAS.filter((o) => !slugs || slugs.includes(o.slug));
  return (
    <View style={s.wrap} testID={testID}>
      <Text style={s.h}>Próximo passo</Text>
      {lista.map((o) => (
        <View key={o.slug} style={s.balao} testID={`oferta-${o.slug}`}>
          <View style={s.bico} />
          <Text style={s.t}>{o.balao}</Text>
          <Pressable testID={`oferta-acao-${o.slug}`} accessibilityRole="button" onPress={() => router.push({ pathname: "/servico/[slug]", params: { slug: o.slug } } as any)} style={({ pressed }) => [s.btn, pressed && { opacity: 0.85 }]}>
            <Text style={s.btnT}>{o.acao}{preco[o.slug] ? ` · ${brl(preco[o.slug])}` : ""}</Text>
            <MaterialCommunityIcons name="arrow-right" size={22} color={colors.onBrandPrimary} />
          </Pressable>
        </View>
      ))}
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
