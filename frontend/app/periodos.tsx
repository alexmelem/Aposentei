import { useLocalSearchParams, useRouter } from "expo-router";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { colors, fontSize, spacing } from "@/src/theme";
import { PeriodosContribuicao } from "@/src/components/PeriodosContribuicao";

/** Tempo de contribuição do caso (consumidor: meu-caso; escritório, contabilidade e empresa: o caso aberto). */
export default function Periodos() {
  const { caso } = useLocalSearchParams<{ caso?: string }>();
  const router = useRouter();
  const insets = useSafeAreaInsets();
  return (
    <View style={[s.tela, { paddingTop: insets.top }]}>
      <View style={s.topo}>
        <Pressable onPress={() => router.back()} style={s.voltar} accessibilityRole="button" accessibilityLabel="Voltar" testID="periodos-voltar"><Text style={s.voltarT}>←</Text></Pressable>
        <Text style={s.t}>Tempo de contribuição</Text>
      </View>
      <ScrollView contentContainerStyle={{ padding: spacing.md, paddingBottom: insets.bottom + spacing.xl }}>
        <PeriodosContribuicao casoId={caso || "meu-caso"} />
        <Pressable onPress={() => router.push({ pathname: "/salarios", params: { caso: caso || "meu-caso" } } as never)} style={s.ir} accessibilityRole="button" testID="periodos-ir-salarios">
          <Text style={s.irT}>Salários de contribuição: mês a mês e em lote →</Text>
        </Pressable>
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  tela: { flex: 1, backgroundColor: colors.surfaceSecondary },
  topo: { flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingHorizontal: spacing.md, minHeight: 56, backgroundColor: colors.brandPrimary },
  voltar: { minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" },
  voltarT: { fontSize: fontSize.xl, color: colors.onBrandPrimary, fontWeight: "800" },
  ir: { minHeight: 48, justifyContent: "center", marginTop: spacing.md, paddingHorizontal: spacing.md, borderRadius: 12, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  irT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onBrandPrimary },
});
