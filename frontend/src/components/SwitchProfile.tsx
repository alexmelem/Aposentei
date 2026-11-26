import { Pressable, StyleSheet, Text } from "react-native";
import { useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { useAuth } from "@/src/utils/auth";

/** Botão "Trocar perfil": só aparece para contas da equipe, de médico ou de advogado. */
export function SwitchProfile({ testID = "switch-profile" }: { testID?: string }) {
  const { user } = useAuth();
  const router = useRouter();
  const real = user?.real_role || user?.role;
  if (!user || !["admin", "doctor", "lawyer"].includes(real || "")) return null;
  return (
    <Pressable testID={testID} onPress={() => router.push("/choose-profile" as any)} style={styles.b} accessibilityRole="button" accessibilityLabel="Trocar perfil">
      <MaterialCommunityIcons name="account-switch" size={20} color={colors.brandPrimary} />
      <Text style={styles.t}>Trocar perfil</Text>
    </Pressable>
  );
}

const styles = StyleSheet.create({
  b: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.pill, alignSelf: "flex-start" },
  t: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
});
