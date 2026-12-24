import { useCallback, useEffect, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { msgErro } from "@/src/utils/erro";
import { MetasGastos } from "@/src/components/office/MetasGastos";
import { ResultadoMes } from "@/src/components/office/ResultadoMes";

const brl = (v: number) => (v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const CATS: [string, string, string][] = [["fornecedores", "Fornecedores", colors.brandPrimary], ["contas_consumo", "Luz, água e telefone", colors.warning],
  ["salarios", "Salários", colors.success], ["impostos", "Impostos e guias", colors.error], ["outras", "Outras despesas", colors.muted]];

/** Gastos por categoria: quanto o escritório paga por mês com fornecedores, contas, salários, impostos e outras despesas. */
export default function Gastos() {
  const [ano, setAno] = useState(new Date().getFullYear());
  const [d, setD] = useState<any>(null);
  const [mes, setMes] = useState<number | null>(null);
  const load = useCallback(() => { setD(null); api<any>(`/office/gastos?ano=${ano}`).then(setD).catch((e) => setD({ erro: msgErro(e, "Os gastos ficam com o dono e a equipe do Financeiro.") })); }, [ano]);
  useEffect(() => { load(); }, [load]);
  const totM = (m: any) => CATS.reduce((a, [k]) => a + m[k], 0);
  const maior = d?.meses ? Math.max(1, ...d.meses.map(totM)) : 1;
  const sel = d?.meses && mes != null ? d.meses[mes] : null;
  const base = sel || d?.totais;
  const totBase = sel ? totM(sel) : d?.total || 0;
  return (
    <View style={s.root}>
      <ScreenHeader title="Gastos e resultado" />
      <ScrollView contentContainerStyle={s.scroll} testID="gastos">
        <View style={s.nav}>
          <Pressable testID="gastos-anterior" onPress={() => { setMes(null); setAno(ano - 1); }} style={s.navB} accessibilityLabel="Ano anterior"><MaterialCommunityIcons name="chevron-left" size={28} color={colors.onSurface} /></Pressable>
          <Text style={s.h} testID="gastos-ano">{ano}</Text>
          <Pressable testID="gastos-proximo" onPress={() => { setMes(null); setAno(ano + 1); }} style={s.navB} accessibilityLabel="Próximo ano"><MaterialCommunityIcons name="chevron-right" size={28} color={colors.onSurface} /></Pressable>
        </View>
        {!d ? <ActivityIndicator color={colors.brandPrimary} /> : d.erro ? <Text style={s.err} testID="gastos-erro">{d.erro}</Text> : (<>
          <View style={s.resumo}>
            <View style={s.box}><Text style={s.p}>Total pago no ano</Text><Text style={s.v} numberOfLines={1} adjustsFontSizeToFit testID="gastos-total">{brl(d.total)}</Text></View>
            <View style={s.box}><Text style={s.p}>Média por mês</Text><Text style={s.v} numberOfLines={1} adjustsFontSizeToFit>{brl(d.media_mensal)}</Text></View>
          </View>
          <ResultadoMes d={d} mes={mes} />
          <MetasGastos cats={CATS} metas={d.metas} mesAtual={d.meses[ano === new Date().getFullYear() ? new Date().getMonth() : 11]} pode={!!d.pode_metas} passado={ano < new Date().getFullYear()} onSalvo={(m) => setD({ ...d, metas: m })} />
          <View style={s.card} testID="gastos-meses">
            <Text style={s.h}>Por mês</Text>
            <View style={s.barras}>
              {d.meses.map((m: any, i: number) => (
                <Pressable key={m.mes} testID={`gastos-mes-${i + 1}`} onPress={() => setMes(mes === i ? null : i)} style={s.col} accessibilityRole="button" accessibilityLabel={`${MES[i]}: ${brl(totM(m))}`}>
                  <View style={[s.trilho, mes === i && { borderWidth: 2, borderColor: colors.onSurface }]}>
                    {CATS.slice().reverse().map(([k, , cor]) => m[k] ? <View key={k} style={{ height: `${(m[k] / maior) * 100}%`, backgroundColor: cor }} /> : null)}
                  </View>
                  <Text style={[s.mesT, mes === i && { color: colors.onSurface, fontWeight: "800" }]}>{MES[i]}</Text>
                </Pressable>
              ))}
            </View>
            <Text style={s.p}>Toque num mês para ver o detalhe.</Text>
          </View>
          <View style={s.card} testID="gastos-categorias">
            <Text style={s.h}>{sel ? `${MES[mes as number]}/${ano}: ${brl(totBase)}` : `Ano todo: ${brl(totBase)}`}</Text>
            {CATS.map(([k, nome, cor]) => (
              <View key={k} style={s.item} testID={`gastos-cat-${k}`}>
                <View style={[s.ponto, { backgroundColor: cor }]} />
                <View style={{ flex: 1, minWidth: 0 }}>
                  <Text style={s.t}>{nome}</Text>
                  <View style={s.trilhoH}><View style={{ width: `${totBase ? (base[k] / totBase) * 100 : 0}%`, height: "100%", backgroundColor: cor, borderRadius: 3 }} /></View>
                </View>
                <View style={{ alignItems: "flex-end" }}><Text style={s.t}>{brl(base[k])}</Text><Text style={s.p}>{totBase ? Math.round((base[k] / totBase) * 100) : 0}%</Text></View>
              </View>
            ))}
          </View>
          <Text style={s.p}>Conta o que foi pago: fornecedores e contas pela Conta Digital, salários da folha e as despesas pagas no Financeiro.</Text>
        </>)}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surfaceSecondary },
  scroll: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl, maxWidth: "100%", width: "100%", alignSelf: "center" },
  nav: { flexDirection: "row", alignItems: "center", justifyContent: "space-between" },
  navB: { minWidth: 48, minHeight: 48, alignItems: "center", justifyContent: "center" },
  resumo: { flexDirection: "row", gap: spacing.sm },
  box: { flex: 1, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, gap: 2 },
  v: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  barras: { flexDirection: "row", alignItems: "flex-end", height: 150, gap: 0, marginTop: spacing.xs },
  col: { flex: 1, alignItems: "center", gap: 4, minHeight: 44, paddingHorizontal: 2 },
  trilho: { width: "100%", height: 124, justifyContent: "flex-end", borderRadius: 3, backgroundColor: colors.surfaceTertiary, overflow: "hidden" },
  trilhoH: { height: 6, borderRadius: 3, backgroundColor: colors.surfaceTertiary, marginTop: 4, overflow: "hidden" },
  mesT: { fontSize: 11, color: colors.muted },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 52, borderTopWidth: 1, borderTopColor: colors.divider, paddingVertical: spacing.xs },
  ponto: { width: 10, height: 10, borderRadius: 5 },
  h: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  err: { color: colors.error, fontWeight: "700" },
});
