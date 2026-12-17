import { ScreenHeader } from "@/src/components/ScreenHeader";
import { useLocalSearchParams } from "expo-router";
import { ScrollView, StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { colors, spacing } from "@/src/theme";
import { SalariosContribuicao } from "@/src/components/SalariosContribuicao";

/** Salários de contribuição do caso (consumidor: meu-caso; escritório, contabilidade e empresa: o caso aberto). */
export default function Salarios() {
  const { caso } = useLocalSearchParams<{ caso?: string }>();
  const insets = useSafeAreaInsets();
  return (
    <View style={s.tela}>
      <ScreenHeader title="Salários de contribuição" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, paddingBottom: insets.bottom + spacing.xl }} keyboardShouldPersistTaps="handled">
        <SalariosContribuicao casoId={caso || "meu-caso"} />
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  tela: { flex: 1, backgroundColor: colors.surfaceSecondary },
});
