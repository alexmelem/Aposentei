import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (n: number) => n.toLocaleString("pt-BR", { style: "currency", currency: "BRL" }).replace(/\s/g, "\u00a0");
const mesAtual = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; };
const mover = (m: string, n: number) => { const [a, b] = m.split("-").map(Number); const d = new Date(a, b - 1 + n, 1); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}`; };
const NOMES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

/** Equipe: quem mais indicou clientes no mês e quanto cada indicador gerou. */
export function RankingIndicadores() {
  const [mes, setMes] = useState(mesAtual());
  const [d, setD] = useState<any>(null);
  const load = useCallback(() => { setD(null); api<any>(`/admin/parceiros/ranking?mes=${mes}`).then(setD).catch(() => setD({ ranking: [], erro: true })); }, [mes]);
  useFocusEffect(load);
  const [a, m] = mes.split("-");
  return (
    <View style={s.card} testID="ranking-indicadores">
      <Text style={s.title}>Ranking de indicadores</Text>
      <View style={s.nav}>
        <Pressable testID="ranking-mes-anterior" onPress={() => setMes(mover(mes, -1))} style={s.navBtn} accessibilityRole="button" accessibilityLabel="Mês anterior"><Text style={s.navT}>‹</Text></Pressable>
        <Text style={s.mes} testID="ranking-mes">{NOMES[Number(m) - 1]}/{a}</Text>
        <Pressable testID="ranking-mes-proximo" onPress={() => setMes(mover(mes, 1))} disabled={mes >= mesAtual()} style={[s.navBtn, mes >= mesAtual() && { opacity: 0.4 }]} accessibilityRole="button" accessibilityLabel="Próximo mês"><Text style={s.navT}>›</Text></Pressable>
      </View>
      {!d ? <ActivityIndicator color={colors.brandPrimary} /> : d.erro ? <Text style={[s.line, { color: colors.error }]}>Não foi possível carregar o ranking agora.</Text> : (
        <>
          <Text style={s.line} testID="ranking-total">{d.total_novos} cliente(s) novo(s) indicados · {brl(d.total_gerado || 0)} pagos pelos indicados</Text>
          {!d.ranking.length ? <Text style={s.line}>Nenhum indicador cadastrado.</Text> : d.ranking.map((r: any, i: number) => (
            <View key={r.code} style={s.row} testID={`ranking-linha-${r.code}`}>
              <View style={[s.pos, i < 3 && r.gerado + r.novos > 0 && { backgroundColor: colors.brandPrimary }]}><Text style={[s.posT, i < 3 && r.gerado + r.novos > 0 && { color: colors.onBrandPrimary }]}>{i + 1}</Text></View>
              <View style={{ flex: 1, minWidth: 140 }}>
                <Text style={s.nome} numberOfLines={1}>{r.nome}{r.nome !== r.code ? ` · ${r.code}` : ""}{r.ativo ? "" : " (inativo)"}</Text>
                <Text style={s.line}>{r.novos} novo(s) no mês · {r.clientes} cliente(s) no total · {r.pagamentos} pagamento(s)</Text>
              </View>
              <View style={{ alignItems: "flex-end" }}>
                <Text style={s.valor}>{brl(r.gerado)}</Text>
                <Text style={s.line}>parte: {brl(r.parte)}</Text>
              </View>
            </View>
          ))}
        </>
      )}
    </View>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: colors.surface, borderRadius: radius.lg, padding: spacing.md, gap: spacing.sm, borderWidth: 1, borderColor: colors.border },
  title: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  nav: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  navBtn: { width: 44, height: 44, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, alignItems: "center", justifyContent: "center" },
  navT: { fontSize: fontSize.xl, color: colors.brandPrimary, fontWeight: "800" },
  mes: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface, minWidth: 80, textAlign: "center" },
  line: { fontSize: fontSize.sm, color: colors.muted },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm, borderTopWidth: 1, borderTopColor: colors.divider, paddingTop: spacing.sm },
  pos: { width: 32, height: 32, borderRadius: 16, backgroundColor: colors.surfaceSecondary, alignItems: "center", justifyContent: "center" },
  posT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  nome: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  valor: { fontSize: fontSize.base, fontWeight: "800", color: colors.success },
});
