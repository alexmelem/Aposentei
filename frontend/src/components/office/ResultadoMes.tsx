import { StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";

const brl = (v: number) => (v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

/** Resultado: recebido menos gastos, do mês escolhido (ou do ano) e a lista mês a mês. */
export function ResultadoMes({ d, mes }: { d: any; mes: number | null }) {
  const sel = mes != null ? d.meses[mes] : null;
  const rec = sel ? sel.receitas : d.receitas;
  const gas = sel ? sel.gastos : d.total;
  const res = sel ? sel.resultado : d.resultado;
  const cor = (v: number) => (v < 0 ? colors.error : v > 0 ? colors.success : colors.muted);
  const ate = d.ano === new Date().getFullYear() ? new Date().getMonth() + 1 : 12;
  return (
    <View style={s.card} testID="resultado-mes">
      <Text style={s.h}>{sel ? `Resultado de ${MES[mes as number]}/${d.ano}` : `Resultado de ${d.ano}`}</Text>
      <View style={s.linha}><Text style={s.p}>Recebido</Text><Text style={[s.t, { color: colors.success }]} testID="resultado-receitas">{brl(rec)}</Text></View>
      <View style={s.linha}><Text style={s.p}>Gastos</Text><Text style={[s.t, { color: colors.error }]}>− {brl(gas)}</Text></View>
      <View style={[s.linha, s.total]}>
        <Text style={s.t}>{res < 0 ? "Prejuízo" : "Lucro"}</Text>
        <Text style={[s.v, { color: cor(res) }]} numberOfLines={1} adjustsFontSizeToFit testID="resultado-valor">{brl(res)}</Text>
      </View>
      {!sel && d.margem != null ? <Text style={s.p}>Margem do ano: {String(d.margem).replace(".", ",")}% do que entrou.</Text> : null}
      {!sel ? (
        <View style={s.tabela} testID="resultado-meses">
          <View style={s.mesL}>
            <Text style={[s.cab, { width: 40 }]}>Mês</Text>
            <Text style={[s.cab, s.num]}>Recebido</Text>
            <Text style={[s.cab, s.num]}>Gastos</Text>
            <Text style={[s.cab, s.num]}>Resultado</Text>
          </View>
          {d.meses.slice(0, ate).map((m: any, i: number) => (
            <View key={m.mes} style={s.mesL}>
              <Text style={[s.p, { width: 40 }]}>{MES[i]}</Text>
              <Text style={[s.p, s.num]}>{brl(m.receitas)}</Text>
              <Text style={[s.p, s.num]}>{brl(m.gastos)}</Text>
              <Text style={[s.t, s.num, { color: cor(m.resultado) }]}>{brl(m.resultado)}</Text>
            </View>
          ))}
        </View>
      ) : null}
      <Text style={s.p}>Recebido = contas a receber baixadas no Financeiro (inclui cobranças pagas).</Text>
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  linha: { flexDirection: "row", justifyContent: "space-between", alignItems: "center", minHeight: 32 },
  total: { borderTopWidth: 1, borderTopColor: colors.divider, paddingTop: spacing.xs },
  v: { fontSize: fontSize.lg, fontWeight: "800", flexShrink: 1, marginLeft: spacing.sm },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  tabela: { marginTop: spacing.xs, gap: 2 },
  mesL: { flexDirection: "row", alignItems: "center", minHeight: 28, borderTopWidth: 1, borderTopColor: colors.divider },
  cab: { fontSize: 12, fontWeight: "800", color: colors.onSurface },
  num: { flex: 1, textAlign: "right", fontSize: 12 },
});
