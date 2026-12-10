import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { compraNoApp } from "@/src/utils/compras";
import { abrirPagamento } from "@/src/utils/pagamento";

// o que falta fazer primeiro: pagar > enviar documentos > gerar o resultado > usar o resultado
const ORDEM: Record<string, number> = { pagar: 0, documentos: 1, abrir: 2, servico: 3 };

/** Topo de Minhas funções: o passo mais urgente entre todos os serviços, com um botão que leva direto à ação. */
export function ProximoPasso({ itens }: { itens: any[] }) {
  const router = useRouter();
  const pend = itens.filter((f) => f.proximo?.acao && f.status !== "pronto" && (compraNoApp() || f.proximo.acao !== "pagar")).sort((a, b) => (ORDEM[a.proximo.acao] ?? 9) - (ORDEM[b.proximo.acao] ?? 9));
  const f = pend[0] || itens.find((x) => x.proximo?.acao && (compraNoApp() || x.proximo.acao !== "pagar"));  // iPhone: sem passo de pagamento
  if (!f) return null;
  const ir = () => {
    if (f.proximo.acao === "pagar" && f.proximo.url) abrirPagamento(f.proximo.url);
    else router.push(("/servico/" + (f.proximo.acao === "servico" && f.proximo.slug ? f.proximo.slug : f.slug)) as any);
  };
  return (
    <View style={s.card} testID="funcoes-proximo-passo">
      <View style={s.head}><MaterialCommunityIcons name="flag-checkered" size={22} color={colors.onBrandPrimary} /><Text style={s.tag}>Seu próximo passo</Text></View>
      <Text style={s.t}>{f.nome}</Text>
      <Text style={s.p}>{f.proximo.texto}</Text>
      <Pressable testID="funcoes-proximo-passo-btn" onPress={ir} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>{f.proximo.botao || "Continuar"}</Text></Pressable>
      {pend.length > 1 ? <Text style={s.p}>Depois: mais {pend.length - 1} serviço(s) esperando você, logo abaixo.</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, backgroundColor: colors.brandPrimary },
  head: { flexDirection: "row", alignItems: "center", gap: spacing.xs },
  tag: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onBrandPrimary, textTransform: "uppercase" },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onBrandPrimary },
  p: { fontSize: fontSize.sm, color: colors.onBrandPrimary, lineHeight: 20 },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.surface, alignItems: "center", justifyContent: "center" },
  btnT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
});
