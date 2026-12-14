import React from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** Botão de ação principal (salvar, lançar, aplicar, anexar, enviar…): sempre centralizado, largo e em destaque. */
export function BotaoAcao({ title, onPress, disabled, loading, testID, icon = "check", perigo }: {
  title: string; onPress?: () => void; disabled?: boolean; loading?: boolean; testID?: string; icon?: string; perigo?: boolean;
}) {
  const bg = perigo ? colors.error : colors.brandPrimary;
  const off = disabled || loading;
  return (
    <View style={s.wrap}>
      <Pressable testID={testID} onPress={onPress} disabled={off} accessibilityRole="button" accessibilityState={{ disabled: !!off }}
        style={({ pressed }) => [s.btn, { backgroundColor: bg, opacity: disabled ? 0.45 : pressed ? 0.85 : 1 }]}>
        {loading ? <ActivityIndicator color={colors.onBrandPrimary} /> : (<>
          <MaterialCommunityIcons name={icon as any} size={22} color={colors.onBrandPrimary} />
          <Text style={s.t}>{title}</Text>
        </>)}
      </Pressable>
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { width: "100%", alignItems: "center", marginTop: spacing.xs },
  btn: { width: "100%", maxWidth: 420, minHeight: 56, flexDirection: "row", alignItems: "center", justifyContent: "center", gap: spacing.sm,
    paddingHorizontal: spacing.lg, borderRadius: radius.md, elevation: 2, shadowColor: "#000", shadowOpacity: 0.12, shadowRadius: 6, shadowOffset: { width: 0, height: 2 } },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary, textAlign: "center" },
});
