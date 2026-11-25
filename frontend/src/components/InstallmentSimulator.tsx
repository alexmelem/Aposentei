import { useState } from "react";
import { StyleSheet, Text, TextInput, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useConfig } from "@/src/utils/config";

const brl = (v: number) => v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });

/** Simulador: quanto cada parcela pesa no benefício que o cliente vai receber. */
export function InstallmentSimulator() {
  const cfg = useConfig();
  const [raw, setRaw] = useState("");
  const n = cfg?.installments || 12;
  const disc = cfg?.debit_discount_pct ?? 10;
  const benefit = Number(raw.replace(/\D/g, "")) / 100;
  const rows = [
    { id: "app", name: "Contratação da Equipe de Suporte Administrativo", total: cfg?.price_self ?? 2500 },
    { id: "lawyer", name: "Apoio Jurídico", total: cfg?.price_lawyer ?? 6000 },
  ];
  return (
    <View style={styles.wrap} testID="simulator">
      <View style={styles.head}>
        <MaterialCommunityIcons name="calculator-variant" size={28} color={colors.brandPrimary} />
        <Text style={styles.h}>Simule suas parcelas</Text>
      </View>
      <Text style={styles.label}>Quanto você vai receber por mês do INSS?</Text>
      <TextInput testID="simulator-input" style={styles.input} keyboardType="number-pad" value={benefit ? brl(benefit) : ""} placeholder="Ex.: R$ 1.518,00"
        placeholderTextColor={colors.muted} onChangeText={(t) => setRaw(t.replace(/\D/g, "").slice(0, 9))} />
      {benefit > 0 ? rows.map((r) => {
        const part = r.total / n;
        const withDisc = part * (1 - disc / 100);
        return (
          <View key={r.id} style={styles.row} testID={`simulator-${r.id}`}>
            <Text style={styles.name}>{r.name}</Text>
            <Text style={styles.line}>Parcela: <Text style={styles.strong}>{brl(part)}</Text> ({Math.round((part / benefit) * 100)}% do benefício)</Text>
            <Text style={styles.line}>Sobra para você: <Text style={styles.strong}>{brl(Math.max(0, benefit - part))}</Text></Text>
            <Text style={styles.disc}>Com desconto automático: {brl(withDisc)} por mês ({disc}% a menos)</Text>
          </View>
        );
      }) : null}
      <Text style={styles.fine}>Simulação. As parcelas só começam se o INSS conceder o benefício.</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  wrap: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surface },
  head: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  label: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  input: { minHeight: 56, borderWidth: 2, borderColor: colors.borderStrong, borderRadius: radius.md, paddingHorizontal: spacing.md, fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  row: { gap: 2, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  name: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  line: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 22 },
  strong: { fontWeight: "800" },
  disc: { fontSize: fontSize.sm, fontWeight: "800", color: colors.success },
  fine: { fontSize: 12, color: colors.muted, fontStyle: "italic" },
});
