import { StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

type Linha = { empresa: string; inicio: string; fim: string; situacao: string; observacao: string };
const SIT: Record<string, { t: string; icon: string; cor: string; passo: string }> = {
  falta_no_cnis: { t: "Está na carteira, mas falta no CNIS", icon: "alert-circle", cor: colors.error,
    passo: "O cálculo contou esse trabalho, mas o INSS só aceita depois da comprovação: no Meu INSS, peça 'Atualização de vínculos e remunerações' e anexe a página da carteira, holerites ou o termo de rescisão." },
  datas_diferentes: { t: "Datas diferentes entre carteira e CNIS", icon: "calendar-alert", cor: colors.warning,
    passo: "O cálculo usou as datas mais vantajosas para você. Para valer, comprove no Meu INSS: peça 'Atualização de vínculos e remunerações' com a carteira, holerites ou o termo de rescisão." },
  sem_remuneracao: { t: "No CNIS, mas sem salários em algum período", icon: "cash-remove", cor: colors.warning,
    passo: "Peça à empresa os holerites desse período e solicite no Meu INSS a inclusão das remunerações." },
};

/** Carteira x CNIS: mostra o que falta ou não bate no extrato do INSS, com o que fazer em cada caso. */
export function ComparaCnis({ itens, testID = "compara-cnis" }: { itens: Linha[]; testID?: string }) {
  if (!itens?.length) return null;
  const prob = itens.filter((x) => SIT[x.situacao]);
  const ok = itens.length - prob.length;
  return (
    <View style={[s.card, { borderColor: prob.length ? colors.warning : colors.success }]} testID={testID}>
      <View style={s.topo}>
        <MaterialCommunityIcons name="compare-horizontal" size={26} color={colors.brandPrimary} />
        <View style={{ flex: 1 }}>
          <Text style={s.t}>Carteira x extrato do INSS (CNIS)</Text>
          <Text style={s.small} testID={`${testID}-resumo`}>{prob.length ? `${prob.length} ${prob.length === 1 ? "ponto precisa" : "pontos precisam"} de atenção` : "Todos os trabalhos da carteira aparecem no CNIS"}{ok ? ` · ${ok} ${ok === 1 ? "confere" : "conferem"}` : ""}</Text>
        </View>
      </View>
      {prob.map((x, i) => {
        const c = SIT[x.situacao];
        return (
          <View key={i} style={[s.item, { borderLeftColor: c.cor }]} testID={`${testID}-${x.situacao}`}>
            <View style={s.linha}><MaterialCommunityIcons name={c.icon as any} size={20} color={c.cor} /><Text style={[s.it, { color: c.cor }]}>{c.t}</Text></View>
            <Text style={s.emp}>{x.empresa || "Trabalho"}{x.inicio || x.fim ? ` · ${x.inicio || "?"} a ${x.fim || "?"}` : ""}</Text>
            {x.observacao ? <Text style={s.small}>{x.observacao}</Text> : null}
            <Text style={s.passo}><Text style={{ fontWeight: "800" }}>O que fazer: </Text>{c.passo}</Text>
          </View>
        );
      })}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.lg, borderWidth: 2, backgroundColor: colors.surface },
  topo: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  item: { gap: 4, padding: spacing.sm, borderRadius: radius.md, borderLeftWidth: 4, backgroundColor: colors.surfaceSecondary },
  linha: { flexDirection: "row", alignItems: "center", gap: 6 },
  it: { flex: 1, fontSize: fontSize.base, fontWeight: "800" },
  emp: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  passo: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20 },
});
