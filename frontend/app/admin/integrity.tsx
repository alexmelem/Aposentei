import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { fmtDate } from "@/src/utils/format";

const SEV: Record<string, { label: string; color: string }> = {
  critica: { label: "Crítico", color: colors.error },
  alta: { label: "Alto", color: colors.error },
  media: { label: "Médio", color: colors.warning },
  baixa: { label: "Baixo", color: colors.muted },
};
const RUN_LABEL: Record<string, string> = { concluida: "concluída", parcial: "parcial (continua na próxima)", ignorada: "ignorada (outra rodada em andamento)" };
const TIPO: Record<string, string> = {
  hash_divergente: "Conteúdo da versão foi alterado",
  numero_fora_de_sequencia: "Numeração das versões fora de ordem",
  rotina_parada: "A conferência automática parou",
};

/** Tela de Avisos: avisos de integridade do acervo e marcação como resolvido (só equipe). */
export default function IntegrityAlerts() {
  const insets = useSafeAreaInsets();
  const [data, setData] = useState<{ alerts: any[]; runs: any[] } | null>(null);
  const [filter, setFilter] = useState<"abertos" | "resolvidos">("abertos");
  const [busy, setBusy] = useState<string | null>(null);
  const [err, setErr] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);

  const load = useCallback(async () => {
    try { setData(await api<any>("/admin/integrity/alerts")); setErr(null); }
    catch { setErr("Não foi possível carregar os avisos. Puxe para atualizar."); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const resolve = async (key: string) => {
    setBusy(key); setErr(null);
    try { await api(`/admin/integrity/alerts/${key}/resolve`, { method: "POST" }); await load(); }
    catch { setErr("Não foi possível marcar como resolvido. Tente de novo."); }
    finally { setBusy(null); }
  };

  const list = (data?.alerts || []).filter((a) => (filter === "abertos" ? a.open : !a.open));
  const openCount = (data?.alerts || []).filter((a) => a.open).length;
  const last = data?.runs?.[0];

  return (
    <View style={styles.root}>
      <ScreenHeader title="Avisos de integridade" />
      {!data && !err ? <View style={styles.center}><ActivityIndicator size="large" color={colors.brandPrimary} /></View> : (
        <ScrollView testID="integrity-screen" contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}
          refreshControl={<RefreshControl refreshing={refreshing} onRefresh={async () => { setRefreshing(true); await load(); setRefreshing(false); }} />}>
          {err ? <Text testID="integrity-error" style={[styles.t, { color: colors.error, fontWeight: "700" }]}>{err}</Text> : null}
          <View style={styles.card} testID="integrity-last-run">
            <Text style={styles.h}>Última conferência automática</Text>
            {last ? (
              <Text style={styles.small}>{fmtDate(last.at)} · {RUN_LABEL[last.status] || last.status} · {last.offices ?? 0} escritório(s), {last.artifacts ?? 0} artefato(s), {last.achados ?? 0} achado(s)</Text>
            ) : <Text style={styles.small}>Ainda não rodou.</Text>}
            <Text style={styles.small}>Roda uma vez por dia; o horário pode variar.</Text>
          </View>
          <View style={styles.row}>
            {(["abertos", "resolvidos"] as const).map((f) => (
              <Pressable key={f} testID={`integrity-filter-${f}`} accessibilityRole="button" onPress={() => setFilter(f)}
                style={[styles.chip, filter === f && { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary }]}>
                <Text style={[styles.chipText, filter === f && { color: colors.onBrandPrimary }]}>{f === "abertos" ? `Abertos (${openCount})` : "Resolvidos"}</Text>
              </Pressable>
            ))}
          </View>
          {!list.length ? (
            <Text testID="integrity-empty" style={styles.small}>{filter === "abertos" ? "Nenhum aviso aberto. O acervo está íntegro." : "Nenhum aviso resolvido ainda."}</Text>
          ) : list.map((a) => {
            const s = SEV[a.severidade] || SEV.baixa;
            return (
              <View key={a.key + (a.resolved_at || "")} style={[styles.card, { borderLeftWidth: 4, borderLeftColor: s.color }]} testID={`integrity-alert-${a.key}`}>
                <Text style={[styles.sev, { color: s.color }]}>{s.label}</Text>
                <Text style={styles.t}>{TIPO[a.tipo] || a.tipo}</Text>
                {a.detalhe ? <Text style={styles.small}>{a.detalhe}</Text> : null}
                <Text style={styles.small}>{fmtDate(a.at)}{a.office_id ? ` · escritório ${a.office_id}` : ""}{a.artifact_id ? ` · artefato ${a.artifact_id}` : ""}{a.numero ? ` · versão ${a.numero}` : ""}</Text>
                {a.envio_falhou ? <Text style={[styles.small, { color: colors.error }]}>O e-mail deste aviso não foi enviado.</Text> : null}
                {a.open ? (
                  <Pressable testID={`integrity-resolve-${a.key}`} accessibilityRole="button" disabled={busy === a.key} onPress={() => resolve(a.key)}
                    style={({ pressed }) => [styles.btn, { opacity: busy === a.key ? 0.5 : pressed ? 0.8 : 1 }]}>
                    {busy === a.key ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={styles.btnText}>Marcar como resolvido</Text>}
                  </Pressable>
                ) : <Text style={styles.small}>Resolvido em {fmtDate(a.resolved_at)}{a.resolved_by ? ` por ${a.resolved_by}` : ""}</Text>}
              </View>
            );
          })}
        </ScrollView>
      )}
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  center: { flex: 1, alignItems: "center", justifyContent: "center" },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24, fontWeight: "700" },
  small: { fontSize: fontSize.sm, color: colors.muted },
  sev: { fontSize: fontSize.sm, fontWeight: "800", textTransform: "uppercase" },
  row: { flexDirection: "row", gap: spacing.sm },
  chip: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, justifyContent: "center" },
  chipText: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  btn: { marginTop: spacing.xs, minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnText: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
