import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { SplitReport } from "@/src/components/admin/SplitReport";

const brl = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const dt = (d?: string) => (d ? d.split("-").reverse().join("/") : "-");
const ST: Record<string, { label: string; color: string }> = {
  inadimplente: { label: "Inadimplente", color: colors.error },
  em_dia: { label: "Em dia", color: colors.success },
  quitado: { label: "Quitado", color: colors.info },
};

/** Dossiê v6: encerra todos os planos pagos à plataforma e cancela as parcelas futuras (com confirmação). */
function ClosePlans() {
  const [ask, setAsk] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const run = async () => {
    setBusy(true);
    try { const r = await api<any>("/admin/plans/close-all", { method: "POST" }); setMsg(`${r.closed} plano(s) encerrado(s) e ${r.cancelled_payments} parcela(s) cancelada(s).`); setAsk(false); }
    catch { setMsg("Não foi possível encerrar agora."); } finally { setBusy(false); }
  };
  return (
    <View style={styles.alert} testID="close-plans">
      <Text style={{ fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface }}>Encerrar planos pagos à plataforma</Text>
      <Text style={{ fontSize: fontSize.sm, color: colors.muted }}>Cancela as parcelas futuras de todos os planos ativos (também no Asaas) e avisa cada cliente. Não dá para desfazer.</Text>
      {ask ? (
        <View style={{ flexDirection: "row", gap: spacing.sm }}>
          <Pressable testID="close-plans-confirm" onPress={run} disabled={busy} style={[styles.btn, { backgroundColor: colors.error }]}><Text style={{ color: colors.onError, fontWeight: "800" }}>{busy ? "Encerrando..." : "Sim, encerrar todos"}</Text></Pressable>
          <Pressable testID="close-plans-no" onPress={() => setAsk(false)} style={[styles.btn, { borderWidth: 2, borderColor: colors.border }]}><Text style={{ color: colors.onSurface, fontWeight: "800" }}>Voltar</Text></Pressable>
        </View>
      ) : <Pressable testID="close-plans-btn" onPress={() => { setAsk(true); setMsg(null); }} style={[styles.btn, { borderWidth: 2, borderColor: colors.error }]}><Text style={{ color: colors.error, fontWeight: "800" }}>Encerrar todos os planos agora</Text></Pressable>}
      {msg ? <Text style={{ fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface }} testID="close-plans-msg">{msg}</Text> : null}
    </View>
  );
}

/** Financeiro da equipe: totais, alertas de inadimplência e divisão por cliente. */
export function FinancePanel({ bottom }: { bottom: number }) {
  const router = useRouter();
  const [d, setD] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const load = useCallback(async () => { setLoading(true); try { setD(await api("/admin/finance")); } catch {} finally { setLoading(false); } }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  if (!d && loading) return <View style={styles.center}><ActivityIndicator size="large" color={colors.brandPrimary} /></View>;
  const t = d?.totals || {};
  const wa = (n?: string) => n && Linking.openURL(`https://wa.me/55${n.replace(/^55/, "")}`);

  return (
    <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: bottom + spacing.xl }} refreshControl={<RefreshControl refreshing={loading} onRefresh={load} tintColor={colors.brandPrimary} />}>
      <View style={styles.grid} testID="finance-totals">
        <Box label="Total cobrado" value={brl(t.total)} color={colors.brandPrimary} />
        <Box label="Recebido" value={brl(t.paid)} color={colors.success} />
        <Box label="A vencer" value={brl(t.open)} color={colors.info} />
        <Box label="Em atraso" value={brl(t.overdue)} color={colors.error} />
      </View>

      <SplitReport />

      <ClosePlans />

      {d?.alerts?.length ? (
        <View style={styles.alert} testID="finance-alerts">
          <View style={styles.row}><MaterialCommunityIcons name="alert-octagon" size={28} color={colors.error} /><Text style={styles.alertTitle}>{d.delinquent_count} cliente(s) inadimplente(s)</Text></View>
          {d.alerts.slice(0, 20).map((a: any, i: number) => (
            <View key={i} style={styles.alertRow} testID={`finance-alert-${i}`}>
              <Pressable style={{ flex: 1 }} onPress={() => router.push(`/admin/client/${a.user_id}`)}>
                <Text style={styles.line}>{a.name} · {brl(a.value)}</Text>
                <Text style={styles.muted}>Venceu {dt(a.due_date)} · {a.days_late} dia(s) de atraso</Text>
              </Pressable>
              {a.whatsapp ? <Pressable testID={`finance-alert-wa-${i}`} onPress={() => wa(a.whatsapp)} style={styles.waBtn} accessibilityLabel="Cobrar no WhatsApp"><MaterialCommunityIcons name="whatsapp" size={26} color={colors.onBrandSecondary} /></Pressable> : null}
            </View>
          ))}
        </View>
      ) : <View style={styles.ok} testID="finance-no-alerts"><MaterialCommunityIcons name="check-circle" size={24} color={colors.success} /><Text style={styles.line}>Nenhum pagamento em atraso.</Text></View>}

      <Text style={styles.h}>Por cliente ({d?.clients?.length || 0})</Text>
      {!d?.clients?.length ? <Text style={styles.muted} testID="finance-empty">Nenhum boleto emitido ainda.</Text> : null}
      {(d?.clients || []).map((c: any) => {
        const st = ST[c.status] || ST.em_dia;
        const pct = c.total ? Math.round((c.paid / c.total) * 100) : 0;
        return (
          <Pressable key={c.user_id} testID={`finance-client-${c.user_id}`} style={[styles.card, c.status === "inadimplente" && { borderColor: colors.error }]} onPress={() => router.push(`/admin/client/${c.user_id}`)}>
            <View style={styles.row}>
              <Text style={[styles.line, { flex: 1, fontWeight: "800" }]}>{c.name}</Text>
              <View style={[styles.pill, { backgroundColor: st.color }]}><Text style={styles.pillText}>{st.label}</Text></View>
            </View>
            <Text style={styles.muted}>Total {brl(c.total)} · Recebido {brl(c.paid)} · A vencer {brl(c.open)}{c.overdue ? ` · Atraso ${brl(c.overdue)}` : ""}</Text>
            <View style={styles.bar}><View style={[styles.fill, { width: `${pct}%` }]} /></View>
            <Text style={styles.muted}>{c.count} boleto(s){c.next_due ? ` · próximo vence ${dt(c.next_due)}` : ""}{c.mode === "demo" ? " · demonstração" : ""}</Text>
          </Pressable>
        );
      })}
    </ScrollView>
  );
}

function Box({ label, value, color }: { label: string; value: string; color: string }) {
  return (
    <View style={[styles.box, { borderColor: color }]}>
      <Text style={styles.muted}>{label}</Text>
      <Text style={[styles.boxValue, { color }]}>{value}</Text>
    </View>
  );
}

const styles = StyleSheet.create({
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  box: { flexGrow: 1, flexBasis: 160, padding: spacing.sm, borderRadius: radius.md, borderWidth: 2, backgroundColor: colors.surface },
  boxValue: { fontSize: fontSize.lg, fontWeight: "800" },
  alert: { padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.error, gap: spacing.sm },
  btn: { flex: 1, minHeight: 48, borderRadius: radius.md, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.sm },
  alertTitle: { flex: 1, fontSize: fontSize.lg, fontWeight: "800", color: colors.error },
  alertRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48, borderTopWidth: 1, borderTopColor: colors.border, paddingTop: spacing.sm },
  waBtn: { width: 48, height: 48, borderRadius: 24, backgroundColor: colors.brandSecondary, alignItems: "center", justifyContent: "center" },
  ok: { flexDirection: "row", gap: spacing.sm, alignItems: "center", padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  card: { padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, gap: 6 },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  line: { fontSize: fontSize.base, color: colors.onSurface },
  muted: { fontSize: fontSize.sm, color: colors.muted },
  pill: { paddingHorizontal: 10, paddingVertical: 4, borderRadius: radius.sm },
  pillText: { color: colors.onBrandPrimary, fontSize: fontSize.sm, fontWeight: "800" },
  bar: { height: 8, borderRadius: 4, backgroundColor: colors.surfaceSecondary, overflow: "hidden" },
  fill: { height: 8, backgroundColor: colors.success },
});
