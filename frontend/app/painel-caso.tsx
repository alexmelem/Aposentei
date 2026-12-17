import { ScreenHeader } from "@/src/components/ScreenHeader";
import { ScrollView, View } from "react-native";
import { useLocalSearchParams } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { colors, spacing } from "@/src/theme";
import { PainelCasoConteudo } from "@/src/components/PainelCaso";

/** Painel do caso (tela própria; dentro da trilha o mesmo conteúdo aparece como etapa). */
export default function PainelCaso() {
  const { caso } = useLocalSearchParams<{ caso?: string }>();
  const insets = useSafeAreaInsets();
  return (
    <View style={{ flex: 1, backgroundColor: colors.surfaceSecondary }}>
      <ScreenHeader title="Painel do caso" />
      <ScrollView contentContainerStyle={{ paddingBottom: insets.bottom + spacing.xl }}>
        <PainelCasoConteudo casoId={caso || "meu-caso"} />
      </ScrollView>
    </View>
  );
}
