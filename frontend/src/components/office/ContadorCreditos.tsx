import { useCallback, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { Dica } from "@/src/components/ui/Dica";

type Uso = { limite: number; usados: number; extras: number; pacote?: number; pacote_usados?: number; usados_total?: number; restam?: number; por_servico?: { servico: string; vezes: number; creditos: number }[]; custos?: { servico: string; creditos: string }[] };

/** Contador geral de créditos dos serviços: quantos foram usados no mês, quantos restam e quanto cada tipo de serviço gasta. */
export function ContadorCreditos() {
  const router = useRouter();
  const [u, setU] = useState<Uso | null>(null);
  const [ver, setVer] = useState(false);
  useFocusEffect(useCallback(() => { api<Uso>("/office/uso").then(setU).catch(() => setU(null)); }, []));
  if (!u) return null;
  const usados = u.usados_total ?? 0;
  const restam = u.restam ?? 0;
  const total = usados + restam;
  const pct = total ? Math.min(1, usados / total) : 0;
  const cor = !total || restam === 0 ? colors.error : pct >= 0.8 ? colors.warning : colors.success;
  return (
    <View style={s.card} testID="contador-creditos">
      <View style={s.topo}>
        <MaterialCommunityIcons name="lightning-bolt" size={22} color={colors.brandPrimary} />
        <Text style={s.h}>Créditos deste mês</Text>
        <Pressable onPress={() => router.push("/adicionais" as any)} style={s.comprar} testID="contador-comprar" accessibilityRole="button"><Text style={s.comprarT}>Comprar mais</Text></Pressable>
        <Pressable onPress={() => router.push("/creditos-extrato" as any)} style={s.comprar} testID="contador-extrato" accessibilityRole="button"><Text style={s.comprarT}>Extrato</Text></Pressable>
      </View>
      <View style={s.nums}>
        <View style={s.num}><Text style={s.numV} testID="contador-usados">{usados}</Text><Text style={s.numT}>usados</Text></View>
        <View style={s.num}><Text style={[s.numV, { color: cor }]} testID="contador-restam">{restam}</Text><Text style={s.numT}>restam</Text></View>
        <View style={s.num}><Text style={s.numV} testID="contador-total">{total}</Text><Text style={s.numT}>no total</Text></View>
      </View>
      <View style={s.barra} accessibilityLabel={`${usados} de ${total} créditos usados`}><View style={[s.barraV, { width: `${pct * 100}%`, backgroundColor: cor }]} /></View>
      <Dica termos={["Crédito", "Leitura de documento"]} testID="contador-gl" />
      <Text style={s.p}>{u.limite ? `${u.limite} do plano (renovam todo mês)` : "Sem créditos do plano"}{u.extras ? ` + ${u.extras} adicionais` : ""}{u.pacote ? ` + ${u.pacote} de pacote` : ""}.</Text>
      <Pressable onPress={() => setVer(!ver)} style={s.abrir} testID="contador-detalhes" accessibilityRole="button" accessibilityState={{ expanded: ver }}>
        <Text style={s.abrirT}>{ver ? "▾" : "▸"} Onde foram usados e quanto cada serviço gasta</Text>
      </Pressable>
      {ver ? (
        <View style={{ gap: spacing.sm }}>
          {(u.por_servico || []).length ? (
            <View style={s.tab} testID="contador-por-servico">
              <View style={[s.lin, { backgroundColor: colors.surfaceSecondary }]}>
                <Text style={[s.sub, { flex: 1 }]}>Serviço</Text><Text style={s.sub}>Vezes</Text><Text style={[s.sub, { minWidth: 56, textAlign: "right" }]}>Créditos</Text>
              </View>
              {(u.por_servico || []).map((x, i) => (
                <View key={x.servico} style={[s.lin, i % 2 === 1 && { backgroundColor: colors.surfaceSecondary }]}>
                  <Text style={[s.p, { flex: 1, color: colors.onSurface }]} numberOfLines={2}>{x.servico}</Text>
                  <Text style={[s.p, { minWidth: 40, textAlign: "right" }]}>{x.vezes}</Text>
                  <Text style={[s.p, s.c, { minWidth: 56 }]}>{x.creditos}</Text>
                </View>
              ))}
            </View>
          ) : <Text style={s.p}>Nenhum crédito usado neste mês.</Text>}
          <Text style={s.sub}>Quanto cada serviço gasta</Text>
          <View style={s.tab} testID="contador-custos">
            {(u.custos || []).map((x, i) => (
              <View key={x.servico} style={[s.lin, i % 2 === 1 && { backgroundColor: colors.surfaceSecondary }]}>
                <Text style={[s.p, { flex: 1, color: colors.onSurface }]}>{x.servico}</Text>
                <Text style={[s.p, { flex: 1, textAlign: "right", fontWeight: "700", color: colors.onSurface }]}>{x.creditos}</Text>
              </View>
            ))}
          </View>
        </View>
      ) : null}
    </View>
  );
}

const s = StyleSheet.create({
  card: { maxWidth: "100%", width: "100%", gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, boxShadow: "0px 1px 6px rgba(15, 23, 42, 0.08)" },
  topo: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  h: { flex: 1, fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  comprar: { minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: 22, borderWidth: 1, borderColor: colors.brandPrimary },
  comprarT: { fontSize: 13, fontWeight: "800", color: colors.brandPrimary },
  nums: { flexDirection: "row", gap: spacing.sm },
  num: { flex: 1, alignItems: "center", paddingVertical: spacing.sm, borderRadius: radius.sm, backgroundColor: colors.surfaceSecondary },
  numV: { fontSize: 28, fontWeight: "900", color: colors.onSurface, fontVariant: ["tabular-nums"] },
  numT: { fontSize: 13, fontWeight: "700", color: colors.muted },
  barra: { height: 10, borderRadius: 5, overflow: "hidden", backgroundColor: colors.surfaceSecondary },
  barraV: { height: 10, borderRadius: 5 },
  p: { fontSize: 13, lineHeight: 18, color: colors.muted },
  sub: { fontSize: 13, fontWeight: "800", color: colors.onSurface },
  abrir: { minHeight: 44, justifyContent: "center" },
  abrirT: { fontSize: 13, fontWeight: "800", color: colors.brandPrimary },
  tab: { borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, overflow: "hidden", boxShadow: "0px 1px 6px rgba(15, 23, 42, 0.08)" },
  lin: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 40, paddingHorizontal: spacing.sm, paddingVertical: 4 },
  c: { minWidth: 32, textAlign: "right", fontWeight: "800", color: colors.brandPrimary },
});
