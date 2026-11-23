import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useLocalSearchParams } from "expo-router";
import Ppp from "./ppp";
import Cnis from "../cnis";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** Aba "PPP e CNIS": as duas análises na mesma aba, com um seletor no topo. */
export default function AnalisesTab() {
  const insets = useSafeAreaInsets();
  const { tab } = useLocalSearchParams<{ tab?: string }>();
  const [sel, setSel] = useState<"ppp" | "cnis">(tab === "cnis" ? "cnis" : "ppp");
  return (
    <View style={[styles.root, { paddingTop: insets.top + spacing.sm }]} testID="analises-tab">
      <Text style={styles.title}>Análise do PPP e do CNIS</Text>
      <View style={styles.seg} accessibilityRole="tablist">
        {([["ppp", "Análise PPP"], ["cnis", "Análise CNIS"]] as const).map(([k, l]) => (
          <Pressable key={k} testID={`analises-seg-${k}`} onPress={() => setSel(k)} style={[styles.segBtn, sel === k && styles.segOn]}
            accessibilityRole="tab" accessibilityState={{ selected: sel === k }}>
            <Text style={[styles.segT, sel === k && styles.segTOn]}>{l}</Text>
          </Pressable>
        ))}
      </View>
      <View style={{ flex: 1 }}>{sel === "ppp" ? <Ppp embedded /> : <Cnis embedded />}</View>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  title: { fontSize: fontSize.xl, fontWeight: "800", color: colors.onSurface, paddingHorizontal: spacing.md, marginBottom: spacing.sm },
  seg: { flexDirection: "row", marginHorizontal: spacing.md, padding: 4, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: 4 },
  segBtn: { flex: 1, minHeight: 48, alignItems: "center", justifyContent: "center", borderRadius: radius.sm },
  segOn: { backgroundColor: colors.brandPrimary },
  segT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  segTOn: { color: colors.onBrandPrimary },
});
