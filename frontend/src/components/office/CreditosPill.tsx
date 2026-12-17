import { useCallback, useState } from "react";
import { Pressable, StyleSheet, Text } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Créditos restantes sempre à vista no topo do escritório; toque abre Adicionais. */
export function CreditosPill() {
  const router = useRouter();
  const [u, setU] = useState<any>(null);
  useFocusEffect(useCallback(() => { api<any>("/office/uso").then(setU).catch(() => setU(null)); }, []));
  if (!u || !u.limite) return null;
  const resta = Math.max(0, (u.limite || 0) + (u.extras || 0) - (u.usados || 0));
  const baixo = resta <= Math.ceil((u.limite || 0) * 0.2);
  return (
    <Pressable testID="office-creditos" onPress={() => router.push("/adicionais" as any)} accessibilityRole="button" accessibilityLabel={`${resta} créditos restantes. Comprar mais`}
      style={[s.pill, baixo && { borderColor: colors.warning, backgroundColor: colors.surfaceSecondary }]}>
      <MaterialCommunityIcons name="lightning-bolt" size={18} color={baixo ? colors.warning : colors.brandPrimary} />
      <Text style={[s.t, baixo && { color: colors.warning }]}>{resta} créditos restantes</Text>
    </Pressable>
  );
}

const s = StyleSheet.create({
  pill: { flexDirection: "row", alignItems: "center", gap: 4, minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: 20, borderWidth: 1, borderColor: colors.brandPrimary, alignSelf: "flex-start" },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
