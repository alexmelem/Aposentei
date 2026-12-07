import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";

const brl = (v: number) => `R$ ${v.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const CICLOS: [string, string][] = [["mensal", "Mensal"], ["trimestral", "Trimestral"], ["semestral", "Semestral"], ["anual", "Anual"]];
const FORMAS: [string, string][] = [["PIX", "Pix"], ["BOLETO", "Boleto"], ["CREDIT_CARD", "Cartão"]];

/** Recorrente do consumidor: todos os serviços pagos do consumidor, com os mesmos descontos por ciclo dos profissionais. */
export default function IlimitadoConsumidor() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { user } = useAuth() as any;
  const [info, setInfo] = useState<any>(null);
  const [ciclo, setCiclo] = useState("anual");
  const [forma, setForma] = useState("PIX");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [servs, setServs] = useState<any[]>([]);
  const [marc, setMarc] = useState<string[]>([]);
  useFocusEffect(useCallback(() => {
    api<any>("/consumidor/ilimitado").then(setInfo).catch(() => setInfo(false));
    // serviços pagos avulsos do consumidor, para comparar com o plano
    api<any>("/catalogo?perfil=consumidor").then((r) => {
      const it = (r.itens || []).filter((i: any) => i.modelo === "avulso" && i.preco_centavos > 0);
      setServs(it); setMarc((m) => (m.length ? m : it.slice(0, 3).map((i: any) => i.slug)));
    }).catch(() => {});
  }, [user]));
  const c = info?.plano?.ciclos.find((x: any) => x.ciclo === ciclo);
  const avulso = servs.filter((i) => marc.includes(i.slug)).reduce((t, i) => t + i.preco_centavos / 100, 0);
  const economia = c ? avulso - c.total : 0;
  const assinar = async () => {
    if (!user) { await AsyncStorage.setItem("apos_login", "/ilimitado"); router.push({ pathname: "/(auth)/pin", params: { modo: "criar" } } as any); return; }
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>("/consumidor/ilimitado/pedido", { method: "POST", body: JSON.stringify({ ciclo, forma }) });
      if (r.status === "pago") setMsg({ ok: true, t: "Plano ativado sem custo (conta interna)." });
      else if (r.invoice_url) { setMsg({ ok: true, t: "Abrimos a página de pagamento. O plano começa quando o pagamento cair." }); Linking.openURL(r.invoice_url); }
      else setMsg({ ok: true, t: "Pedido criado. A equipe envia o link de pagamento." });
      api<any>("/consumidor/ilimitado").then(setInfo).catch(() => {});
    } catch (e: any) {
      const m = String(e?.message || "");
      setMsg({ ok: false, t: m === "cpf_obrigatorio" ? "Cadastre seu CPF em Conta para assinar." : m.includes("SV-02") ? "Seu plano Recorrente já está ativo." : "Não foi possível criar o pedido agora." });
    } finally { setBusy(false); }
  };
  return (
    <View style={s.root}>
      <ScreenHeader title="Plano Recorrente" />
      {info === null ? <ActivityIndicator style={{ marginTop: spacing.xl }} color={colors.brandPrimary} /> : info === false ? <Text style={[s.d, { padding: spacing.lg }]}>Não foi possível carregar o plano.</Text> : (
        <ScrollView contentContainerStyle={[s.scroll, { paddingBottom: insets.bottom + spacing.xl }]}>
          <Text style={s.h1} accessibilityRole="header">{info.plano.nome}</Text>
          <Text style={s.body}>Todos os serviços pagos para você: relatórios, simulação, revisão, recurso, perícia, isenção de IR, restituição, guia e planejamento, sem pagar por serviço.</Text>
          <Text style={s.d} testID="ilim-limite">O Recorrente libera qualquer serviço pago para você. Pelo uso de dados no processamento com IA, vale para até {info.plano.limite_mes} serviços diferentes por mês; o limite zera todo mês. Depois disso, o serviço pode ser comprado avulso.</Text>
          {info.ativo ? <Text style={[s.body, { color: colors.success, fontWeight: "800" }]} testID="ilim-ativo">Seu plano Recorrente está ativo{info.pedido?.pago_ate ? ` até ${new Date(info.pedido.pago_ate).toLocaleDateString("pt-BR")}` : ""}.</Text> : (<>
            {info.pedido && ["aguardando_pagamento", "aguardando_link"].includes(info.pedido.status) ? (
              <View style={[s.box, { borderColor: colors.warning }]} testID="ilim-aberto">
                <Text style={s.body}>Você tem um pedido em aberto: {info.pedido.nome}.</Text>
                {info.pedido.invoice_url ? <Pressable testID="ilim-aberto-pagar" onPress={() => Linking.openURL(info.pedido.invoice_url)} style={s.cta} accessibilityRole="button"><Text style={s.ctaT}>Pagar o pedido em aberto</Text></Pressable>
                  : <Text style={s.d}>A equipe envia o link de pagamento.</Text>}
              </View>
            ) : null}
            <View style={s.toggle} accessibilityRole="radiogroup">
              {CICLOS.map(([k, t]) => (
                <Pressable key={k} testID={`ilim-ciclo-${k}`} onPress={() => setCiclo(k)} accessibilityRole="radio" accessibilityState={{ checked: ciclo === k }} style={[s.tg, ciclo === k && s.tgOn]}>
                  <Text style={[s.tgT, ciclo === k && { color: colors.onBrandPrimary }]}>{t}</Text>
                </Pressable>
              ))}
            </View>
            {c ? (
              <View style={s.box} testID="ilim-preco">
                <Text style={s.preco}>{brl(c.por_mes)}<Text style={s.d}> /mês</Text></Text>
                <Text style={s.d}>{c.meses > 1 ? `${brl(c.total)} a cada ${c.meses} meses · ${c.desconto}% de desconto` : "Preço de tabela, sem compromisso"}</Text>
              </View>
            ) : null}
            {servs.length ? (
              <View style={s.box} testID="ilim-comparar">
                <Text style={s.lbl}>Compare: marque os serviços que você pretende usar no período</Text>
                {servs.map((i) => {
                  const on = marc.includes(i.slug);
                  return (
                    <Pressable key={i.slug} testID={`ilim-comp-${i.slug}`} onPress={() => setMarc(on ? marc.filter((x) => x !== i.slug) : [...marc, i.slug])}
                      accessibilityRole="checkbox" accessibilityState={{ checked: on }} style={s.linha}>
                      <View style={[s.chk, on && s.chkOn]}>{on ? <Text style={{ color: colors.onBrandPrimary, fontWeight: "800" }}>✓</Text> : null}</View>
                      <Text style={[s.d, { flex: 1, color: colors.onSurface }]}>{i.nome}</Text>
                      <Text style={s.v}>{brl(i.preco_centavos / 100)}</Text>
                    </Pressable>
                  );
                })}
                <View style={s.sep} />
                <View style={s.linha}><Text style={[s.d, { flex: 1 }]}>Pagando cada serviço</Text><Text style={s.v} testID="ilim-comp-avulso">{brl(avulso)}</Text></View>
                {c ? <View style={s.linha}><Text style={[s.d, { flex: 1 }]}>No Recorrente ({ciclo}, {c.meses} {c.meses > 1 ? "meses" : "mês"})</Text><Text style={s.v} testID="ilim-comp-plano">{brl(c.total)}</Text></View> : null}
                {c && marc.length ? (
                  <Text style={[s.body, { fontWeight: "800", color: economia > 0 ? colors.success : colors.onSurface }]} testID="ilim-comp-resultado">
                    {economia > 0 ? `Você economiza ${brl(economia)} com o Recorrente.` : `Para esses serviços, pagar cada um sai ${brl(-economia)} mais barato. O Recorrente compensa se você usar mais serviços no período.`}
                  </Text>
                ) : null}
              </View>
            ) : null}
            <Text style={s.lbl}>Forma de pagamento</Text>
            <View style={s.toggle} accessibilityRole="radiogroup">
              {FORMAS.map(([k, t]) => (
                <Pressable key={k} testID={`ilim-forma-${k}`} onPress={() => setForma(k)} accessibilityRole="radio" accessibilityState={{ checked: forma === k }} style={[s.tg, forma === k && s.tgOn]}>
                  <Text style={[s.tgT, forma === k && { color: colors.onBrandPrimary }]}>{t}</Text>
                </Pressable>
              ))}
            </View>
            <Pressable testID="ilim-assinar" disabled={busy} onPress={assinar} accessibilityRole="button" style={({ pressed }) => [s.cta, (pressed || busy) && { opacity: 0.7 }]}>
              <Text style={s.ctaT}>{user ? `Assinar · ${c ? brl(c.total) : ""}` : "Criar conta para assinar"}</Text>
            </Pressable>
            <Text style={s.d}>Renova sozinho a cada ciclo. Desistência em até 7 dias: valor integral de volta.</Text>
          </>)}
          {msg ? <Text testID="ilim-msg" style={[s.body, { color: msg.ok ? colors.success : colors.error }]}>{msg.t}</Text> : null}
        </ScrollView>
      )}
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { gap: spacing.md, padding: spacing.lg, width: "100%", maxWidth: 640, alignSelf: "center" },
  h1: { fontSize: 26, lineHeight: 34, fontWeight: "800", color: colors.onSurface },
  body: { fontSize: fontSize.base, lineHeight: 24, color: colors.onSurface },
  d: { fontSize: fontSize.sm, lineHeight: 20, color: colors.muted, fontWeight: "400" },
  lbl: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  box: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  preco: { fontSize: 30, fontWeight: "800", color: colors.onSurface },
  toggle: { flexDirection: "row", flexWrap: "wrap", borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, overflow: "hidden" },
  tg: { flexGrow: 1, flexBasis: "25%", minHeight: 52, paddingHorizontal: spacing.xs, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  tgOn: { backgroundColor: colors.brandPrimary },
  tgT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  linha: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 44 },
  v: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  chk: { width: 26, height: 26, borderRadius: 6, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  chkOn: { backgroundColor: colors.brandPrimary },
  sep: { height: 1, backgroundColor: colors.border, marginVertical: spacing.xs },
  cta: { minHeight: 56, borderRadius: radius.md, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  ctaT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary },
});
