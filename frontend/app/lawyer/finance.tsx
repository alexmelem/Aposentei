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

type Item = { id: string; client: string; label: string; value: number; group: "recebido" | "a_receber"; date?: string | null };
type Fin = { totals: Record<string, number>; items: Item[]; pix_key?: string; pix_key_type?: string; price?: number; min_price?: number; asaas_wallet_id?: string };
const brl = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const GROUPS = [{ key: "a_receber", label: "A receber", color: colors.warning }, { key: "recebido", label: "Recebido", color: colors.success }] as const;

/** Advogado acompanha a parte dele: plano jurídico, % dos atrasados e reuniões pagas. */
export default function LawyerFinance() {
  const insets = useSafeAreaInsets();
  const [d, setD] = useState<Fin | null>(null);
  const [loading, setLoading] = useState(false);
  const load = useCallback(async () => { setLoading(true); try { setD(await api<Fin>("/lawyer/finance")); } catch {} finally { setLoading(false); } }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  return (
    <View style={styles.root}>
      <ScreenHeader title="Meu financeiro" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} testID="lawyer-finance-screen"
        refreshControl={<RefreshControl refreshing={loading && !!d} onRefresh={load} tintColor={colors.brandPrimary} />}>
        {!d ? <ActivityIndicator size="large" color={colors.brandPrimary} /> : (<>
          <View style={styles.grid}>
            {GROUPS.map((g) => (
              <View key={g.key} style={[styles.tot, { borderColor: g.color }]} testID={`lawyer-fin-total-${g.key}`}>
                <Text style={styles.b}>{g.label}</Text>
                <Text style={[styles.v, { color: g.color }]}>{brl(d.totals[g.key])}</Text>
              </View>
            ))}
          </View>
          <View style={styles.card}>
            <Text style={styles.t}>O cliente paga pelo app. Com carteira Asaas, você recebe direto, já abatido o custo do sistema (UCs). Sem carteira, a equipe repassa o valor a você, também já abatido.</Text>
            <Text style={styles.t}>PIX (repasse quando não há carteira Asaas): <Text style={styles.b}>{d.pix_key ? `${d.pix_key} (${d.pix_key_type})` : "não cadastrado — peça à equipe"}</Text></Text>
          </View>
          <ProLedger />
          <WhatsAppSync pro />
          <ProSettings kind="lawyer" price={d.price || 0} minPrice={d.min_price || 150} wallet={d.asaas_wallet_id || ""} onSaved={load} />
          {d.items.map((i) => (
            <View key={i.id} style={styles.row} testID={`lawyer-fin-item-${i.id}`}>
              <View style={{ flex: 1 }}>
                <Text style={styles.b}>{i.client}</Text>
                <Text style={styles.small}>{i.label}{i.date ? ` · ${new Date(i.date).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" })}` : ""}</Text>
              </View>
              <Text style={[styles.b, { color: i.group === "recebido" ? colors.success : colors.warning }]}>{brl(i.value)}</Text>
            </View>
          ))}
          {!d.items.length ? <Text style={styles.t} testID="lawyer-fin-empty">Ainda não há valores.</Text> : null}
        </>)}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  tot: { flexGrow: 1, flexBasis: 150, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, gap: 4 },
  v: { fontSize: fontSize.xl, fontWeight: "800" },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 56, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  t: { fontSize: fontSize.base, color: colors.onSurface },
  b: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
});
