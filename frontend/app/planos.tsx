import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions } from "react-native";
import { useFocusEffect, useLocalSearchParams, useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";

// parcelas que fecham o total: 11 iguais e a última com o ajuste de centavos
const parcelas = (total: number) => { const c = Math.round(total * 100), p = Math.floor(c / 12), u = c - p * 11; return u === p ? `12x de ${brl(p / 100)}` : `11x de ${brl(p / 100)} e 1x de ${brl(u / 100)}`; };
const brl = (v: number) => `R$ ${v.toLocaleString("pt-BR", { minimumFractionDigits: 0, maximumFractionDigits: 2 })}`;
const DESTAQUE = "pro";

/** Escolha de plano no estilo da referência: três colunas no computador; cartões empilhados com seleção e botão fixo no celular. */
export default function Planos() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { width } = useWindowDimensions();
  const wide = width >= 820;
  const { office } = useLocalSearchParams<{ office?: string }>();
  const [oid, setOid] = useState<string | null>(office || null);
  const [planos, setPlanos] = useState<Record<string, any> | null>(null);
  const [owner, setOwner] = useState(false);
  const [atual, setAtual] = useState<string | null>(null);
  const [sel, setSel] = useState(DESTAQUE);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [semEscritorio, setSemEscritorio] = useState(false);
  const [pagar, setPagar] = useState<string | null>(null);
  const [anual, setAnual] = useState(true);
  // AR-01 a AR-05: o benefício anual é 15% a mais de crédito, arredondado para cima; casos completos primeiro e o excedente como crédito adicional
  const ar = (p: any) => {
    const por = 10;  // créditos por caso completo
    const cr = anual ? Math.ceil((p.creditos * 115) / 100) : p.creditos;
    const extra = cr % por;
    return { n: Math.floor(cr / por), extra: extra ? `mais crédito equivalente a ${Math.floor((extra * 100) / por)} por cento de um caso` : null };
  };

  const [saldo, setSaldo] = useState<any>(null);
  const dt = (x: string) => new Date(x).toLocaleDateString("pt-BR");
  useFocusEffect(useCallback(() => {
    (async () => {
      try {
        const id = office || (await api<any[]>("/offices/mine"))[0]?.office_id;
        if (!id) { setSemEscritorio(true); return; }
        setOid(id);
        const h = { headers: { "X-Office-Id": id } };
        const [b, m] = await Promise.all([api<any>("/office/billing", h), api<any>("/office/members", h).catch(() => null)]);
        setPlanos(b.catalogo.planos); setSaldo(b.saldo || null); setAtual(b.assinatura?.plano || null); setOwner(m?.role === "proprietario");
      } catch { setMsg({ ok: false, t: "Não foi possível carregar os planos. Tente de novo." }); }
    })();
  }, [office]));

  const escolher = (k: string) => { setSel(k); setMsg(null); setPagar(k); };
  const pedir = async (forma: string) => {
    const k = pagar;
    if (!oid || !k) return;
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>("/office/billing/orders", { method: "POST", body: JSON.stringify({ plano: k, ia: false, pacote_creditos: 0, forma, periodicidade: anual ? "anual" : "mensal" }) });
      setPagar(null);
      setMsg({ ok: true, t: r.isento ? "Plano ativado sem custo (conta interna)." : r.invoice_url ? "Pedido criado. Abrimos a página de pagamento." : "Pedido criado. A equipe envia o link de pagamento." });
      if (r.invoice_url) Linking.openURL(r.invoice_url);
    } catch { setMsg({ ok: false, t: "Não foi possível criar o pedido agora." }); }
    finally { setBusy(false); }
  };

  const entries = planos ? Object.entries<any>(planos) : [];
  return (
    <View style={styles.root} testID="plans-screen">
      <ScrollView contentContainerStyle={[styles.scroll, { paddingTop: insets.top + spacing.md, paddingHorizontal: wide ? spacing.xl : spacing.lg, maxWidth: wide ? 1200 : 640 }]}>
        <View style={[styles.head, wide && { alignItems: "center" }]}>
          <View style={styles.titleRow}>
            <Pressable testID="header-back" onPress={() => (router.canGoBack() ? router.back() : router.replace("/(tabs)/profile" as any))} accessibilityRole="button" accessibilityLabel="Voltar" hitSlop={10} style={styles.back}>
              <MaterialCommunityIcons name="arrow-left" size={28} color={colors.onSurface} />
            </Pressable>
            <Text style={[styles.h1, wide && { fontSize: 44 }]} accessibilityRole="header">Escolha seu plano</Text>
          </View>
          <Text style={[styles.lead, wide && { textAlign: "center" }]}>Capacidade em casos completos. A cobrança pode ser mensal ou anual.</Text>
        </View>

        {pagar && planos ? (
          <View style={{ gap: spacing.md }} testID="plans-pagamento">
            <Text style={styles.nome}>Como você quer pagar o plano {planos[pagar].nome.replace("Plano ", "")}?</Text>
            <Text style={styles.lead} testID="plans-pagamento-valor">{anual ? `Total anual ${brl(planos[pagar].anual)}, em ${parcelas(planos[pagar].anual)} (com ${ar(planos[pagar]).n} casos completos por mês${ar(planos[pagar]).extra ? `, ${ar(planos[pagar]).extra}` : ""}).` : `${brl(planos[pagar].mensal)} por mês, com ${planos[pagar].casos} casos completos.`} O plano começa quando o pagamento for confirmado.</Text>
            {[["PIX", "Pix", "Confirmação em minutos"], ["BOLETO", "Boleto", "Compensa em até 3 dias úteis"], ["CREDIT_CARD", "Cartão de crédito", "Confirmação imediata"]].map(([f, t, d]) => (
              <Pressable key={f} testID={`plans-forma-${f}`} disabled={busy} onPress={() => pedir(f)} accessibilityRole="button" style={({ pressed }) => [styles.card, { flexDirection: "row", alignItems: "center", minHeight: 72 }, pressed && styles.cardOn]}>
                <View style={{ flex: 1 }}><Text style={styles.nome}>{t}</Text><Text style={styles.muted}>{d}</Text></View>
                <MaterialCommunityIcons name="chevron-right" size={26} color={colors.muted} />
              </Pressable>
            ))}
            {busy ? <ActivityIndicator color={colors.brandPrimary} /> : null}
            <Pressable testID="plans-pagamento-voltar" onPress={() => setPagar(null)} style={styles.ghost} accessibilityRole="button"><Text style={styles.ghostT}>Voltar aos planos</Text></Pressable>
          </View>
        ) : semEscritorio ? (
          <View style={styles.empty}>
            <Text style={styles.lead}>Os planos são para escritórios. Cadastre o seu escritório para escolher um plano.</Text>
            <Pressable testID="plans-go-office" style={styles.cta} onPress={() => router.push("/escritorio" as any)}><Text style={styles.ctaT}>Cadastrar escritório</Text></Pressable>
          </View>
        ) : !planos ? (msg ? <Text style={styles.err}>{msg.t}</Text> : <ActivityIndicator color={colors.brandPrimary} style={{ marginTop: spacing.xl }} />) : (<>
          <View style={[styles.toggle, wide && { alignSelf: "center", width: 390 }]} testID="plans-periodo">
            {[false, true].map((a) => (
              <Pressable key={String(a)} testID={`plans-${a ? "anual" : "mensal"}`} onPress={() => setAnual(a)} accessibilityRole="radio" accessibilityState={{ selected: anual === a }} style={[styles.tg, anual === a && styles.tgOn]}>
                <Text style={[styles.tgT, anual === a && { color: colors.onBrandPrimary }]}>{a ? "Anual" : "Mensal"}</Text>
              </Pressable>
            ))}
          </View>
          {anual ? <Text style={[styles.muted, wide && { textAlign: "center" }]}>No plano anual você recebe 15% a mais de crédito por mês.</Text> : null}
          <Text style={[styles.muted, wide && { textAlign: "center" }]} testID="planos-vencimento">{anual ? "No anual, o crédito de cada mês vence em 2 ciclos (2 meses)." : "No mensal, o crédito do mês vence quando começa o próximo ciclo."} O crédito que vence antes é usado primeiro.</Text>
          {saldo ? (
            <View style={{ gap: 4, alignSelf: "stretch", padding: 16, borderRadius: 12, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary }} testID="planos-saldo">
              <Text style={{ fontSize: 16, fontWeight: "800", color: colors.onSurface }}>Seus créditos: {saldo.total}</Text>
              {saldo.vence_em_7_dias ? <Text style={{ color: colors.warning, fontWeight: "700" }}>{saldo.vence_em_7_dias} crédito(s) vencem nos próximos 7 dias</Text> : null}
              {(saldo.vencimentos || []).slice(0, 6).map((v: any) => <Text key={v.grant_id} style={styles.muted}>{v.quantidade} de {v.tipo === "plano" ? "plano" : v.tipo} · vence em {dt(v.vence_em)}</Text>)}
            </View>
          ) : null}
          <View style={[styles.grid, wide && { flexDirection: "row", alignItems: "stretch" }]}>
            {entries.map(([k, p]) => {
              const on = sel === k;
              const { n, extra } = ar(p);
              return (
                <Pressable key={k} testID={`plan-${k}`} accessibilityRole="radio" accessibilityState={{ selected: on, checked: on }} onPress={() => setSel(k)} style={[styles.card, wide && styles.cardWide, on && styles.cardOn]}>
                  <View style={[styles.radio, on && styles.radioOn]} />
                  {k === DESTAQUE ? (wide ? <View style={styles.badgeWrap}><View style={styles.badgeIn}><Text style={styles.badgeT}>Mais escolhido</Text></View></View>
                    : <View style={[styles.badge, styles.badgeM]}><Text style={styles.badgeT}>Mais escolhido</Text></View>) : null}
                  <View style={wide ? { alignItems: "center", gap: 2, flexGrow: 1 } : { gap: spacing.xs }}>
                    <View style={wide ? { alignItems: "center" } : { flexShrink: 1 }}>
                      <Text style={styles.nome}>{p.nome.replace("Plano ", "")}</Text>
                      <Text style={wide ? styles.casos : styles.casosM}>{n}</Text>
                      <Text style={styles.muted}>casos completos</Text>
                      {extra ? <Text style={styles.muted} testID={`plan-extra-${k}`}>{extra}</Text> : null}
                    </View>
                    {wide ? <View style={[styles.sep, { alignSelf: "stretch" }]} /> : null}
                    {anual ? (<View style={!wide && { alignItems: "flex-end" }} testID={`plan-anual-${k}`}>
                      <View style={[styles.priceRow, !wide && { justifyContent: "flex-end" }]}><Text style={styles.mes}>12x de </Text><Text style={wide ? styles.price : styles.priceM}>{brl(Math.floor((p.anual * 100) / 12) / 100)}</Text></View>
                      <Text style={styles.muted}>Total anual {brl(p.anual)} ({parcelas(p.anual)})</Text>
                    </View>) : <View style={[styles.priceRow, !wide && { justifyContent: "flex-end" }]}><Text style={wide ? styles.price : styles.priceM}>{brl(p.mensal)}</Text><Text style={styles.mes}>/mês</Text></View>}
                  </View>
                </Pressable>
              );
            })}
          </View>
          {msg ? <Text testID="plans-msg" style={[styles.lead, { color: msg.ok ? colors.success : colors.error, textAlign: "center" }]}>{msg.t}</Text> : null}
          <Text style={[styles.muted, { textAlign: "center" }]}>Mudar de plano no meio do ciclo cobra a diferença dos dias restantes.</Text>
          <Text style={[styles.muted, { textAlign: "center" }]} testID="planos-multa">Desistência em até 7 dias: valor integral de volta. Cancelamento depois de 7 dias: multa de 30% sobre o saldo não usado do plano ou dos créditos.</Text>
          {!owner ? <Text style={[styles.muted, { textAlign: "center" }]}>Só o proprietário do escritório pode escolher o plano.</Text> : (
            <Pressable testID="plans-continue" disabled={busy} onPress={() => escolher(sel)} accessibilityRole="button" style={({ pressed }) => [styles.cta, wide && { alignSelf: "center", minWidth: 300 }, (pressed || busy) && { opacity: 0.8 }]}>
              {busy ? <ActivityIndicator color={colors.onBrandPrimary} /> : <Text style={styles.ctaT}>{atual === sel ? "Manter o plano atual" : `Continuar com ${planos[sel]?.nome.replace("Plano ", "")}`}</Text>}
            </Pressable>
          )}
          <Text style={[styles.muted, { textAlign: "center" }]}>A quantidade de espaços de trabalho depende do plano contratado.</Text>
        </>)}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { gap: spacing.lg, paddingBottom: spacing.xxl, width: "100%", alignSelf: "center" },
  head: { gap: spacing.xs },
  titleRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  back: { minWidth: 44, minHeight: 44, justifyContent: "center" },
  h1: { flexShrink: 1, fontSize: 30, fontWeight: "800", color: colors.onSurface },
  lead: { fontSize: fontSize.base, color: colors.muted, lineHeight: 26 },
  err: { fontSize: fontSize.base, color: colors.error },
  empty: { gap: spacing.md },
  grid: { gap: spacing.md },
  card: { padding: spacing.lg, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border, gap: 2 },
  cardWide: { flex: 1, paddingTop: spacing.xl },
  cardOn: { borderColor: colors.brandPrimary, borderWidth: 2 },
  badge: { position: "absolute", top: spacing.md, right: spacing.md, paddingHorizontal: spacing.sm, paddingVertical: 4, borderRadius: radius.pill, backgroundColor: colors.brandTertiary, zIndex: 1 },
  toggle: { flexDirection: "row", borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, overflow: "hidden" },
  tg: { flex: 1, minHeight: 52, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  tgOn: { backgroundColor: colors.brandPrimary },
  tgT: { fontSize: fontSize.base, fontWeight: "700", color: colors.muted },
  radio: { position: "absolute", top: spacing.md, right: spacing.md, width: 24, height: 24, borderRadius: 12, borderWidth: 2, borderColor: colors.muted, backgroundColor: colors.surface, zIndex: 2 },
  radioOn: { borderColor: colors.brandPrimary, backgroundColor: colors.brandPrimary },
  badgeM: { right: 56 },
  badgeWrap: { position: "absolute", top: -16, left: 0, right: 0, alignItems: "center", zIndex: 1 },
  badgeIn: { paddingHorizontal: spacing.sm, paddingVertical: 4, borderRadius: radius.pill, backgroundColor: colors.brandTertiary },
  badgeWide: { top: -16, right: undefined, alignSelf: "center" },
  badgeT: { fontSize: 14, fontWeight: "700", color: colors.onBrandTertiary },
  nome: { fontSize: fontSize.lg, fontWeight: "700", color: colors.onSurface },
  casos: { fontSize: 72, lineHeight: 80, fontWeight: "900", color: colors.onSurface, marginTop: spacing.sm },
  casosM: { fontSize: 56, lineHeight: 62, fontWeight: "900", color: colors.onSurface },
  muted: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  sep: { height: 1, backgroundColor: colors.divider, marginVertical: spacing.md },
  priceRow: { flexDirection: "row", alignItems: "baseline", justifyContent: "center", gap: 6, flexWrap: "wrap" },
  price: { fontSize: 36, fontWeight: "800", color: colors.onSurface },
  priceM: { fontSize: 28, fontWeight: "800", color: colors.onSurface },
  mes: { fontSize: fontSize.sm, color: colors.muted },
  mobileRow: { flexDirection: "row", flexWrap: "wrap", justifyContent: "space-between", alignItems: "flex-end", gap: spacing.sm, marginTop: spacing.xs },
  cta: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.lg },
  ctaT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  ghost: { minHeight: 56, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.onSurface, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  ghostT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
});
