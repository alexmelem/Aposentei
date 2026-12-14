import { ReactNode, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** Orientação recolhível: começa fechada (só o título e um resumo curto) e abre com um toque. */
export function Recolhivel({ titulo, resumo, children, testID, cor = colors.border, inicial = false }:
  { titulo: string; resumo?: string; children: ReactNode; testID: string; cor?: string; inicial?: boolean }) {
  const [aberto, setAberto] = useState(inicial);
  return (
    <View style={[s.box, { borderColor: cor }]} testID={testID}>
      <Pressable testID={`${testID}-toggle`} onPress={() => setAberto(!aberto)} style={s.head} accessibilityRole="button" accessibilityState={{ expanded: aberto }} aria-expanded={aberto}
        accessibilityLabel={`${titulo}. ${aberto ? "Toque para recolher" : "Toque para abrir"}`}>
        <View style={{ flex: 1, gap: 2 }}>
          <Text style={s.t}>{titulo}</Text>
          {resumo ? <Text style={s.r}>{resumo}</Text> : null}
        </View>
        <MaterialCommunityIcons name={aberto ? "chevron-up" : "chevron-down"} size={26} color={colors.muted} />
      </Pressable>
      {aberto ? <View style={s.body} testID={`${testID}-conteudo`}>{children}</View> : null}
    </View>
  );
}

const s = StyleSheet.create({
  box: { borderWidth: 1, borderRadius: radius.md, backgroundColor: colors.surface, overflow: "hidden" },
  head: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 52, paddingHorizontal: spacing.md, paddingVertical: spacing.sm },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  r: { fontSize: 14, lineHeight: 20, color: colors.muted },
  body: { gap: spacing.sm, paddingHorizontal: spacing.md, paddingBottom: spacing.md },
});
