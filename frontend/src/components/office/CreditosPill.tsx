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
  if (!u || !(u.limite || u.extras || u.pacote)) return null;
  const usados = u.usados_total ?? 0;
  const resta = u.restam ?? 0;
  const baixo = resta <= Math.ceil((usados + resta) * 0.2);
  return (
    <Pressable testID="office-creditos" onPress={() => router.push("/adicionais" as any)} accessibilityRole="button" accessibilityLabel={`${usados} créditos usados, ${resta} restantes. Comprar mais`}
      style={[s.pill, baixo && { borderColor: colors.warning, backgroundColor: colors.surfaceSecondary }]}>
      <MaterialCommunityIcons name="lightning-bolt" size={18} color={baixo ? colors.warning : colors.brandPrimary} />
      <Text style={[s.t, baixo && { color: colors.warning }]}>{usados} usados · {resta} restam</Text>
    </Pressable>
  );
}

const s = StyleSheet.create({
  pill: { flexDirection: "row", alignItems: "center", gap: 4, minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: 20, borderWidth: 1, borderColor: colors.brandPrimary, alignSelf: "flex-start" },
  t: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
