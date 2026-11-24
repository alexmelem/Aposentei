import { StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { PrimaryButton } from "./PrimaryButton";
import { ListenButton } from "./ListenButton";

export type BpcCalc = {
  members: { name: string; relation: string; relation_label: string; civil?: string; civil_label?: string; income: number; min_benefit?: boolean; counted: boolean; reason: string }[];
  own_income: number; own_civil?: string; own_civil_label?: string; salario_minimo: number; limit: number; counted_n: number; counted_total: number; per_capita: number;
  all_n: number; per_capita_all: number; within_limit: boolean; excluded_count: number; needs_legal: boolean;
  legal_reason: "exclusao" | "flexibilizacao" | null; updated_at?: string;
};

export const brl = (n: number) => `R$ ${Number(n || 0).toFixed(2).replace(".", ",").replace(/\B(?=(\d{3})+(?!\d))/g, ".")}`;

/** Resultado do cálculo do grupo familiar do BPC (usado pelo cliente e pela equipe). */
export function BpcFamilyResult({ calc, onLegal, team = false }: { calc: BpcCalc; onLegal?: () => void; team?: boolean }) {
  const legalText = team
    ? (calc.legal_reason === "exclusao"
      ? "O cliente só fica dentro do limite excluindo da conta pessoas fora do grupo familiar ou benefícios do §14. Há risco de indeferimento: é preciso provar a composição do grupo familiar."
      : "Renda por pessoa entre 1/4 e 1/2 salário mínimo. Possível flexibilização (art. 20, §11-A) com prova de gastos com remédio, tratamento ou cuidador.")
    : calc.legal_reason === "exclusao"
    ? "Você só fica dentro do limite tirando da conta pessoas que não são do grupo familiar. O INSS costuma somar a renda de todos da casa e negar. O advogado prova quem não entra na conta, no INSS ou na Justiça."
    : "A renda por pessoa passa de 1/4 do salário mínimo, mas fica até meio salário mínimo. Nesses casos, com prova de gastos com remédio, tratamento ou cuidador, o advogado pode conseguir o BPC.";
  return (
    <View style={{ gap: spacing.md }} testID="family-result">
      <View style={[styles.box, { borderColor: calc.within_limit ? colors.success : colors.warning }]}>
        <Text style={styles.h}>{calc.within_limit ? "A renda da família está dentro do limite" : "A renda da família passa do limite"}</Text>
        <Text style={styles.big} testID="family-per-capita">{brl(calc.per_capita)} por pessoa</Text>
        <Text style={styles.t}>Limite do BPC: {brl(calc.limit)} por pessoa (1/4 do salário mínimo de {brl(calc.salario_minimo)}).</Text>
        <Text style={styles.t}>Na conta: {calc.counted_n} pessoa(s), renda total de {brl(calc.counted_total)}.</Text>
        {calc.excluded_count ? <Text style={styles.t}>Se o INSS contar todos os {calc.all_n} moradores: {brl(calc.per_capita_all)} por pessoa.</Text> : null}
        {!team ? <ListenButton text={`A renda por pessoa da sua família é de ${brl(calc.per_capita)}. O limite do BPC é ${brl(calc.limit)} por pessoa.`} testID="family-result-listen" /> : null}
      </View>

      <View style={styles.box}>
        <Text style={styles.h}>Quem mora na casa</Text>
        <View style={styles.row}><MaterialCommunityIcons name="account-check" size={26} color={colors.success} /><Text style={styles.t}>{team ? "Cliente" : "Você"}{calc.own_civil_label ? ` (${calc.own_civil_label})` : ""} — {brl(calc.own_income)} — entra na conta</Text></View>
        {calc.members.map((m, i) => (
          <View key={i} style={styles.member} testID={`family-row-${i}`}>
            <View style={styles.row}>
              <MaterialCommunityIcons name={m.counted ? "account-check" : "account-remove"} size={26} color={m.counted ? colors.success : colors.error} />
              <Text style={[styles.t, { fontWeight: "800" }]}>{m.name} ({m.relation_label}{m.civil_label ? `, ${m.civil_label.toLowerCase()}` : ""}) — {brl(m.income)}</Text>
            </View>
            <Text style={[styles.small, { color: m.counted ? colors.success : colors.error }]}>{m.counted ? "Entra na conta" : `Fica fora da conta: ${m.reason}`}</Text>
          </View>
        ))}
      </View>

      {calc.needs_legal ? (
        <View style={styles.legal} testID="family-legal">
          <View style={styles.row}><MaterialCommunityIcons name="scale-balance" size={32} color={colors.brandPrimary} /><Text style={[styles.h, { flex: 1 }]}>{team ? "Caso indicado para o Apoio Jurídico" : "Para o seu caso, o ideal é o Apoio Jurídico"}</Text></View>
          <Text style={styles.t}>{legalText}</Text>
          {onLegal ? <PrimaryButton testID="family-legal-btn" title="Ver o Apoio Jurídico" onPress={onLegal} /> : null}
        </View>
      ) : null}
      {!team ? <Text style={styles.small}>É uma orientação. Quem decide é o INSS.</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  box: { padding: spacing.md, borderRadius: radius.lg, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surface, gap: spacing.sm },
  legal: { padding: spacing.md, borderRadius: radius.lg, borderWidth: 3, borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary, gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  big: { fontSize: fontSize.xl, fontWeight: "800", color: colors.brandPrimary },
  t: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  member: { gap: 2, paddingVertical: spacing.xs, borderTopWidth: 1, borderTopColor: colors.border },
});
