import { Pressable, StyleSheet, Text, View } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** Balão: indica os advogados e médicos cadastrados e o contato com o chatbot da equipe. */
export function ProBubble({ testID = "pro-bubble" }: { testID?: string }) {
  const router = useRouter();
  return (
    <Pressable testID={testID} onPress={() => router.push("/profissionais" as any)} accessibilityRole="button"
      style={({ pressed }) => [styles.bubble, pressed && { opacity: 0.85 }]}>
      <View style={styles.icon}><MaterialCommunityIcons name="account-tie-voice" size={28} color={colors.brandPrimary} /></View>
      <View style={{ flex: 1, gap: 2 }}>
        <Text style={styles.t}>Precisa de advogado ou médico?</Text>
        <Text style={styles.s}>Veja os profissionais cadastrados, peça contato no mural e contrate direto com eles.</Text>
      </View>
      <MaterialCommunityIcons name="chevron-right" size={28} color={colors.muted} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  bubble: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, minHeight: 80, borderRadius: 20, borderBottomLeftRadius: radius.sm, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  icon: { width: 48, height: 48, borderRadius: 24, backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center" },
  t: { fontSize: fontSize.base, fontWeight: "900", color: colors.onSurface },
  s: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
});
