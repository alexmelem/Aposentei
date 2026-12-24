import { ScreenHeader } from "@/src/components/ScreenHeader";
import { useCallback, useState } from "react";
import { ActivityIndicator, Pressable, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { MargemIA } from "@/src/components/admin/MargemIA";

const DIAS = [7, 30, 90];

/** Qual IA escreveu cada peça e relatório: usos por modelo, quantas vezes a reserva assumiu e o tempo médio. */
export default function QualidadeIA() {
  const [dias, setDias] = useState(30);
  const [d, setD] = useState<any>(null);
  const load = useCallback(() => {
    setD(null);
    api<any>(`/admin/ia/qualidade?dias=${dias}`).then(setD).catch(() => setD(false));
  }, [dias]);
  useFocusEffect(load);
  return (
    <View style={s.root}>
      <ScreenHeader title="Qualidade da IA" />
      <ScrollView style={{ flex: 1 }} contentContainerStyle={s.body} refreshControl={<RefreshControl refreshing={false} onRefresh={load} />} testID="qualidade-ia">
      <View style={s.card}>
        <Text style={s.h}>Quem escreveu cada documento</Text>
        <Text style={s.p}>Cada peça, relatório e documento guarda a IA que escreveu o texto. “Reserva” indica que a primeira IA falhou e outra assumiu. Use para comparar a qualidade entre os modelos.</Text>
        <View style={s.row}>
          {DIAS.map((n) => (
            <Pressable key={n} testID={`qia-dias-${n}`} onPress={() => setDias(n)} style={[s.chip, dias === n && s.chipOn]} accessibilityRole="button">
              <Text style={[s.p, dias === n && { color: colors.onBrandPrimary }]}>{n} dias</Text>
            </Pressable>
          ))}
        </View>
      </View>
      {d === null ? <ActivityIndicator color={colors.brandPrimary} /> : d === false ? <Text style={s.p}>Não foi possível carregar.</Text> : (<>
        <MargemIA />
        <View style={s.card} testID="qia-modelos">
          <Text style={s.t}>Uso por IA</Text>
          {d.por_modelo.length ? d.por_modelo.map((m: any) => (
            <View key={m.modelo} style={s.line}>
              <Text style={[s.p, { flex: 1, color: colors.onSurface, fontWeight: "700" }]}>{m.nome}{m.chave === "propria" ? " (sua chave)" : " (Emergent)"}</Text>
              <Text style={s.p}>{m.usos} usos · {m.reserva} como reserva · {(m.ms_medio / 1000).toFixed(1)} s</Text>
            </View>
          )) : <Text style={s.p}>Nenhum uso registrado no período.</Text>}
        </View>
        <View style={s.card} testID="qia-finalidades">
          <Text style={s.t}>Por tipo de texto</Text>
          {d.por_finalidade.map((f: any, i: number) => <Text key={i} style={s.p}>• {f.finalidade}: {f.nome} ({f.usos})</Text>)}
        </View>
        <View style={s.card} testID="qia-documentos">
          <Text style={s.t}>Últimas peças e relatórios</Text>
          {d.documentos.length ? d.documentos.map((x: any, i: number) => (
            <View key={i} style={s.doc} testID={`qia-doc-${i}`}>
              <Text style={[s.p, { color: colors.onSurface, fontWeight: "700" }]}>{x.tipo}: {x.titulo}{x.versao ? ` (v${x.versao})` : ""}</Text>
              <Text style={s.p}>Escrito por {x.ia}{x.reserva ? " · reserva" : ""}{x.validada ? " · validado" : ""}{x.em ? ` · ${new Date(x.em).toLocaleString("pt-BR")}` : ""}</Text>
            </View>
          )) : <Text style={s.p}>Nenhum documento no período.</Text>}
        </View>
      </>)}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surfaceSecondary },
  body: { padding: spacing.md, gap: spacing.md, paddingBottom: spacing.xl, width: "100%", maxWidth: "100%", alignSelf: "center" },
  card: { backgroundColor: colors.surface, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, padding: spacing.md, gap: spacing.sm },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  row: { flexDirection: "row", gap: spacing.sm, flexWrap: "wrap" },
  line: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm, paddingVertical: 4, borderBottomWidth: 1, borderBottomColor: colors.border },
  doc: { gap: 2, paddingVertical: 6, borderBottomWidth: 1, borderBottomColor: colors.border },
  chip: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.pill, paddingHorizontal: spacing.md, minHeight: 44, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
});
