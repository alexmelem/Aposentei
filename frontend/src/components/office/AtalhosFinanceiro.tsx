import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

const ITENS: [string, string, string, string][] = [
  ["/conferencia-nf", "file-compare", "Conferência do extrato com nota", "Recebimentos, fornecedores, salários, guias e tarifas do mês, com PDF para o contador"],
  ["/painel-vendas", "chart-timeline-variant", "Painel de vendas e notas", "Notas por mês, mais vendidos e andamento de cada venda"],
  ["/gastos", "chart-donut", "Gastos e resultado", "Gastos por categoria, metas do mês e lucro: recebido menos pago"],
  ["/agenda-pagamentos", "calendar-clock", "Agenda de pagamentos", "Salários e fornecedores que saem da Conta Digital no mês"],
  ["/fornecedores", "truck-outline", "Fornecedores", "Cadastro, pagamentos e comprovantes"],
];

/** Atalhos do Financeiro para as telas de pagamento e conferência (no celular não há menu lateral). */
// dez/2026: só o que combina com a profissão (Jurídico não vende produtos nem paga folha pela Conta Digital)
const DO_PERFIL: Record<string, string[]> = { escritorio: ["/conferencia-nf", "/gastos"], contabil: ["/conferencia-nf", "/gastos", "/agenda-pagamentos", "/fornecedores"] };

export function AtalhosFinanceiro({ kind = "empresa" }: { kind?: string }) {
  const router = useRouter();
  return (
    <View style={s.wrap} testID="atalhos-financeiro">
      {ITENS.filter(([rota]) => !DO_PERFIL[kind] || DO_PERFIL[kind].includes(rota)).map(([rota, ic, t, sub]) => (
        <Pressable key={rota} testID={`atalho-${rota.slice(1)}`} onPress={() => router.push(rota as any)} style={({ pressed }) => [s.item, pressed && { opacity: 0.8 }]} accessibilityRole="button">
          <MaterialCommunityIcons name={ic as any} size={24} color={colors.brandPrimary} />
          <View style={{ flex: 1, minWidth: 0 }}><Text style={s.t}>{t}</Text><Text style={s.p}>{sub}</Text></View>
          <MaterialCommunityIcons name="chevron-right" size={22} color={colors.muted} />
        </Pressable>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { gap: spacing.xs },
  item: { minHeight: 56, flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
});
