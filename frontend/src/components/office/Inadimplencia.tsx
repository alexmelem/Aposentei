import { useCallback, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (v: number) => (v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const MES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];

/** Início do escritório: quanto falta receber no mês e quem está com conta vencida. */
export function Inadimplencia({ onAbrirCliente, onVerFinanceiro }: { onAbrirCliente: (id: string) => void; onVerFinanceiro: () => void }) {
  const [d, setD] = useState<any>(null);
  useFocusEffect(useCallback(() => { api<any>("/office/gestao/inadimplencia").then(setD).catch(() => setD(null)); }, []));
  if (!d) return null;
  const pct = d.recebido_mes + d.falta_receber_mes > 0 ? Math.round((d.recebido_mes / (d.recebido_mes + d.falta_receber_mes)) * 100) : 0;
  return (
    <View style={s.card} testID="office-inadimplencia">
      <Text style={s.h}>Recebimentos de {MES[Number(d.mes.slice(5)) - 1]}</Text>
      <View style={s.kpis}>
        <View style={s.kpi} testID="inad-recebido"><Text style={s.rot}>Recebido</Text><Text style={[s.val, { color: colors.success }]}>{brl(d.recebido_mes)}</Text></View>
        <View style={s.kpi} testID="inad-falta"><Text style={s.rot}>Falta receber</Text><Text style={s.val}>{brl(d.falta_receber_mes)}</Text>
          <Text style={s.sub}>{brl(d.a_vencer_mes)} a vencer · {brl(d.vencido_mes)} vencido</Text></View>
      </View>
      <View style={s.barra} accessibilityLabel={`${pct}% do mês recebido`}><View style={[s.barraOk, { width: `${pct}%` }]} /></View>
      <Text style={s.h2}>Cobranças vencidas{d.vencido_total ? ` · ${brl(d.vencido_total)}` : ""}</Text>
      {!d.clientes.length ? <Text style={s.p} testID="inad-vazio">Nenhum cliente com conta vencida.</Text> : d.clientes.slice(0, 8).map((c: any, i: number) => (
        <Pressable key={c.client_id || "sem"} disabled={!c.client_id} onPress={() => c.client_id && onAbrirCliente(c.client_id)} testID={`inad-cli-${i}`} accessibilityRole="button"
          style={({ pressed }) => [s.item, { borderLeftColor: c.dias > 30 ? colors.error : colors.warning }, pressed && { opacity: 0.8 }]}>
          <View style={{ flex: 1, minWidth: 0 }}>
            <Text style={s.nome} numberOfLines={1}>{c.nome}</Text>
            <Text style={s.p}>{c.contas} conta(s) · vencida há {c.dias} dia(s){c.reenviadas ? " · cobrança reenviada no WhatsApp" : c.com_cobranca ? "" : " · sem cobrança gerada"}{c.client_id && !c.whatsapp ? " · sem WhatsApp" : ""}</Text>
          </View>
          <Text style={[s.nome, { color: colors.error }]}>{brl(c.total)}</Text>
        </Pressable>
      ))}
      {d.clientes.length > 8 ? <Text style={s.p}>E mais {d.clientes.length - 8} cliente(s).</Text> : null}
      <Pressable onPress={onVerFinanceiro} style={s.link} testID="inad-financeiro" accessibilityRole="button"><Text style={s.linkT}>Abrir o Financeiro ›</Text></Pressable>
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, boxShadow: "0px 1px 6px rgba(15, 23, 42, 0.08)" },
  h: { fontSize: fontSize.md, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface, marginTop: spacing.xs },
  kpis: { flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" },
  kpi: { flex: 1, minWidth: 140, gap: 2, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  rot: { fontSize: fontSize.xs, color: colors.muted, fontWeight: "700" },
  val: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  sub: { fontSize: fontSize.xs, color: colors.muted },
  barra: { height: 8, borderRadius: 4, backgroundColor: colors.surfaceSecondary, overflow: "hidden" },
  barraOk: { height: 8, backgroundColor: colors.success },
  item: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48, paddingVertical: spacing.xs, paddingHorizontal: spacing.sm, borderLeftWidth: 5, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  nome: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.xs, color: colors.muted },
  link: { minHeight: 44, justifyContent: "center" },
  linkT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
