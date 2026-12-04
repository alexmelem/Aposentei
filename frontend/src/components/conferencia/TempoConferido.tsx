import { useCallback, useState } from "react";
import { StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

/** Conferência integrada à análise de direito: tempo de contribuição conferido no CNIS (Motor, CF-01) comparado ao mínimo de cada regra. */
export function TempoConferido({ testID = "tempo-conferido" }: { testID?: string }) {
  const [t, setT] = useState<any>(null);
  useFocusEffect(useCallback(() => { api<any>("/conferencia/tempo").then((r) => setT(r.tempo)).catch(() => setT(null)); }, []));
  if (!t) return null;
  return (
    <View style={s.card} testID={testID}>
      <Text style={s.h}>Tempo conferido no seu CNIS</Text>
      <Text style={s.big}>{t.anos} anos, {t.meses} meses e {t.dias} dias</Text>
      {t.carencia != null ? <Text style={s.small}>{t.carencia} meses com contribuição (carência)</Text> : null}
      {t.comparacao.map((c: any) => (
        <View key={c.regra} style={s.row}>
          <MaterialCommunityIcons name={c.situacao === "atinge" ? "check-circle" : "progress-clock"} size={22} color={c.situacao === "atinge" ? colors.success : colors.warning} />
          <View style={{ flex: 1 }}><Text style={s.t}>{c.regra}</Text><Text style={s.small}>{c.texto}</Text></View>
        </View>
      ))}
      <Text style={s.carimbo}>{t.carimbo}</Text>
    </View>
  );
}

const s = StyleSheet.create({
  card: { padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  h: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  big: { fontSize: 22, fontWeight: "800", color: colors.onSurface },
  row: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start" },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  carimbo: { fontSize: 12, color: colors.muted },
});
