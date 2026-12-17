import { Pressable, StyleSheet, Text, View } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";

/** Liga Tempo de contribuição e Média e rendimentos: uma muda a outra e o resultado só é final com as duas preenchidas. */
export function EtapasCalculo({ tempoOk, mediaOk, atual, onIr }: { tempoOk: boolean; mediaOk: boolean; atual: "tempo" | "media"; onIr?: () => void }) {
  const fim = tempoOk && mediaOk;
  const passo = (n: number, t: string, ok: boolean, on: boolean) => (
    <View style={[s.passo, on && s.on]}>
      <MaterialCommunityIcons name={ok ? "check-circle" : "circle-outline"} size={18} color={ok ? colors.success : colors.warning} />
      <Text style={[s.t, on && { color: colors.brandPrimary }]} numberOfLines={1}>{n}. {t}</Text>
    </View>
  );
  return (
    <View style={[s.wrap, fim ? s.ok : s.pend]} testID="etapas-calculo">
      <View style={s.linha}>
        {passo(1, "Tempo", tempoOk, atual === "tempo")}
        <MaterialCommunityIcons name="swap-horizontal" size={18} color={colors.muted} />
        {passo(2, "Média", mediaOk, atual === "media")}
        <MaterialCommunityIcons name="arrow-right" size={18} color={colors.muted} />
        <View style={s.passo}><MaterialCommunityIcons name={fim ? "flag-checkered" : "timer-sand"} size={18} color={fim ? colors.success : colors.muted} /><Text style={s.t}>Resultado</Text></View>
      </View>
      <Text style={s.p} testID="etapas-calculo-txt">
        {fim ? "Resultado final: Tempo e Média preenchidos. Mudou um, o outro se atualiza sozinho."
          : `Resultado parcial: falta preencher ${!tempoOk && !mediaOk ? "o Tempo e a Média" : !tempoOk ? "o Tempo (nascimento, sexo e vínculos)" : "a Média (salários)"}. As regras dependem do Tempo e o valor (RMI) depende da Média.`}
      </Text>
      {onIr ? (
        <Pressable onPress={onIr} style={s.bt} testID="etapas-calculo-ir" accessibilityRole="button">
          <Text style={s.btT}>{atual === "tempo" ? "Ir para Média e rendimentos ›" : "Ir para Tempo de contribuição ›"}</Text>
        </Pressable>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  wrap: { gap: 4, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1 },
  ok: { borderColor: colors.success, backgroundColor: colors.surface },
  pend: { borderColor: colors.warning, backgroundColor: colors.warningContainer },
  linha: { flexDirection: "row", alignItems: "center", flexWrap: "wrap", gap: spacing.xs },
  passo: { flexDirection: "row", alignItems: "center", gap: 4, paddingHorizontal: spacing.xs, paddingVertical: 2, borderRadius: radius.sm },
  on: { backgroundColor: colors.brandTertiary },
  t: { fontSize: 13, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: 13, color: colors.onSurface, lineHeight: 18 },
  bt: { minHeight: 44, justifyContent: "center", alignSelf: "flex-start" },
  btT: { fontSize: 13, fontWeight: "800", color: colors.brandPrimary },
});
