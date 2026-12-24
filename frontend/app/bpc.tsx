import { ScreenHeader } from "@/src/components/ScreenHeader";
import { useLocalSearchParams } from "expo-router";
import { ScrollView, StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { colors, spacing } from "@/src/theme";
import { BpcCaso } from "@/src/components/BpcCaso";

/** BPC/LOAS do caso: condições sociais (consumidor: meu-caso; escritório: o caso aberto). */
export default function Bpc() {
  const { caso } = useLocalSearchParams<{ caso?: string }>();
  const insets = useSafeAreaInsets();
  return (
    <View style={s.tela}>
      <ScreenHeader title="BPC/LOAS" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, paddingBottom: insets.bottom + spacing.xl, width: "100%", maxWidth: "100%", alignSelf: "center" }} keyboardShouldPersistTaps="handled">
        <BpcCaso casoId={caso || "meu-caso"} />
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({ tela: { flex: 1, backgroundColor: colors.surfaceSecondary } });
