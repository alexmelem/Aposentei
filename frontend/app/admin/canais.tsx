import { useCallback, useState } from "react";
import { Blocos } from "@/src/components/ui/Blocos";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions } from "react-native";
import { useFocusEffect } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (v: number) => `R$ ${v.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const PERIODOS: [number, string][] = [[7, "7 dias"], [30, "30 dias"], [90, "90 dias"], [365, "1 ano"]];
const ICONE: Record<string, string> = { site: "🌐", web: "💻", android: "🤖", ios: "📱", "": "•" };

/** Equipe: num só painel, os cadastros e pagamentos vindos do site, do app no navegador, do Android e do iPhone. */
export default function Canais() {
  const insets = useSafeAreaInsets();
  const { width } = useWindowDimensions();
  const [dias, setDias] = useState(30);
  const [d, setD] = useState<any>(null);
  const [err, setErr] = useState(false);
  useFocusEffect(useCallback(() => {
    setD(null); setErr(false);
    api<any>(`/admin/canais?dias=${dias}`).then(setD).catch(() => setErr(true));
  }, [dias]));
  const largo = width >= 900;
  return (
    <View style={s.root}>
      <ScreenHeader title="Canais: cadastros e pagamentos" />
      <ScrollView contentContainerStyle={[s.scroll, { paddingBottom: insets.bottom + spacing.xl }]}><Blocos>
        <View style={s.row} accessibilityRole="radiogroup">
          {PERIODOS.map(([n, t]) => (
            <Pressable key={n} testID={`canais-dias-${n}`} onPress={() => setDias(n)} style={[s.chip, dias === n && s.chipOn]} accessibilityRole="radio" accessibilityState={{ selected: dias === n }}>
              <Text style={[s.chipT, dias === n && { color: colors.onBrandPrimary }]}>{t}</Text>
            </Pressable>
          ))}
        </View>
        {err ? <Text style={s.err} testID="canais-erro">Não foi possível carregar o painel agora.</Text> : !d ? <ActivityIndicator color={colors.brandPrimary} /> : (<>
          <View style={s.card} testID="canais-total">
            <Text style={s.cap}>Total no período</Text>
            <Text style={s.h}>{d.total.cadastros} cadastros · {d.total.pagamentos} pagamentos · {brl(d.total.valor)}</Text>
          </View>
          <View style={[s.grid, largo && { flexDirection: "row", flexWrap: "wrap" }]}>
            {d.canais.map((c: any) => (
              <View key={c.canal || "sem"} style={[s.card, largo && { width: "48%" }]} testID={`canais-${c.canal || "sem"}`}>
                <Text style={s.t}>{ICONE[c.canal] || "•"} {c.nome}</Text>
                <Text style={s.p}>{c.cadastros} cadastro(s)</Text>
                <Text style={s.p}>{c.pagamentos} pagamento(s) · {brl(c.valor)}</Text>
              </View>
            ))}
          </View>
          <Text style={s.t}>Últimos pagamentos</Text>
          {!d.recentes.length ? <Text style={s.small}>Nenhum pagamento confirmado no período.</Text> : d.recentes.map((r: any, i: number) => (
            <View key={i} style={s.item} testID={`canais-recente-${i}`}>
              <Text style={s.b}>{brl(r.valor)} · {r.canal_nome}</Text>
              <Text style={s.small}>{r.descricao || (r.tipo === "espaço" ? "Plano do espaço" : "Plano do cliente")}{r.quando ? ` · ${new Date(r.quando).toLocaleDateString("pt-BR")}` : ""}</Text>
            </View>
          ))}
          <Text style={s.small}>{"O canal é registrado a partir de agora, no primeiro acesso de cada pessoa. Cadastros e pagamentos anteriores aparecem como “Sem registro”."}</Text>
        </>)}
      </Blocos></ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.md, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center" },
  row: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  chip: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.lg, borderWidth: 1, borderColor: colors.border, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  grid: { gap: spacing.md, justifyContent: "space-between" },
  card: { gap: 4, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  item: { gap: 2, paddingVertical: spacing.sm, borderBottomWidth: 1, borderBottomColor: colors.border },
  cap: { fontSize: fontSize.sm, color: colors.muted, fontWeight: "700" },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  b: { fontSize: 15, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: 15, color: colors.onSurface },
  small: { fontSize: 14, lineHeight: 20, color: colors.muted },
  err: { fontSize: 15, color: colors.error },
});
