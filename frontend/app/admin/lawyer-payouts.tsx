import { useCallback, useRef, useState } from "react";
import { RefreshControl, ScrollView, StyleSheet, Text, View } from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect } from "expo-router";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

type Payout = { payout_id: string; lawyer_name?: string; client_name?: string; kind: "reuniao" | "percentual"; label: string; base_value: number; value: number; status: string; created_at: string; paid_at?: string };
const brl = (v: number) => `R$ ${Number(v || 0).toFixed(2).replace(".", ",")}`;
const day = (s?: string) => (s ? new Date(s).toLocaleDateString("pt-BR", { timeZone: "America/Sao_Paulo" }) : "");

/** Repasses aos advogados: valor por reunião realizada + percentual de cada boleto pago pelos clientes de que cuidam. */
export default function LawyerPayouts() {
  const insets = useSafeAreaInsets();
  const scrollRef = useRef<ScrollView>(null);
  const [rows, setRows] = useState<Payout[] | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [confirm, setConfirm] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const load = useCallback(() => { api<Payout[]>("/admin/lawyer-payouts").then(setRows).catch(() => setRows([])); }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const pay = async (p: Payout) => {
    if (confirm !== p.payout_id) return setConfirm(p.payout_id);
    setConfirm(null); setBusy(p.payout_id); setMsg(null);
    try { await api(`/admin/lawyer-payouts/${p.payout_id}/pay`, { method: "POST" }); setMsg({ ok: true, text: `PIX de ${brl(p.value)} enviado para ${p.lawyer_name}.` }); }
    catch (e: any) { const m = String(e.message); setMsg({ ok: false, text: m.includes("advogado_sem_pix") ? "O advogado não tem chave PIX cadastrada. Cadastre em Advogados." : m.includes("verificar_no_asaas") ? "A conexão com o Asaas caiu. Confira no Asaas se o PIX saiu antes de tentar de novo." : "Não foi possível fazer o PIX pelo Asaas. Confira o saldo e a chave." }); }
    finally { setBusy(null); load(); scrollRef.current?.scrollTo({ y: 0, animated: true }); }
  };

  const resolve = async (p: Payout, paidOk: boolean) => {
    setBusy(p.payout_id); setMsg(null);
    try { await api(`/admin/lawyer-payouts/${p.payout_id}/resolve`, { method: "POST", body: JSON.stringify({ paid: paidOk }) }); setMsg({ ok: true, text: paidOk ? "Repasse marcado como pago." : "Repasse voltou para 'a pagar'." }); }
    catch { setMsg({ ok: false, text: "Não foi possível atualizar. Tente de novo." }); } finally { setBusy(null); load(); }
  };

  const open = (rows || []).filter((r) => ["a_pagar", "pagando", "verificar"].includes(r.status));
  const paid = (rows || []).filter((r) => r.status === "pago");
  const totals = open.reduce<Record<string, number>>((a, r) => { const k = r.lawyer_name || "Advogado"; a[k] = (a[k] || 0) + r.value; return a; }, {});

  const Card = ({ p }: { p: Payout }) => (
    <View style={styles.card} testID={`payout-${p.payout_id}`}>
      <Text style={styles.b}>{p.lawyer_name} — {brl(p.value)}</Text>
      <Text style={styles.t}>{p.kind === "reuniao" ? "Reunião realizada" : p.label}{p.kind === "percentual" ? ` (boleto de ${brl(p.base_value)})` : ""}</Text>
      <Text style={styles.sub}>Cliente: {p.client_name || "—"} • {p.status === "pago" ? `Pago em ${day(p.paid_at)}` : `Desde ${day(p.created_at)}`}</Text>
      {p.status === "a_pagar" ? (
        <PrimaryButton testID={`payout-pay-${p.payout_id}`} title={confirm === p.payout_id ? `Toque de novo para enviar ${brl(p.value)}` : "Pagar por PIX (Asaas)"} loading={busy === p.payout_id} onPress={() => pay(p)} />
      ) : p.status === "pagando" ? <Text style={styles.sub}>Enviando o PIX...</Text> : p.status === "verificar" ? (
        <>
          <Text style={[styles.t, { color: colors.warning }]} testID={`payout-verify-${p.payout_id}`}>A conexão com o Asaas caiu durante o envio. Confira no Asaas (Transferências) se o PIX saiu.</Text>
          <PrimaryButton testID={`payout-resolve-paid-${p.payout_id}`} title="O PIX saiu: marcar como pago" variant="secondary" loading={busy === p.payout_id} onPress={() => resolve(p, true)} />
          <PrimaryButton testID={`payout-resolve-retry-${p.payout_id}`} title="Não saiu: voltar para a pagar" variant="outline" loading={busy === p.payout_id} onPress={() => resolve(p, false)} />
        </>
      ) : null}
    </View>
  );

  return (
    <View style={styles.root}>
      <ScreenHeader title="Repasses aos advogados" />
      <ScrollView ref={scrollRef} contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }} testID="lawyer-payouts"
        refreshControl={<RefreshControl refreshing={false} onRefresh={load} />}>
        <Text style={styles.t}>Cada reunião marcada como concluída gera o valor da reunião do advogado. Cada boleto pago pelo cliente gera o percentual do advogado responsável (quem fez a primeira reunião). Os valores são definidos no cadastro de cada advogado.</Text>
        {msg ? <Text style={[styles.msg, { color: msg.ok ? colors.success : colors.error }]} testID="payouts-msg">{msg.text}</Text> : null}
        {Object.keys(totals).length ? (
          <View style={styles.total} testID="payouts-totals">
            <Text style={styles.b}>A pagar</Text>
            {Object.entries(totals).map(([k, v]) => <Text key={k} style={styles.t}>{k}: {brl(v)}</Text>)}
          </View>
        ) : null}
        {rows === null ? null : open.length === 0 ? <Text style={styles.t} testID="payouts-empty">Nenhum repasse pendente.</Text> : open.map((p) => <Card key={p.payout_id} p={p} />)}
        {paid.length ? <Text style={styles.h}>Já pagos</Text> : null}
        {paid.slice(0, 50).map((p) => <Card key={p.payout_id} p={p} />)}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  card: { gap: 4, padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border },
  total: { gap: 4, padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary },
  b: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  sub: { fontSize: fontSize.sm, color: colors.muted },
  msg: { fontSize: fontSize.base, fontWeight: "700" },
});
