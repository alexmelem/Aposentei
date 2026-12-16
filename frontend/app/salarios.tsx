import { useLocalSearchParams, useRouter } from "expo-router";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { colors, fontSize, spacing } from "@/src/theme";
import { SalariosContribuicao } from "@/src/components/SalariosContribuicao";

/** Salários de contribuição do caso (consumidor: meu-caso; escritório, contabilidade e empresa: o caso aberto). */
export default function Salarios() {
  const { caso } = useLocalSearchParams<{ caso?: string }>();
  const router = useRouter();
  const insets = useSafeAreaInsets();
  return (
    <View style={[s.tela, { paddingTop: insets.top }]}>
      <View style={s.topo}>
        <Pressable onPress={() => router.back()} style={s.voltar} accessibilityRole="button" accessibilityLabel="Voltar" testID="salarios-voltar"><Text style={s.voltarT}>←</Text></Pressable>
        <Text style={s.t}>Salários de contribuição</Text>
      </View>
      <ScrollView contentContainerStyle={{ padding: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
        <SalariosContribuicao casoId={caso || "meu-caso"} />
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  tela: { flex: 1, backgroundColor: colors.surfaceSecondary },
  topo: { flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingHorizontal: spacing.md, minHeight: 56, backgroundColor: colors.brandPrimary },
  voltar: { minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" },
  voltarT: { fontSize: fontSize.xl, color: colors.onBrandPrimary, fontWeight: "800" },
  t: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onBrandPrimary },
});
