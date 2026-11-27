import { useCallback, useState } from "react";
import { ActivityIndicator, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { ProSettings } from "@/src/components/ProSettings";
import { ProLedger } from "@/src/components/ProLedger";
import { WhatsAppSync } from "@/src/components/WhatsAppSync";

type Item = { order_id: string; patient: string; fee: number; group: "recebido" | "a_receber" | "em_andamento"; date?: string | null };
type Fin = { totals: Record<string, number>; items: Item[]; pix_key?: string; pix_key_type?: string; fee?: number; note: string; price?: number; min_price?: number; asaas_wallet_id?: string };
const brl = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const GROUPS: { key: Item["group"]; label: string; color: string }[] = [
  { key: "a_receber", label: "A receber (laudo entregue)", color: colors.warning },
  { key: "recebido", label: "Recebido", color: colors.success },
  { key: "em_andamento", label: "Em andamento", color: colors.info },
];

/** Médico acompanha quanto recebeu, quanto tem a receber e os atendimentos em andamento. */
export default function DoctorFinance() {
  const insets = useSafeAreaInsets();
  const [d, setD] = useState<Fin | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);
  const load = useCallback(async () => { setLoading(true); try { setD(await api<Fin>("/doctor/finance")); setErr(null); } catch { setErr("Não foi possível carregar."); } finally { setLoading(false); } }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  return (
    <View style={styles.root}>
      <ScreenHeader title="Meu financeiro" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} testID="doctor-finance-screen"
        refreshControl={<RefreshControl refreshing={loading && !!d} onRefresh={load} tintColor={colors.brandPrimary} />}>
        {!d ? (err ? <Text style={styles.err}>{err}</Text> : <ActivityIndicator size="large" color={colors.brandPrimary} />) : (<>
          <View style={styles.grid}>
            {GROUPS.map((g) => (
              <View key={g.key} style={[styles.tot, { borderColor: g.color }]} testID={`doctor-fin-total-${g.key}`}>
                <Text style={styles.totL}>{g.label}</Text>
                <Text style={[styles.totV, { color: g.color }]}>{brl(d.totals[g.key])}</Text>
              </View>
            ))}
          </View>
          <View style={styles.card}>
            <Text style={styles.t}>PIX (repasse quando não há carteira Asaas): <Text style={styles.b}>{d.pix_key ? `${d.pix_key} (${d.pix_key_type})` : "não cadastrado — peça à equipe"}</Text></Text>
            <Text style={styles.note}>{d.note}</Text>
          </View>
          <ProLedger />
          <WhatsAppSync pro />
          <ProSettings kind="doctor" price={d.price || 0} minPrice={d.min_price || 250} wallet={d.asaas_wallet_id || ""} onSaved={load} />
          {GROUPS.map((g) => {
            const list = d.items.filter((i) => i.group === g.key);
            if (!list.length) return null;
            return (
              <View key={g.key} style={{ gap: spacing.xs }}>
                <Text style={styles.h}>{g.label}</Text>
                {list.map((i) => (
                  <View key={i.order_id} style={styles.row} testID={`doctor-fin-item-${i.order_id}`}>
                    <Text style={[styles.t, { flex: 1 }]}>{i.patient}{i.date ? ` · ${new Date(i.date).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" })}` : ""}</Text>
                    <Text style={[styles.b, { color: g.color }]}>{brl(i.fee)}</Text>
                  </View>
                ))}
              </View>
            );
          })}
          {!d.items.length ? <Text style={styles.t} testID="doctor-fin-empty">Ainda não há atendimentos.</Text> : null}
        </>)}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  tot: { flexGrow: 1, flexBasis: 150, gap: 4, padding: spacing.md, borderRadius: radius.md, borderWidth: 2 },
  totL: { fontSize: fontSize.sm, color: colors.onSurface, fontWeight: "700" },
  totV: { fontSize: fontSize.xl, fontWeight: "800" },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface },
  b: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  note: { fontSize: fontSize.sm, color: colors.muted },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 52, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700" },
});
