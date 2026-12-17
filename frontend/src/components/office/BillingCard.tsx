import { useCallback, useEffect, useState } from "react";
import { Linking, Pressable, StyleSheet, Text, View } from "react-native";
import { router } from "expo-router";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { compraNoApp } from "@/src/utils/compras";
import { abrirPagamento } from "@/src/utils/pagamento";

const brl = (v: number) => `${v < 0 ? "-" : ""}R$ ${Math.abs(v).toFixed(2).replace(".", ",")}`;
const TIPO_LABEL: Record<string, string> = { plano: "Plano", taxa: "Taxa", pacote: "Pacote", estorno: "Estorno" };

/** Etapa 7: créditos do escritório, pedido de plano/pacote e fatura com linhas separadas. */
export function BillingCard({ officeId, owner }: { officeId: string; owner: boolean }) {
  const [d, setD] = useState<any>(null);
  const [ia, setIa] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [loadErr, setLoadErr] = useState(false);
  const h = { headers: { "X-Office-Id": officeId } };

  const load = useCallback(async () => {
    try { setD(await api<any>("/office/billing", h)); setLoadErr(false); } catch { setLoadErr(true); }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [officeId]);
  useEffect(() => { load(); }, [load]);

  if (!d) {
    return loadErr ? (
      <Pressable testID="office-billing-retry" onPress={load} style={styles.card}>
        <Text style={[styles.small, { color: colors.error }]}>Não foi possível carregar os créditos. Toque para tentar de novo.</Text>
      </Pressable>
    ) : null;
  }
  const order = async () => {
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>("/office/billing/orders", { method: "POST", body: JSON.stringify({ ia }), ...h });
      setMsg({ ok: true, t: r.invoice_url ? "Pedido criado. Abrimos a página de pagamento." : "Pedido criado. A equipe envia o link de pagamento." });
      if (r.invoice_url) abrirPagamento(r.invoice_url);
      setIa(false); await load();
    } catch { setMsg({ ok: false, t: "Não foi possível criar o pedido agora." }); }
    finally { setBusy(false); }
  };
  const Chip = ({ on, label, onPress, testID }: { on: boolean; label: string; onPress: () => void; testID: string }) => (
    <Pressable testID={testID} accessibilityRole="button" onPress={onPress} style={[styles.chip, on && styles.chipOn]}>
      <Text style={[styles.chipText, on && { color: colors.onBrandPrimary }]}>{label}</Text>
    </Pressable>
  );
  const ciclo = d.fatura.ciclos[0];

  return (
    <View style={styles.card} testID="office-billing">
      <Text style={styles.h}>Créditos e fatura</Text>
      <Text style={styles.big} testID="office-billing-total">{d.saldo.total} crédito(s)</Text>
      <Text style={styles.small}>Plano {d.saldo.por_tipo.plano} · Boas-vindas {d.saldo.por_tipo.boas_vindas} · Pacote {d.saldo.por_tipo.pacote}. O crédito do plano é usado primeiro.</Text>
      {d.assinatura?.ia ? <Text style={styles.small}>Consultas de IA restantes no ciclo: {d.assinatura.ia.restante} de {d.assinatura.ia.franquia}</Text> : null}
      {msg ? <Text style={[styles.small, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]}>{msg.t}</Text> : null}
      {owner && compraNoApp() ? (<>
        <Text style={styles.label}>Assinatura</Text>
        <Pressable testID="billing-ver-planos" accessibilityRole="button" onPress={() => router.push("/planos" as any)} style={styles.chip}>
          <Text style={styles.chipText}>Ver e contratar as assinaturas</Text>
        </Pressable>
        <View style={styles.wrap}>
          <Chip testID="billing-ia" on={ia} label={`IA · ${brl(d.catalogo.taxas.ia.valor)}/mês`} onPress={() => setIa(!ia)} />
        </View>
        <Pressable testID="billing-order" accessibilityRole="button" disabled={busy || !ia} onPress={order}
          style={[styles.btn, (busy || !ia) && { opacity: 0.5 }]}>
          <Text style={styles.btnText}>Fazer pedido</Text>
        </Pressable>
      </>) : null}
      {(d.pedidos || []).filter((o: any) => o.status === "aguardando_pagamento").map((o: any) => (
        <Pressable key={o.order_id} testID={`billing-pending-${o.order_id}`} disabled={!o.invoice_url} onPress={() => o.invoice_url && abrirPagamento(o.invoice_url)} style={styles.line}>
          <Text style={[styles.small, { flex: 1 }]}>Pedido aguardando pagamento{o.invoice_url ? " (toque para pagar)" : ""}</Text>
          <Text style={[styles.small, { fontWeight: "700", color: colors.warning }]}>{brl(o.total)}</Text>
        </Pressable>
      ))}
      {ciclo ? (
        <View testID="office-invoice" style={{ gap: 4 }}>
          <Text style={styles.label}>Fatura {ciclo.ciclo}</Text>
          {ciclo.linhas.map((l: any) => (
            <View key={l.line_id} style={styles.line}>
              <Text style={[styles.small, { flex: 1 }]}>{TIPO_LABEL[l.tipo]}: {l.descricao}</Text>
              <Text style={[styles.small, { color: l.valor < 0 ? colors.success : colors.onSurface, fontWeight: "700" }]}>{brl(l.valor)}</Text>
            </View>
          ))}
          <Text style={[styles.small, { fontWeight: "800", color: colors.onSurface }]}>Total: {brl(ciclo.total)}</Text>
        </View>
      ) : <Text style={styles.small}>Nenhuma fatura ainda.</Text>}
    </View>
  );
}

const styles = StyleSheet.create({
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  big: { fontSize: fontSize.xl, fontWeight: "800", color: colors.brandPrimary },
  label: { fontSize: fontSize.sm, fontWeight: "800", color: colors.onSurface },
  small: { fontSize: fontSize.sm, color: colors.muted },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  chip: { minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  chipText: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onSurface },
  line: { flexDirection: "row", gap: spacing.sm, alignItems: "flex-start" },
  btn: { minHeight: 48, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  btnText: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
});
