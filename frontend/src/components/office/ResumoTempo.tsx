import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { Dica } from "@/src/components/ui/Dica";
import { EtapasCalculo } from "./EtapasCalculo";

const brl = (v?: number | null) => (v || v === 0 ? v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" }) : "—");

/** Topo do Tempo de contribuição: regra indicada, pendências e prévia da RMI (ou convite para lançar os rendimentos). */
export function ResumoTempo({ casoId, versao = 0, onAbrirMedia }: { casoId: string; versao?: number | string; onAbrirMedia?: () => void }) {
  const [p, setP] = useState<any>(null);
  useFocusEffect(useCallback(() => { api<any>(`/casos/${encodeURIComponent(casoId)}/painel`).then(setP).catch(() => setP(false)); }, [casoId, versao]));
  if (p === null) return <ActivityIndicator color={colors.brandPrimary} />;
  if (!p) return null;
  const temSal = !!p.salarios?.competencias;
  return (
    <View style={s.card} testID="tempo-resumo">
      <EtapasCalculo tempoOk={!!p.tempo_ok} mediaOk={!!p.media_ok} atual="tempo" onIr={onAbrirMedia} />
      <View style={s.row}><MaterialCommunityIcons name="star-circle-outline" size={22} color={colors.brandPrimary} /><Text style={s.h}>{p.pensao?.ativo ? "Pensão por morte (instituidor)" : "Regra indicada"}</Text></View>
      <Dica t="Tempo de contribuição e média são calculados pelo motor do app: não gastam crédito." termos={["RMI", "DER", "DIB"]} testID="tempo-resumo-gl" />
      <Text style={s.v} testID="tempo-regra">{p.melhor ? p.melhor.regra : "Nenhuma regra cumprida ainda"}</Text>
      <Text style={s.p}>{p.melhor ? `Quando pedir: ${p.quando}` : "Veja abaixo o que falta em cada regra."}</Text>
      {temSal ? (
        <View style={s.rmi} testID="tempo-rmi">
          <Text style={s.lab}>Prévia da RMI</Text>
          <Text style={s.v}>{p.melhor ? brl(p.melhor.valor) : p.primeira ? brl(p.primeira.valor) : "—"}</Text>
          {!p.melhor && p.primeira ? <Text style={s.p} testID="tempo-rmi-projecao">Projeção: primeira regra cumprida a partir de {p.primeira.data || p.primeira.mes || p.primeira.competencia || "data futura"}.</Text> : null}
          <Text style={s.p}>Média: {brl(p.salarios.media)} · {p.salarios.competencias} salários. Confirme os valores na aba “Média e rendimentos”.</Text>
        </View>
      ) : (
        <Pressable onPress={onAbrirMedia} style={s.sug} testID="tempo-sugere-rendimentos" accessibilityRole="button">
          <MaterialCommunityIcons name="cash-plus" size={22} color={colors.brandPrimary} />
          <Text style={[s.p, { flex: 1, color: colors.onSurface }]}>Adicione os rendimentos (salários) para calcular a RMI.</Text>
          <Text style={s.link}>Adicionar ›</Text>
        </Pressable>
      )}
      {p.pendencias?.length ? (
        <View style={{ gap: 4 }} testID="tempo-pendencias">
          <Text style={s.lab}>Pendências</Text>
          {p.pendencias.map((x: string) => <View key={x} style={s.row}><MaterialCommunityIcons name="alert-circle-outline" size={18} color={colors.warning} /><Text style={[s.p, { flex: 1 }]}>{x}</Text></View>)}
        </View>
      ) : <Text style={[s.p, { color: colors.success }]}>Sem pendências.</Text>}
    </View>
  );
}

const s = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surfaceSecondary },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  v: { fontSize: fontSize.xl, fontWeight: "800", color: colors.brandPrimary },
  lab: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  rmi: { gap: 2, padding: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surface },
  sug: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48, padding: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  link: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
});
