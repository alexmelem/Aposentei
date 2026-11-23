import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Item = { key: string; name: string; ok: boolean; detail: string };
type Health = { items: Item[]; ok: boolean; checked_at: string };

/** Quadro verde/vermelho com o estado de cada integração, testado ao vivo. */
export function IntegrationHealth() {
  const [h, setH] = useState<Health | null>(null);
  const [loading, setLoading] = useState(false);
  const [err, setErr] = useState(false);
  const load = useCallback(async () => {
    setLoading(true); setErr(false);
    try { setH(await api<Health>("/admin/integrations/health")); } catch { setErr(true); } finally { setLoading(false); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const bad = h ? h.items.filter((i) => !i.ok).length : 0;
  return (
    <View style={styles.box} testID="integration-health">
      <View style={styles.head}>
        <Text style={styles.h}>Estado das integrações</Text>
        <Pressable onPress={load} disabled={loading} style={styles.refresh} accessibilityRole="button" testID="integration-health-refresh">
          {loading ? <ActivityIndicator color={colors.brandPrimary} /> : <MaterialCommunityIcons name="refresh" size={24} color={colors.brandPrimary} />}
          <Text style={styles.refreshT}>Testar de novo</Text>
        </Pressable>
      </View>
      {err ? <Text style={[styles.d, { color: colors.error }]}>Não foi possível testar agora. Tente de novo.</Text> : null}
      {h ? (
        <Text style={[styles.sum, { color: bad ? colors.error : colors.success }]} testID="integration-health-summary">
          {bad ? `${bad} integração(ões) precisa(m) de atenção` : "Todas as integrações estão funcionando"}
        </Text>
      ) : !err ? <ActivityIndicator color={colors.brandPrimary} /> : null}
      <View style={styles.grid}>
        {h?.items.map((i) => (
          <View key={i.key} style={[styles.card, { borderColor: i.ok ? colors.success : colors.error }]} testID={`integration-${i.key}`}>
            <MaterialCommunityIcons name={i.ok ? "check-circle" : "alert-circle"} size={28} color={i.ok ? colors.success : colors.error} />
            <View style={{ flex: 1 }}>
              <Text style={styles.n}>{i.name}</Text>
              <Text style={[styles.st, { color: i.ok ? colors.success : colors.error }]}>{i.ok ? "Funcionando" : "Precisa de atenção"}</Text>
              <Text style={styles.d}>{i.detail}</Text>
            </View>
          </View>
        ))}
      </View>
    </View>
  );
}

const styles = StyleSheet.create({
  box: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, backgroundColor: colors.surface },
  head: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", gap: spacing.sm, flexWrap: "wrap" },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  refresh: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44, paddingHorizontal: spacing.sm },
  refreshT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  sum: { fontSize: fontSize.base, fontWeight: "800" },
  grid: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  card: { flexGrow: 1, flexBasis: 300, flexDirection: "row", gap: spacing.sm, padding: spacing.sm, borderRadius: radius.md, borderWidth: 2, backgroundColor: colors.surfaceSecondary },
  n: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  st: { fontSize: fontSize.sm, fontWeight: "800" },
  d: { fontSize: fontSize.sm, color: colors.onSurface, lineHeight: 20 },
});
