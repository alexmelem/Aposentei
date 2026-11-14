import React from "react";
import { View, Text, Pressable, StyleSheet, ActivityIndicator } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";

export function PrimaryButton({ title, onPress, loading, disabled, testID, variant = "primary", icon }: {
  title: string; onPress?: () => void; loading?: boolean; disabled?: boolean; testID?: string;
  variant?: "primary" | "secondary" | "outline" | "danger"; icon?: React.ReactNode;
}) {
  const bg = variant === "primary" ? colors.brandPrimary : variant === "secondary" ? colors.brandSecondary : variant === "danger" ? colors.error : "transparent";
  const fg = variant === "outline" ? colors.brandPrimary : "#FFFFFF";
  const border = variant === "outline" ? { borderWidth: 2, borderColor: colors.brandPrimary } : null;
  return (
    <Pressable
      testID={testID}
      onPress={onPress}
      disabled={disabled || loading}
      style={({ pressed }) => [styles.btn, { backgroundColor: bg, opacity: disabled ? 0.5 : pressed ? 0.85 : 1 }, border]}
    >
      {loading ? <ActivityIndicator color={fg} /> : (
        <View style={styles.row}>
          {icon}
          <Text style={[styles.btnText, { color: fg }]}>{title}</Text>
        </View>
      )}
    </Pressable>
  );
}

const styles = StyleSheet.create({
  btn: {
    minHeight: 64,
    borderRadius: radius.md,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: spacing.lg,
    paddingVertical: spacing.sm,
  },
  row: { flexDirection: "row", alignItems: "center", gap: 10 },
  btnText: { fontSize: fontSize.lg, fontWeight: "700", letterSpacing: -0.2 },
});
