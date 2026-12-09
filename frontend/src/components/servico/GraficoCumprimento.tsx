import { StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

type Item = { rotulo: string; tem: string; precisa: string; ok: boolean; pct: number };
type Cumpr = { regra: string; data: string; valor: number; percentual: number | null; itens: Item[] };
const brl = (n: number) => n.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

/** Regra mais vantajosa: barra de cada requisito (carência, tempo, idade) mostrando o que tem e o que precisa, e o valor. */
export function GraficoCumprimento({ c, testID = "cumprimento" }: { c: Cumpr; testID?: string }) {
  if (!c?.itens?.length) return null;
  return (
    <View style={s.card} testID={testID}>
      <View style={s.topo}>
        <MaterialCommunityIcons name="trophy-outline" size={24} color={colors.accent} />
        <View style={{ flex: 1 }}>
          <Text style={s.t}>A regra mais vantajosa para você</Text>
          <Text style={s.regra}>{c.regra}</Text>
        </View>
      </View>
      <View style={s.valorBox}>
        <Text style={s.valor} testID={`${testID}-valor`}>{c.valor ? `${brl(c.valor)} por mês` : "Valor pelo fator previdenciário"}</Text>
        <Text style={s.small}>{c.percentual != null ? `${c.percentual}% da média · ` : ""}{c.data === "já cumpre" ? "Você já cumpre" : `Cumpre em ${c.data}`}</Text>
      </View>
      {c.itens.map((it, i) => (
        <View key={it.rotulo} style={s.item} testID={`${testID}-item-${i}`}>
          <View style={s.cab}>
            <MaterialCommunityIcons name={it.ok ? "check-circle" : "progress-clock"} size={20} color={it.ok ? colors.success : colors.warning} />
            <Text style={s.rot}>{it.rotulo}</Text>
            <Text style={[s.st, { color: it.ok ? colors.success : colors.warning }]}>{it.ok ? "cumprido" : "falta"}</Text>
          </View>
          <View style={s.trilho}><View style={[s.barra, { width: `${Math.max(4, it.pct)}%`, backgroundColor: it.ok ? colors.success : colors.warning }]} /></View>
          <Text style={s.small}><Text style={s.b}>Tem: </Text>{it.tem}  ·  <Text style={s.b}>Precisa: </Text>{it.precisa}</Text>
        </View>
      ))}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 2, borderColor: colors.accent, backgroundColor: colors.surface },
  topo: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  regra: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary },
  valorBox: { padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.brandTertiary, gap: 2 },
  valor: { fontSize: 22, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  b: { fontWeight: "800", color: colors.onSurface },
  item: { gap: 6, paddingTop: spacing.sm, borderTopWidth: 1, borderTopColor: colors.divider },
  cab: { flexDirection: "row", alignItems: "center", gap: 6 },
  rot: { flex: 1, fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  st: { fontSize: fontSize.sm, fontWeight: "800" },
  trilho: { height: 12, borderRadius: 6, backgroundColor: colors.surfaceSecondary, overflow: "hidden" },
  barra: { height: 12, borderRadius: 6 },
});
