import { useCallback, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Row = { month: string; revenue: number; doctors: number; lawyers: number; app: number };
type Report = { months: Row[]; totals: Omit<Row, "month">; pending: { doctors: number; lawyers: number } };

const brl = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const MONTHS = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];
const label = (k: string) => { const [y, m] = k.split("-"); return `${MONTHS[Number(m) - 1]}/${y}`; };

/** Financeiro: por mês, quanto entrou, quanto foi pago a médicos e advogados e quanto ficou com o app. */
export function SplitReport() {
  const [r, setR] = useState<Report | null>(null);
  const [err, setErr] = useState(false);
  useFocusEffect(useCallback(() => { api<Report>("/admin/finance/split-report?months=12").then((x) => { setR(x); setErr(false); }).catch(() => setErr(true)); }, []));

  if (err) return <Text style={styles.t}>Não foi possível carregar o relatório de repasses.</Text>;
  if (!r) return null;
  return (
    <View style={styles.box} testID="split-report">
      <Text style={styles.h}>Repasses por mês (últimos 12 meses)</Text>
      <View style={styles.tot} testID="split-totals">
        <Line k="Entrou no período" v={r.totals.revenue} />
        <Line k="Pago a médicos" v={r.totals.doctors} color={colors.info} />
        <Line k="Pago a advogados" v={r.totals.lawyers} color={colors.info} />
        <Line k="Ficou com o app" v={r.totals.app} color={colors.success} bold />
      </View>
      {r.pending.doctors || r.pending.lawyers ? (
        <Text style={styles.pend} testID="split-pending">Ainda a pagar: médicos {brl(r.pending.doctors)} • advogados {brl(r.pending.lawyers)}</Text>
      ) : null}
      {r.months.length ? <Chart months={r.months} /> : null}
      {r.months.length === 0 ? <Text style={styles.t} testID="split-empty">Nenhum valor recebido ou repassado nos últimos 12 meses.</Text> : r.months.map((m) => (
        <View key={m.month} style={styles.month} testID={`split-month-${m.month}`}>
          <Text style={styles.mh}>{label(m.month)}</Text>
          <Line k="Entrou" v={m.revenue} />
          <Line k="Médicos" v={m.doctors} />
          <Line k="Advogados" v={m.lawyers} />
          <Line k="Ficou com o app" v={m.app} color={m.app < 0 ? colors.error : colors.success} bold />
        </View>
      ))}
      <Text style={styles.note}>{"“Entrou” soma"} parcelas dos planos, boletos do êxito, consultas médicas (sem as devolvidas), análises de PPP e apoio no CNIS, pelo dia do pagamento. Repasses contam pelo dia em que o PIX foi feito.</Text>
    </View>
  );
}

const SEG = [
  { k: "doctors" as const, l: "Médicos", c: colors.info },
  { k: "lawyers" as const, l: "Advogados", c: colors.warning },
  { k: "app" as const, l: "Ficou com o app", c: colors.success },
];

/** Gráfico de barras: cada mês é uma barra do tamanho do que entrou, dividida entre médicos, advogados e app. */
function Chart({ months }: { months: Row[] }) {
  const max = Math.max(1, ...months.map((m) => Math.max(m.revenue, m.doctors + m.lawyers + Math.max(m.app, 0))));
  return (
    <View style={styles.chart} testID="split-chart">
      <View style={styles.legend}>
        {SEG.map((s) => (
          <View key={s.k} style={styles.legItem}><View style={[styles.dot, { backgroundColor: s.c }]} /><Text style={styles.legT}>{s.l}</Text></View>
        ))}
      </View>
      {months.map((m) => {
        const total = m.doctors + m.lawyers + Math.max(m.app, 0);
        return (
          <View key={m.month} style={styles.barRow} testID={`split-bar-${m.month}`}>
            <Text style={styles.barL}>{label(m.month)}</Text>
            <View style={styles.track}>
              <View style={[styles.bar, { width: `${(total / max) * 100}%` }]}>
                {SEG.map((s) => {
                  const v = s.k === "app" ? Math.max(m.app, 0) : m[s.k];
                  return v > 0 ? <View key={s.k} style={{ flex: v, backgroundColor: s.c }} /> : null;
                })}
              </View>
            </View>
            <Text style={styles.barV}>{brl(m.revenue)}</Text>
          </View>
        );
      })}
    </View>
  );
}

function Line({ k, v, color, bold }: { k: string; v: number; color?: string; bold?: boolean }) {
  return (
    <View style={styles.line}>
      <Text style={[styles.t, bold && styles.b]}>{k}</Text>
      <Text style={[styles.t, styles.b, color ? { color } : null]}>{brl(v)}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  tot: { gap: 4, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  month: { gap: 2, paddingVertical: spacing.sm, borderTopWidth: 1, borderTopColor: colors.border },
  mh: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface, textTransform: "capitalize" },
  line: { flexDirection: "row", justifyContent: "space-between", gap: spacing.sm },
  t: { fontSize: fontSize.base, color: colors.onSurface },
  b: { fontWeight: "800" },
  pend: { fontSize: fontSize.base, fontWeight: "700", color: colors.warning },
  note: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  chart: { gap: spacing.xs, paddingVertical: spacing.sm },
  legend: { flexDirection: "row", flexWrap: "wrap", gap: spacing.md, marginBottom: spacing.xs },
  legItem: { flexDirection: "row", alignItems: "center", gap: 6 },
  dot: { width: 14, height: 14, borderRadius: 7 },
  legT: { fontSize: fontSize.sm, color: colors.onSurface },
  barRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  barL: { width: 72, fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface, textTransform: "capitalize" },
  track: { flex: 1, height: 22, borderRadius: 6, backgroundColor: colors.surfaceSecondary, overflow: "hidden" },
  bar: { height: "100%", flexDirection: "row", borderRadius: 6, overflow: "hidden" },
  barV: { minWidth: 96, textAlign: "right", fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
});
