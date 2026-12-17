import { useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { termosTexto } from "@/src/utils/glossario";

/** Orientação de apoio recolhida: só aparece quando a pessoa toca na lâmpada. Com `termos`, explica também os nomes técnicos (RMI, DIB, DII...). */
export function Dica({ t = "", termos, testID }: { t?: string; termos?: string[]; testID?: string }) {
  const [on, setOn] = useState(false);
  const gl = termos?.length ? termosTexto(termos) : "";
  const rot = !t && termos?.length ? `O que é ${termos.slice(0, 3).join(", ")}${termos.length > 3 ? "..." : ""}?` : "Orientação";
  return (
    <View style={{ gap: 4, flexShrink: 1, maxWidth: "100%" }}>
      <Pressable onPress={() => setOn(!on)} style={s.btn} accessibilityRole="button" accessibilityLabel={rot} accessibilityState={{ expanded: on }} testID={testID}>
        <MaterialCommunityIcons name={on ? "lightbulb-on" : "lightbulb-on-outline"} size={18} color={colors.warning} />
        <Text style={s.btnT}>{on ? "Ocultar" : rot}</Text>
      </Pressable>
      {on && t ? <Text style={s.t}>{t}</Text> : null}
      {on && gl ? <Text style={[s.t, s.gl]} testID={testID ? `${testID}-glossario` : undefined}>{gl}</Text> : null}
    </View>
  );
}

const s = StyleSheet.create({
  btn: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44, alignSelf: "flex-start" },
  btnT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  t: { fontSize: fontSize.sm, lineHeight: 20, color: colors.onSurface, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  gl: { borderLeftWidth: 3, borderLeftColor: colors.warning },
});
