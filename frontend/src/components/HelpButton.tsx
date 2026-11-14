import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** "Preciso de ajuda": abre o agendamento com a equipe para a etapa informada. */
export function HelpButton({ step, testID, compact }: { step: string; testID?: string; compact?: boolean }) {
  const router = useRouter();
  return (
    <Pressable
      testID={testID || "help-button"}
      onPress={() => router.push({ pathname: "/help", params: { step } })}
      style={({ pressed }) => [styles.btn, compact && styles.compact, { opacity: pressed ? 0.85 : 1 }]}
      accessibilityLabel="Preciso de ajuda"
    >
      <View style={styles.icon}><MaterialCommunityIcons name="lifebuoy" size={compact ? 22 : 28} color={colors.onBrandSecondary} /></View>
      <Text style={[styles.text, compact && { fontSize: fontSize.base }]}>Preciso de ajuda</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  btn: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 60, paddingHorizontal: spacing.md, borderRadius: radius.md, backgroundColor: colors.brandTertiary, borderWidth: 2, borderColor: colors.brandSecondary },
  compact: { minHeight: 48, alignSelf: "flex-start", paddingHorizontal: spacing.sm },
  icon: { width: 36, height: 36, borderRadius: 18, backgroundColor: colors.brandSecondary, alignItems: "center", justifyContent: "center" },
  text: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onBrandTertiary },
});
