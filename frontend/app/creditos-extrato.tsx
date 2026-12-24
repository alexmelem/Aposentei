import { useCallback, useState } from "react";
import { ActivityIndicator, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { api } from "@/src/utils/api";
import { colors, fontSize, radius, spacing } from "@/src/theme";

const brl = (v: number) => v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const dia = (iso?: string | null) => (iso ? new Date(iso).toLocaleDateString("pt-BR") : "—");
const SIT: Record<string, [string, string]> = { ativo: ["Em uso", colors.success], esgotado: ["Esgotado", colors.muted], vencido: ["Vencido", colors.error], encerrado: ["Encerrado", colors.muted] };

/** Extrato de créditos: cada compra de créditos avulsos, o que foi gasto e quando cada pacote vence. */
export default function CreditosExtrato() {
  const [d, setD] = useState<any>(null);
  const [erro, setErro] = useState(false);
  useFocusEffect(useCallback(() => { api<any>("/office/creditos/extrato").then(setD).catch(() => setErro(true)); }, []));
  return (
    <View style={s.root}>
      <ScreenHeader title="Extrato de créditos" />
      <ScrollView contentContainerStyle={s.scroll} testID="extrato-creditos">
        {erro ? <Text style={[s.p, { color: colors.error }]}>Não foi possível carregar o extrato agora.</Text> : !d ? <ActivityIndicator color={colors.brandPrimary} /> : (<>
          <View style={s.card} testID="extrato-resumo">
            <Text style={s.h}>Restam {d.restam} créditos</Text>
            <Text style={s.p}>Créditos do plano neste mês: {Math.min(d.plano.usados, d.plano.limite)} de {d.plano.limite} usados (renovam todo mês).</Text>
            <Text style={s.p}>Créditos avulsos disponíveis: {d.avulsos_restam}{d.antigos ? ` · ${d.antigos} créditos antigos sem vencimento (usados primeiro)` : ""}.</Text>
            <Text style={s.p}>Os créditos do plano são usados antes; os avulsos, do pacote que vence antes.</Text>
          </View>
          <Text style={s.h2}>Compras de créditos avulsos</Text>
          {!d.pacotes.length ? <View style={s.card}><Text style={s.p} testID="extrato-vazio">Nenhuma compra de créditos avulsos ainda. Os pacotes ficam em Adicionais.</Text></View> : d.pacotes.map((p: any) => {
            const [rot, cor] = SIT[p.situacao] || SIT.ativo;
            return (
              <View key={p.grant_id} style={[s.card, { borderLeftWidth: 4, borderLeftColor: cor }]} testID={`extrato-pacote-${p.grant_id}`}>
                <View style={s.lin}>
                  <Text style={[s.h, { flex: 1 }]}>{p.creditos} créditos · {brl(p.valor)}</Text>
                  <Text style={[s.selo, { color: cor, borderColor: cor }]}>{rot}</Text>
                </View>
                <Text style={s.p}>Comprado em {dia(p.comprado_em)} · vence em {dia(p.vence_em)}{p.vence_em_dias != null && p.vence_em_dias <= 30 ? ` (faltam ${p.vence_em_dias} dias)` : ""}</Text>
                <View style={s.barra}><View style={[s.barraV, { width: `${p.creditos ? Math.min(100, (p.usados / p.creditos) * 100) : 0}%` }]} /></View>
                <Text style={s.p}>{p.usados} usados · {p.restam} restam</Text>
                {p.gastos.length ? (
                  <View style={s.tab}>
                    {p.gastos.map((g: any) => (
                      <View key={g.servico} style={s.tabL}><Text style={[s.p, { flex: 1, color: colors.onSurface }]}>{g.servico}</Text><Text style={[s.p, { fontWeight: "800", color: colors.onSurface }]}>{g.vezes}</Text></View>
                    ))}
                  </View>
                ) : null}
              </View>
            );
          })}
        </>)}
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center", paddingBottom: spacing.xxl },
  card: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, boxShadow: "0px 1px 6px rgba(15, 23, 42, 0.08)" },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, marginTop: spacing.sm, paddingBottom: spacing.xs, borderBottomWidth: 2, borderBottomColor: colors.divider },
  p: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted },
  lin: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  selo: { fontSize: 12, fontWeight: "800", borderWidth: 1, borderRadius: 12, paddingHorizontal: 8, paddingVertical: 2 },
  barra: { height: 8, borderRadius: 4, backgroundColor: colors.surfaceSecondary, overflow: "hidden" },
  barraV: { height: 8, backgroundColor: colors.brandPrimary },
  tab: { borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, overflow: "hidden" },
  tabL: { flexDirection: "row", gap: spacing.sm, paddingHorizontal: spacing.sm, paddingVertical: 6, borderTopWidth: 1, borderTopColor: colors.divider },
});
