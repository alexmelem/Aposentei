import { useCallback, useState } from "react";
import { Linking, Platform, Pressable, RefreshControl, ScrollView, Share, StyleSheet, Text, View } from "react-native";
import * as Clipboard from "expo-clipboard";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useFocusEffect, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { planName, useConfig } from "@/src/utils/config";
import { compraEquipe } from "@/src/utils/compras";
import { SemCompraIos } from "@/src/components/SemCompraIos";
import { abrirPagamento } from "@/src/utils/pagamento";

const money = (v: number) => `R$ ${Number(v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const date = (d?: string) => (d ? d.split("-").reverse().join("/") : "");
const PAID = ["RECEIVED", "CONFIRMED", "RECEIVED_IN_CASH"];

function BillingTela() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const [adh, setAdh] = useState<any>(null);
  const [bill, setBill] = useState<any>(null);
  const [debit, setDebit] = useState<any>(null);
  const [copied, setCopied] = useState<string | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const [more, setMore] = useState(false);

  const load = useCallback(async () => {
    setRefreshing(true);
    const [a, b, d] = await Promise.all([api("/adhesion").catch(() => null), api("/billing").catch(() => null), api("/debit-authorization").catch(() => null)]);
    setAdh(a); setBill(b); setDebit(d); setRefreshing(false);
  }, []);
  useFocusEffect(useCallback(() => { load(); }, [load]));

  const copy = async (key: string, text: string) => { await Clipboard.setStringAsync(text); setCopied(key); };
  const cardPct = useConfig()?.card_discount_pct ?? 10;
  const [cardBusy, setCardBusy] = useState<string | null>(null);
  const [cardErr, setCardErr] = useState<string | null>(null);
  const [cardOpts, setCardOpts] = useState<{ id: string; options: any[] } | null>(null);
  const [cardPick, setCardPick] = useState<number | null>(null);
  const showCard = async (id: string) => {
    setCardBusy(id); setCardErr(null);
    try { const r = await api<any>(`/billing/card/${id}/options`); setCardOpts({ id, options: r.options }); setCardPick(null); }
    catch { setCardErr(id); } finally { setCardBusy(null); }
  };
  const payCard = async (id: string, n: number) => {
    setCardBusy(id); setCardErr(null);
    try { const r = await api<any>(`/billing/card/${id}`, { method: "POST", body: JSON.stringify({ installments: n }) }); setCardOpts(null); if (r.url) abrirPagamento(r.url, "atual"); load(); }
    catch { setCardErr(id); } finally { setCardBusy(null); }
  };
  const copyPix = async (id: string) => {
    try { const r = await api<any>(`/billing/${id}/pix`); if (r.payload) copy(`pix-${id}`, r.payload); } catch {}
  };
  const share = async (p: any) => {
    const msg = `Boleto Aposentei! — ${p.description}\nValor: ${money(p.value)} · Vence: ${date(p.due_date)}\n${p.digitable_line ? `Linha digitável: ${p.digitable_line}\n` : ""}${p.bank_slip_url || p.invoice_url || ""}`;
    try {
      if (Platform.OS === "web" && !(globalThis as any).navigator?.share) { await copy(`share-${p.asaas_payment_id}`, msg); return; }
      await Share.share(Platform.OS === "ios" ? { message: msg, url: p.bank_slip_url } : { message: msg, title: "Boleto Aposentei!" });
    } catch {}
  };

  const pays: any[] = (bill?.payments || []).filter((p: any) => p.status !== "ANTECIPADA");
  const paid = pays.filter((p) => PAID.includes(p.status));
  const nextOpen = pays.find((p) => !PAID.includes(p.status));
  const groups: { title: string; items: any[] }[] = [];
  pays.forEach((p) => {
    const title = (p.description || "Parcelas").split(" — parcela")[0].replace(/^(INSS Fácil|Aposentei!) — /, "");
    const g = groups.find((x) => x.title === title);
    if (g) g.items.push(p); else groups.push({ title, items: [p] });
  });

  const renderPay = (p: any, label: string) => {
    const isPaid = PAID.includes(p.status);
    const overdue = p.status === "OVERDUE";
    const isNext = nextOpen?.asaas_payment_id === p.asaas_payment_id;
    return (
      <View key={p.asaas_payment_id} style={styles.pay} testID={`billing-payment-${p.kind || "x"}-${p.installment_number}`}>
        <View style={styles.payHead}>
          <Text style={styles.payTitle}>{label}</Text>
          <View style={[styles.badge, { backgroundColor: isPaid ? colors.success : overdue ? colors.error : colors.warning }]}>
            <Text style={styles.badgeText}>{isPaid ? "Pago" : overdue ? "Vencido" : "Em aberto"}</Text>
          </View>
        </View>
        <Text style={styles.payValue}>{money(p.value)}</Text>
        <Text style={styles.text}>Vence em {date(p.due_date)}</Text>
        {isNext ? (
          <>
            {p.bank_slip_url || p.invoice_url ? <PrimaryButton testID={`billing-open-${p.kind}-${p.installment_number}`} title="Ver e imprimir boleto" onPress={() => abrirPagamento(p.bank_slip_url || p.invoice_url)} /> : null}
            {p.billing_type !== "CREDIT_CARD" && cardOpts?.id !== p.asaas_payment_id ? <PrimaryButton testID={`billing-card-${p.kind}-${p.installment_number}`} title={`Pagar com cartão (à vista ${cardPct}% de desconto ou parcelado)`} variant="secondary" loading={cardBusy === p.asaas_payment_id} onPress={() => showCard(p.asaas_payment_id)} /> : null}
            {cardOpts?.id === p.asaas_payment_id ? (
              <View style={styles.cardBox} testID="billing-card-options">
                <Text style={styles.infoTitle}>Escolha como pagar no cartão</Text>
                {cardOpts.options.map((o) => (
                  <Pressable key={o.n} testID={`billing-card-opt-${o.n}`} style={[styles.cardOpt, cardPick === o.n && styles.cardOptOn]} onPress={() => setCardPick(o.n)} accessibilityRole="radio" accessibilityState={{ checked: cardPick === o.n }}>
                    <Text style={styles.cardOptTitle}>{o.n === 1 ? `À vista: ${money(o.total)}` : `${o.n}x de ${money(o.installment)}`}</Text>
                    <Text style={styles.text}>{o.n === 1 ? `Com ${o.discount_pct}% de desconto` : `Total ${money(o.total)} (inclui ${money(o.interest)} de juros do parcelamento)`}</Text>
                  </Pressable>
                ))}
                {cardPick ? <PrimaryButton testID="billing-card-confirm" title={`Pagar ${money(cardOpts.options.find((o) => o.n === cardPick)?.total)} no cartão`} loading={cardBusy === p.asaas_payment_id} onPress={() => payCard(p.asaas_payment_id, cardPick)} /> : null}
                <Pressable testID="billing-card-cancel" onPress={() => setCardOpts(null)} style={styles.moreBtn}><Text style={styles.moreText}>Voltar</Text></Pressable>
              </View>
            ) : null}
            {cardErr === p.asaas_payment_id ? <Text style={[styles.text, { color: colors.error }]} testID="billing-card-error">Pagamento com cartão indisponível agora. Use boleto ou PIX.</Text> : null}
            <PrimaryButton testID={`billing-pix-${p.kind}-${p.installment_number}`} title={copied === `pix-${p.asaas_payment_id}` ? "Código PIX copiado!" : "Copiar código PIX"} variant="outline" onPress={() => copyPix(p.asaas_payment_id)} />
            {more ? (
              <>
                <PrimaryButton testID={`billing-share-${p.kind}-${p.installment_number}`} title={copied === `share-${p.asaas_payment_id}` ? "Boleto copiado para enviar!" : "Compartilhar boleto"} variant="outline" onPress={() => share(p)} />
                {p.digitable_line ? <PrimaryButton testID={`billing-line-${p.kind}-${p.installment_number}`} title={copied === `line-${p.asaas_payment_id}` ? "Código copiado!" : "Copiar código de barras"} variant="outline" onPress={() => copy(`line-${p.asaas_payment_id}`, p.digitable_line)} /> : null}
              </>
            ) : (
              <Pressable testID="billing-more" onPress={() => setMore(true)} style={styles.moreBtn}><Text style={styles.moreText}>Mais opções de pagamento</Text></Pressable>
            )}
          </>
        ) : null}
        {isPaid && p.receipt_url ? <PrimaryButton testID={`billing-receipt-${p.kind}-${p.installment_number}`} title="Baixar recibo (PDF)" variant="outline" onPress={() => Linking.openURL(p.receipt_url)} /> : null}
      </View>
    );
  };

  return (
    <View style={styles.root}>
      <ScreenHeader title="Meu financeiro" />
      <ScrollView contentContainerStyle={{ padding: spacing.md, gap: spacing.md, paddingBottom: insets.bottom + spacing.xl }}
        refreshControl={<RefreshControl refreshing={refreshing} onRefresh={load} tintColor={colors.brandPrimary} />}>
        {bill?.mode === "demo" ? (
          <View style={styles.demo} testID="billing-demo"><MaterialCommunityIcons name="information" size={24} color={colors.warning} /><Text style={styles.demoText}>Boletos de demonstração. Não pague ainda.</Text></View>
        ) : null}

        {pays.length ? (
          <View style={styles.summary} testID="billing-summary">
            <Text style={styles.sumLabel}>{planName(adh)}</Text>
            {groups.map((g) => <Text key={g.title} style={styles.sumValue}>{g.items.length}x de {money(g.items[0]?.value)}</Text>)}
            {groups.length > 1 ? <Text style={styles.sumSub}>{groups.map((g) => g.title).join(" + ")}</Text> : null}
            <Text style={styles.sumSub}>{paid.length} de {pays.length} parcelas pagas{nextOpen ? ` · próxima vence ${date(nextOpen.due_date)}` : ""}</Text>
            <View style={styles.progress}><View style={[styles.progressFill, { width: `${Math.round((paid.length / pays.length) * 100)}%` }]} /></View>
          </View>
        ) : (
          <View style={styles.card} testID="billing-status">
            <MaterialCommunityIcons name="cash-lock" size={48} color={colors.brandPrimary} />
            <Text style={styles.title}>Nenhum boleto por enquanto</Text>
            <Text style={[styles.text, { textAlign: "center" }]}>{adh ? `${planName(adh)} — ${adh.installments}x de ${money(adh.installment_value)}. As parcelas só aparecem quando o INSS conceder o seu benefício.` : "Aqui aparecem os pagamentos dos serviços que você contratar pelo app: créditos da conferência e pedido automatizado."}</Text>
          </View>
        )}

        {adh ? <View style={styles.info} testID="billing-debit">
          <Text style={styles.infoTitle}>Desconto automático no benefício</Text>
          <Text style={styles.text}>{debit ? debit.status_label : "Com o desconto automático você não precisa pagar boletos e ganha desconto nas parcelas."}</Text>
          <PrimaryButton testID="billing-go-debit" title={debit ? "Ver autorização" : "Autorizar desconto automático"} variant="outline" onPress={() => router.push("/debit")} />
        </View> : null}

        {groups.map((g) => (
          <View key={g.title} style={{ gap: spacing.md }}>
            <Text style={styles.section}>{groups.length > 1 ? g.title : "Parcelas"}</Text>
            {g.items.map((p, i) => renderPay(p, p.kind === "multa" || p.kind === "antecipada" || p.kind === "retroativo" ? "Pagamento único" : `Parcela ${i + 1} de ${g.items.length}`))}
          </View>
        ))}

      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  card: { alignItems: "center", gap: spacing.sm, padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.surfaceSecondary },
  title: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, textAlign: "center" },
  text: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 26 },
  demo: { flexDirection: "row", gap: spacing.sm, alignItems: "center", padding: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.warning },
  demoText: { flex: 1, fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  summary: { padding: spacing.lg, borderRadius: radius.lg, backgroundColor: colors.brandPrimary, gap: 4 },
  sumLabel: { color: colors.brandTertiary, fontSize: fontSize.sm, fontWeight: "700" },
  sumValue: { color: colors.onBrandPrimary, fontSize: fontSize.xl, fontWeight: "800" },
  sumSub: { color: colors.onBrandPrimary, fontSize: fontSize.sm },
  progress: { height: 10, borderRadius: 5, backgroundColor: colors.brandTertiary, marginTop: spacing.sm, overflow: "hidden" },
  progressFill: { height: 10, backgroundColor: colors.success },
  section: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, marginTop: spacing.sm },
  info: { padding: spacing.md, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, gap: spacing.sm },
  infoTitle: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  pay: { padding: spacing.md, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, gap: spacing.sm },
  payHead: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  payTitle: { flex: 1, fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  payValue: { fontSize: fontSize.xl, fontWeight: "800", color: colors.brandPrimary },
  badge: { paddingHorizontal: 10, paddingVertical: 4, borderRadius: radius.sm },
  badgeText: { color: colors.onBrandPrimary, fontSize: fontSize.sm, fontWeight: "800" },
  cardBox: { gap: spacing.sm, padding: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  cardOpt: { minHeight: 56, padding: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.border, gap: 2 },
  cardOptOn: { borderColor: colors.brandPrimary, backgroundColor: colors.brandTertiary },
  cardOptTitle: { fontSize: fontSize.lg, fontWeight: "800", color: colors.brandPrimary },
  moreBtn: { minHeight: 48, alignItems: "center", justifyContent: "center" },
  moreText: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary, textDecorationLine: "underline" },
});

/** iPhone: sem compra no app (diretriz 3.1.1 da Apple). */
export default function Billing() {
  return compraEquipe() ? <BillingTela /> : <SemCompraIos rota="billing" titulo="Pagamentos" />;
}
