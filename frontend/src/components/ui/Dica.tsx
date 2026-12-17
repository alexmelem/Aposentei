import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** Orientação de apoio recolhida: só aparece quando a pessoa toca na lâmpada. */
export function Dica({ t, testID }: { t: string; testID?: string }) {
  const [on, setOn] = useState(false);
  return (
    <View style={{ gap: 4, flexShrink: 1, maxWidth: "100%" }}>
      <Pressable onPress={() => setOn(!on)} style={s.btn} accessibilityRole="button" accessibilityLabel="Ver orientação" accessibilityState={{ expanded: on }} testID={testID}>
        <MaterialCommunityIcons name={on ? "lightbulb-on" : "lightbulb-on-outline"} size={20} color={colors.warning} />
        <Text style={s.btnT}>{on ? "Ocultar orientação" : "Orientação"}</Text>
      </Pressable>
      {on ? <Text style={s.t}>{t}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  btn: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44, alignSelf: "flex-start" },
  btnT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  t: { fontSize: fontSize.sm, lineHeight: 20, color: colors.onSurface, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
});
