import { ReactNode, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** Balão de texto recolhível: começa fechado com o título (e uma prévia curta); um toque abre o texto inteiro. */
export function Balao({ titulo, texto, children, icone = "information-outline", testID, previa = true }:
  { titulo: string; texto?: string; children?: ReactNode; icone?: string; testID: string; previa?: boolean }) {
  const [aberto, setAberto] = useState(false);
  const curto = texto && previa ? (texto.length > 90 ? `${texto.slice(0, 90).replace(/\s+\S*$/, "")}…` : texto) : "";
  return (
    <View style={s.wrap} testID={testID}>
      <Pressable onPress={() => setAberto(!aberto)} style={s.balao} accessibilityRole="button" accessibilityState={{ expanded: aberto }} aria-expanded={aberto}
        accessibilityLabel={`${titulo}. ${aberto ? "Toque para recolher" : "Toque para ler"}`} testID={`${testID}-toggle`}>
        <View style={s.cab}>
          <MaterialCommunityIcons name={icone as any} size={20} color={colors.brandPrimary} />
          <Text style={s.t}>{titulo}</Text>
          <MaterialCommunityIcons name={aberto ? "chevron-up" : "chevron-down"} size={22} color={colors.muted} />
        </View>
        {aberto ? (
          <View style={{ gap: spacing.xs }} testID={`${testID}-conteudo`}>
            {texto ? <Text style={s.p} selectable>{texto}</Text> : null}
            {children}
          </View>
        ) : curto ? <Text style={s.prev} numberOfLines={2}>{curto}</Text> : null}
      </Pressable>
      <View style={s.ponta} />
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { paddingBottom: 8 },
  balao: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.lg, borderBottomLeftRadius: 4, backgroundColor: colors.reportBg, borderWidth: 1, borderColor: colors.border, minHeight: 48 },
  cab: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  t: { flex: 1, fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: 16, lineHeight: 24, color: colors.onSurface },
  prev: { fontSize: 15, lineHeight: 21, color: colors.muted },
  ponta: { position: "absolute", left: 14, bottom: 1, width: 14, height: 14, backgroundColor: colors.reportBg, borderLeftWidth: 1, borderBottomWidth: 1, borderColor: colors.border, transform: [{ rotate: "-45deg" }] },
});
