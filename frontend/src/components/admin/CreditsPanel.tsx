import { useCallback, useEffect, useState } from "react";
import { Blocos } from "@/src/components/ui/Blocos";
import { ActivityIndicator, Linking, RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { WhatsAppSync } from "@/src/components/WhatsAppSync";
import { api, API_URL, getToken } from "@/src/utils/api";
import { PrimaryButton } from "@/src/components/PrimaryButton";

const brl = (v: number) => `R$ ${Number(v || 0).toFixed(2).replace(".", ",")}`;
const KIND: Record<string, string> = { RECARGA_B2C: "Compra", CONSUMO_CONFERENCIA: "Uso na conferência" };
const STATUS: Record<string, string> = { pago: "pago", aguardando_pagamento: "aguardando pagamento", debitado: "usado" };

/** Equipe: acompanhamento dos créditos (vendas, uso e saldo de cada cliente). */
export function CreditsPanel({ bottom }: { bottom: number }) {
  const [d, setD] = useState<any>(null);
  const load = useCallback(async () => { try { setD(await api("/admin/credits")); } catch { setD({ error: true }); } }, []);
  useEffect(() => { load(); }, [load]);
  if (!d) return <ActivityIndicator color={colors.brandPrimary} style={{ marginTop: spacing.lg }} />;
  if (d.error) return <Text style={[styles.t, { padding: spacing.md }]}>Não foi possível carregar os créditos.</Text>;
  const t = d.totals;
  return (
    <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.sm, paddingBottom: bottom + spacing.xl }} refreshControl={<RefreshControl refreshing={false} onRefresh={load} />} testID="admin-credits"><Blocos>
      <WhatsAppSync />
      <PrimaryButton testID="admin-compliance-pdf" title="Baixar dossiê de compliance (PDF)" variant="outline" onPress={async () => { const tk = await getToken(); Linking.openURL(`${API_URL}/api/admin/compliance.pdf?token=${encodeURIComponent(tk || "")}`); }} />
      <View style={styles.grid}>
        {[["Créditos vendidos", String(t.vendidos)], ["Receita", brl(t.receita)], ["Créditos usados", String(t.consumidos)], ["Saldo dos clientes", String(t.saldo_clientes)], ["Pagamentos em aberto", String(t.pendentes)]].map(([k, v]) => (
          <View key={k} style={styles.kpi}><Text style={styles.small}>{k}</Text><Text style={styles.big}>{v}</Text></View>
        ))}
      </View>
      {!d.rows.length ? <Text style={styles.t}>Nenhum movimento de créditos ainda.</Text> : d.rows.map((r: any) => (
        <View key={r.entry_id} style={styles.row} testID={`admin-credit-${r.entry_id}`}>
          <Text style={styles.b}>{r.name || r.email || "Cliente"} · saldo {r.balance}</Text>
          <Text style={styles.small}>{KIND[r.kind] || r.kind}: {r.qty > 0 ? `+${r.qty}` : r.qty} crédito(s){r.value ? ` · ${brl(r.value)}` : ""}{r.installments > 1 ? ` em ${r.installments}x` : ""} · {STATUS[r.status] || r.status} · {new Date(r.created_at).toLocaleDateString("pt-BR")}</Text>
        </View>
      ))}
    </Blocos></ScrollView>
  );
}

const styles = StyleSheet.create({
  grid: { flexDirection: "row", flexWrap: "wrap", gap: spacing.sm },
  kpi: { flexGrow: 1, minWidth: 140, padding: spacing.sm, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: 2 },
  big: { fontSize: 22, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface },
  b: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 20 },
  row: { gap: 2, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
});
