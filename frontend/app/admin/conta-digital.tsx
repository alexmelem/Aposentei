import { useCallback, useState } from "react";
import { Blocos } from "@/src/components/ui/Blocos";
import { ActivityIndicator, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { TaxaContaDigital } from "@/src/components/admin/TaxaContaDigital";
import { ContasDigitais } from "@/src/components/admin/ContasDigitais";
import { SaquesAuto } from "@/src/components/admin/SaquesAuto";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

const brl = (v: number) => Number(v || 0).toLocaleString("pt-BR", { style: "currency", currency: "BRL" });
const MES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"];

/** Painel de taxas da Conta Digital: quanto a plataforma recebeu por mês e por escritório, e o ajuste do percentual. */
export default function AdminContaDigital() {
  const [d, setD] = useState<any>(null);
  const [erro, setErro] = useState(false);
  useFocusEffect(useCallback(() => { api<any>("/admin/baas/taxas?meses=12").then(setD).catch(() => setErro(true)); }, []));
  const max = Math.max(1, ...((d?.meses || []).map((m: any) => m.taxa)));
  return (
    <View style={s.root}>
      <ScreenHeader title="Conta Digital" />
      <ScrollView contentContainerStyle={s.scroll} testID="admin-conta-digital"><Blocos>
        <ContasDigitais />
        <SaquesAuto />
        <TaxaContaDigital />
        {!d ? (erro ? <Text style={s.p}>Não foi possível carregar as taxas.</Text> : <ActivityIndicator color={colors.brandPrimary} />) : (<>
          <View style={s.card}>
            <Text style={s.rot}>Taxa recebida nos últimos 12 meses</Text>
            <Text style={s.total} testID="admin-taxa-total">{brl(d.total_taxa)}</Text>
            <Text style={s.p}>Só cobranças pagas. Taxa atual: {String(d.taxa_atual).replace(".", ",")}%.</Text>
          </View>
          <View style={s.card} testID="admin-taxa-meses">
            <Text style={s.t}>Por mês</Text>
            {d.meses.map((m: any) => (
              <View key={m.mes} style={s.row}>
                <Text style={[s.p, { width: 64 }]}>{MES[Number(m.mes.slice(5)) - 1]}/{m.mes.slice(2, 4)}</Text>
                <View style={s.barra}><View style={[s.cheia, { width: `${Math.round((m.taxa / max) * 100)}%` }]} /></View>
                <Text style={[s.t, { width: 110, textAlign: "right" }]}>{brl(m.taxa)}</Text>
              </View>
            ))}
          </View>
          <View style={s.card} testID="admin-taxa-escritorios">
            <Text style={s.t}>Por escritório</Text>
            {!d.escritorios.length ? <Text style={s.p}>Nenhuma cobrança paga ainda.</Text> : d.escritorios.map((e: any) => (
              <View key={e.office_id} style={s.row}>
                <View style={{ flex: 1 }}><Text style={s.t}>{e.nome}</Text><Text style={s.p}>{e.cobrancas} cobrança(s) · {brl(e.recebido)} recebidos</Text></View>
                <Text style={s.t}>{brl(e.taxa)}</Text>
              </View>
            ))}
          </View>
        </>)}
      </Blocos></ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center", paddingBottom: spacing.xxl },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  t: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  p: { fontSize: fontSize.sm, color: colors.muted },
  rot: { fontSize: 13, fontWeight: "700", color: colors.muted },
  total: { fontSize: 28, fontWeight: "900", color: colors.brandPrimary },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingVertical: 4, borderTopWidth: 1, borderTopColor: colors.divider },
  barra: { flex: 1, height: 10, borderRadius: 5, backgroundColor: colors.surfaceTertiary, overflow: "hidden" },
  cheia: { height: 10, backgroundColor: colors.brandPrimary },
});
