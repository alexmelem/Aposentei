import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter, useSegments } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Item = { key: string; title: string; done: boolean; text: string; route: string };
type Checklist = { benefit_name: string; items: Item[]; total: number; done: number; pending: number; ready: boolean };

/** "Meu pedido": o que falta fazer (um item por vez, em destaque) e o que já foi entregue. */
export default function ChecklistScreen() {
  const segs = useSegments();
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [data, setData] = useState<Checklist | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState(false);

  const load = useCallback(async () => {
    setLoading(true); setErr(false);
    try { setData(await api<Checklist>("/checklist")); } catch { setErr(true); } finally { setLoading(false); }
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const todo = (data?.items || []).filter((i) => !i.done);
  const done = (data?.items || []).filter((i) => i.done);

  return (
    <View style={styles.root} testID="checklist-screen">
      <ScreenHeader title="Meu pedido" noBack={segs[0] === "(tabs)"} />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}
        refreshControl={<RefreshControl refreshing={loading && !!data} onRefresh={load} tintColor={colors.brandPrimary} />}>
        {!data && loading ? <ActivityIndicator size="large" color={colors.brandPrimary} style={{ marginTop: spacing.xl }} /> : null}
        {err ? <Text style={styles.err} testID="checklist-error">Não foi possível carregar. Puxe a tela para baixo para tentar de novo.</Text> : null}

        {data ? (
          <>
            <View style={styles.summary} testID="checklist-summary">
              {data.benefit_name ? <Text style={styles.benefit}>{data.benefit_name}</Text> : null}
              <Text style={styles.count} testID="checklist-count">{data.done} de {data.total} prontos</Text>
              <View style={styles.bar}><View style={[styles.barFill, { width: `${data.total ? Math.round((data.done / data.total) * 100) : 0}%` }]} /></View>
            </View>

            {data.ready ? (
              <View style={styles.ready} testID="checklist-ready">
                <MaterialCommunityIcons name="check-decagram" size={40} color={colors.success} />
                <Text style={styles.readyT}>Tudo entregue! Agora siga com o guia grátis, o pedido automatizado ou o seu advogado cadastrado. Avisaremos aqui no app.</Text>
              </View>
            ) : null}

            {todo.length > 0 ? <Text style={styles.section}>Falta fazer ({todo.length})</Text> : null}
            {todo.map((i, n) => (
              <Pressable key={i.key} testID={`checklist-todo-${i.key}`} onPress={() => router.push(i.route as any)} style={[styles.todo, n === 0 && styles.todoFirst]} accessibilityRole="button">
                <View style={styles.num}><Text style={styles.numT}>{n + 1}</Text></View>
                <View style={{ flex: 1 }}>
                  <Text style={styles.title}>{i.title}</Text>
                  <Text style={styles.text}>{i.text}</Text>
                  <Text style={styles.go}>{n === 0 ? "Toque para fazer agora" : "Toque para fazer"}</Text>
                </View>
                <MaterialCommunityIcons name="chevron-right" size={30} color={colors.warning} />
              </Pressable>
            ))}

            {done.length > 0 ? <Text style={styles.section}>Já entregue ({done.length})</Text> : null}
            {done.map((i) => (
              <Pressable key={i.key} testID={`checklist-done-${i.key}`} onPress={() => router.push(i.route as any)} style={styles.done} accessibilityRole="button">
                <MaterialCommunityIcons name="check-circle" size={30} color={colors.success} />
                <Text style={styles.doneT}>{i.title}</Text>
              </Pressable>
            ))}
          </>
        ) : null}
        <Pressable testID="checklist-levar-advogado" onPress={() => router.push("/levar-advogado" as any)} style={styles.done} accessibilityRole="button">
          <MaterialCommunityIcons name="scale-balance" size={30} color={colors.brandPrimary} />
          <Text style={styles.doneT}>Levar meu caso a um advogado</Text>
        </Pressable>
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  summary: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  benefit: { fontSize: fontSize.base, color: colors.muted, fontWeight: "600" },
  count: { fontSize: fontSize.xl, fontWeight: "900", color: colors.onSurface },
  bar: { height: 12, borderRadius: 6, backgroundColor: colors.border, overflow: "hidden" },
  barFill: { height: 12, borderRadius: 6, backgroundColor: colors.success },
  ready: { flexDirection: "row", gap: spacing.md, alignItems: "center", padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.success },
  readyT: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26, fontWeight: "600" },
  section: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, marginTop: spacing.sm },
  todo: { flexDirection: "row", gap: spacing.md, alignItems: "center", padding: spacing.md, minHeight: 88, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning, backgroundColor: colors.surface },
  todoFirst: { backgroundColor: colors.brandTertiary },
  num: { width: 40, height: 40, borderRadius: 20, backgroundColor: colors.warning, alignItems: "center", justifyContent: "center" },
  numT: { color: colors.surface, fontWeight: "900", fontSize: fontSize.lg },
  title: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  text: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24, marginTop: 2 },
  go: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary, marginTop: 4 },
  done: { flexDirection: "row", gap: spacing.md, alignItems: "center", minHeight: 56, paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  doneT: { flex: 1, fontSize: fontSize.base, color: colors.onSurface, fontWeight: "600" },
  err: { color: colors.error, fontSize: fontSize.base, fontWeight: "700" },
});
