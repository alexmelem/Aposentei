import { StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

type Ponto = { sm?: boolean; regra: string; data: string; valor: number; percentual: number };
const brl = (n: number) => n.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

/** Gráfico de barras deitadas: uma linha por regra, com nome, data e valor completo (cabe em qualquer celular). */
export function GraficoRegras({ pontos, testID = "grafico-regras" }: { pontos: Ponto[]; testID?: string }) {
  if (!pontos?.length) return null;
  const max = Math.max(...pontos.map((p) => p.valor), 1);
  const iMaior = pontos.reduce((m, p, i) => (p.valor > pontos[m].valor ? i : m), 0);
  return (
    <View style={s.card} testID={testID}>
      <View style={s.topo}>
        <MaterialCommunityIcons name="chart-bar" size={24} color={colors.brandPrimary} />
        <Text style={s.t}>Compare as regras</Text>
      </View>
      <Text style={s.small}>Cada barra mostra quanto a regra paga por mês e a data em que você pode pedir. A primeira é a que chega antes.</Text>
      {pontos.map((p, i) => {
        const cor = i === 0 ? colors.brandPrimary : i === iMaior ? colors.accent : colors.brandSecondary;
        return (
          <View key={p.regra} style={s.linha} testID={`${testID}-barra-${i}`}>
            <View style={s.cab}>
              <Text style={s.regra}>{p.regra}</Text>
              <Text style={s.data}>{p.data}</Text>
            </View>
            <View style={s.trilho}>
              <View style={[s.barra, { width: `${Math.max(6, (p.valor / max) * 100)}%`, backgroundColor: cor }]} />
            </View>
            <View style={s.cab}>
              <Text style={s.valor}>{brl(p.valor)} por mês</Text>
              <Text style={s.pct}>{p.sm ? "salário mínimo" : `${String(p.percentual).replace(".", ",")}% da média`}</Text>
            </View>
            {i === 0 || i === iMaior ? (
              <View style={s.selos}>
                {i === 0 ? <Text style={[s.selo, { backgroundColor: colors.brandPrimary, color: colors.onBrandPrimary }]}>Chega antes</Text> : null}
                {i === iMaior ? <Text style={[s.selo, { backgroundColor: colors.accent, color: colors.onAccent }]}>Maior valor</Text> : null}
              </View>
            ) : null}
          </View>
        );
      })}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  topo: { flexDirection: "row", alignItems: "center", gap: spacing.xs },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  linha: { gap: 6, paddingVertical: spacing.sm, borderTopWidth: 1, borderTopColor: colors.divider },
  cab: { flexDirection: "row", justifyContent: "space-between", alignItems: "baseline", gap: spacing.sm, flexWrap: "wrap" },
  regra: { flex: 1, minWidth: 140, fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  data: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  trilho: { height: 14, borderRadius: 7, backgroundColor: colors.surfaceSecondary, overflow: "hidden" },
  barra: { height: 14, borderRadius: 7 },
  valor: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  pct: { fontSize: fontSize.sm, color: colors.onBrandTertiary },
  selos: { flexDirection: "row", gap: spacing.xs },
  selo: { fontSize: 12, fontWeight: "800", paddingHorizontal: spacing.sm, paddingVertical: 2, borderRadius: radius.pill, overflow: "hidden" },
});
