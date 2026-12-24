import { ScrollView, StyleSheet, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { CalibracaoPanel } from "@/src/components/admin/CalibracaoPanel";
import { colors, spacing } from "@/src/theme";

/** Equipe de apoio: calibração da leitura de documentos (CNIS e PPP). */
export default function CalibracaoAdmin() {
  const insets = useSafeAreaInsets();
  return (
    <View style={s.root} testID="admin-calibracao">
      <ScreenHeader title="Calibrar leitura de documento" />
      <ScrollView contentContainerStyle={[s.scroll, { paddingBottom: insets.bottom + spacing.xl }]} keyboardShouldPersistTaps="handled">
        <CalibracaoPanel />
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.md, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center" },
});
