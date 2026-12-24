import { ScreenHeader } from "@/src/components/ScreenHeader";
import { useLocalSearchParams } from "expo-router";
import { ScrollView, StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { colors, spacing } from "@/src/theme";
import { PlanejamentoPrevidenciario } from "@/src/components/PlanejamentoPrevidenciario";

/** Planejamento previdenciário do caso (consumidor: meu-caso; escritório: o caso aberto). */
export default function Planejamento() {
  const { caso } = useLocalSearchParams<{ caso?: string }>();
  const insets = useSafeAreaInsets();
  return (
    <View style={s.tela}>
      <ScreenHeader title="Planejamento previdenciário" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, paddingBottom: insets.bottom + spacing.xl, width: "100%", maxWidth: "100%", alignSelf: "center" }} keyboardShouldPersistTaps="handled">
        <PlanejamentoPrevidenciario casoId={caso || "meu-caso"} />
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({ tela: { flex: 1, backgroundColor: colors.surfaceSecondary } });
