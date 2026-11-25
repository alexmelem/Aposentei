import { StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** Tabela comparativa: o que cada plano inclui (Equipe de Suporte Administrativo x Apoio Jurídico). */
const ROWS: { item: string; app: boolean; lawyer: boolean }[] = [
  { item: "Recebimento dos documentos pelo app", app: true, lawyer: true },
  { item: "Análise dos documentos pela equipe", app: true, lawyer: true },
  { item: "Organização e verificação de todos os documentos", app: true, lawyer: true },
  { item: "Protocolo do pedido no INSS", app: true, lawyer: true },
  { item: "Reunião e análise do caso por advogado", app: false, lawyer: true },
  { item: "Verificação de requisitos que faltam e orientação jurídica", app: false, lawyer: true },
  { item: "Elaboração do requerimento por advogado", app: false, lawyer: true },
  { item: "Acompanhamento na Junta de Recursos do INSS", app: false, lawyer: true },
  { item: "Acompanhamento na Justiça Federal", app: false, lawyer: true },
];

export function PlanCompare() {
  return (
    <View style={styles.box} testID="plan-compare" accessibilityLabel="Tabela comparativa dos planos">
      <Text style={styles.h}>Compare os planos</Text>
      <View style={[styles.row, styles.head]}>
        <Text style={[styles.item, styles.headT]}>O que está incluído</Text>
        <Text style={[styles.col, styles.headT]}>Equipe de Suporte Administrativo</Text>
        <Text style={[styles.col, styles.headT]}>Apoio Jurídico</Text>
      </View>
      {ROWS.map((r, i) => (
        <View key={r.item} style={[styles.row, i % 2 === 1 && styles.alt]} testID={`plan-compare-row-${i}`}>
          <Text style={styles.item}>{r.item}</Text>
          <Mark on={r.app} label={`${r.item}: Equipe de Suporte Administrativo ${r.app ? "inclui" : "não inclui"}`} />
          <Mark on={r.lawyer} label={`${r.item}: Apoio Jurídico ${r.lawyer ? "inclui" : "não inclui"}`} />
        </View>
      ))}
      <Text style={styles.note}>Nos dois planos você só paga depois que o INSS conceder o benefício e você começar a receber.</Text>
    </View>
  );
}

function Mark({ on, label }: { on: boolean; label: string }) {
  return (
    <View style={styles.col} accessibilityLabel={label}>
      <MaterialCommunityIcons name={on ? "check-circle" : "close-circle-outline"} size={28} color={on ? colors.success : colors.muted} />
    </View>
  );
}

const styles = StyleSheet.create({
  box: { borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, overflow: "hidden", backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, padding: spacing.md, paddingBottom: spacing.sm },
  row: { flexDirection: "row", alignItems: "center", paddingHorizontal: spacing.sm, paddingVertical: spacing.sm, minHeight: 52 },
  head: { backgroundColor: colors.brandPrimary },
  headT: { color: colors.onBrandPrimary, fontWeight: "800", textAlign: "center" },
  alt: { backgroundColor: colors.surfaceSecondary },
  item: { flex: 2, fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 22, paddingRight: 4 },
  col: { flex: 1, alignItems: "center", fontSize: fontSize.sm },
  note: { fontSize: fontSize.sm, color: colors.success, fontWeight: "800", padding: spacing.md, lineHeight: 22 },
});
