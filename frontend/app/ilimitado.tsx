import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Platform, Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions } from "react-native";
import { useFocusEffect, useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { PixAutoQr } from "@/src/components/PixAutoQr";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { useAuth } from "@/src/utils/auth";
import { AssinarLoja } from "@/src/components/AssinarLoja";
import { SemCompraIos } from "@/src/components/SemCompraIos";
import { compraApple, modoCompra } from "@/src/utils/compras";
import { abrirPagamento } from "@/src/utils/pagamento";

const brl = (v: number) => `R$ ${v.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const CICLOS: [string, string][] = [["mensal", "Mensal"], ["semestral", "Semestral −10%"], ["anual", "Anual −20%"]];
const FORMAS: [string, string][] = [["PIX_AUTOMATICO", "Pix Automático"], ["PIX", "Pix"], ["BOLETO", "Boleto"], ["CREDIT_CARD", "Cartão"]];

/** Assinatura do consumidor: todos os serviços pagos do consumidor, com os mesmos descontos por ciclo dos profissionais. */
function IlimitadoConsumidorTela() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { user } = useAuth() as any;
  const [info, setInfo] = useState<any>(null);
  const [ciclo, setCiclo] = useState("anual");
  const [forma, setForma] = useState("PIX");
  const [pixAuto, setPixAuto] = useState<{ payload?: string; imagem?: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [servs, setServs] = useState<any[]>([]);
  const [marc, setMarc] = useState<string[]>([]);
  useFocusEffect(useCallback(() => {
    api<any>("/consumidor/ilimitado").then(setInfo).catch(() => setInfo(false));
    // serviços pagos avulsos do consumidor, para comparar com o plano
    api<any>("/catalogo?perfil=consumidor").then((r) => {
      const it = (r.itens || []).filter((i: any) => i.modelo === "avulso");
      setServs(it); setMarc((m) => (m.length ? m : it.slice(0, 3).map((i: any) => i.slug)));
    }).catch(() => {});
  }, []));
  const { width } = useWindowDimensions();
  const [plano, setPlano] = useState("ilim_consumidor_inter");
  const pSel = (info?.planos || []).find((p: any) => p.plano === plano) || info?.plano;
  const c = pSel?.ciclos.find((x: any) => x.ciclo === ciclo);
  const comprarCreditos = async (creditos: number) => {
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>("/consumidor/ilimitado/creditos", { method: "POST", body: JSON.stringify({ creditos, forma }) });
      if (r.invoice_url) abrirPagamento(r.invoice_url);
      setMsg({ ok: true, t: r.status === "pago" ? "Créditos adicionados." : "Abrimos o pagamento. Os créditos entram assim que for confirmado." });
      api<any>("/consumidor/ilimitado").then(setInfo).catch(() => {});
    } catch (e: any) { let t = "Não foi possível comprar agora."; try { t = JSON.parse(e.message).texto || t; } catch {} setMsg({ ok: false, t: String(e?.message) === "cpf_obrigatorio" ? "Cadastre seu CPF em Conta para comprar." : t }); }
    finally { setBusy(false); }
  };
  const usaCred = servs.filter((i) => marc.includes(i.slug)).reduce((t, i) => t + (i.creditos_ia ?? 1), 0);  // 1 crédito por serviço que usa IA
  const limPlano = (info?.planos || []).find((p: any) => p.plano === plano)?.limite_mes ?? 0;
  const assinar = async () => {
    if (!user) { await AsyncStorage.setItem("apos_login", "/ilimitado"); router.push({ pathname: "/(auth)/pin", params: { modo: "criar" } } as any); return; }
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>("/consumidor/ilimitado/pedido", { method: "POST", body: JSON.stringify({ plano, ciclo, forma }) });
      if (r.status === "pago") setMsg({ ok: true, t: "Assinatura ativada sem custo (conta interna)." });
      else if (r.pix_copia_cola) { setPixAuto({ payload: r.pix_copia_cola, imagem: r.pix_qr }); setMsg({ ok: true, t: "Pague o Pix abaixo e autorize no app do banco. A assinatura começa quando o pagamento cair." }); }
      else if (r.invoice_url) { setMsg({ ok: true, t: "Abrimos a página de pagamento. A assinatura começa quando o pagamento cair." }); abrirPagamento(r.invoice_url); }
      else setMsg({ ok: true, t: "Pedido criado. A equipe envia o link de pagamento." });
      api<any>("/consumidor/ilimitado").then(setInfo).catch(() => {});
    } catch (e: any) {
      const m = String(e?.message || "");
      setMsg({ ok: false, t: m === "cpf_obrigatorio" ? "Cadastre seu CPF em Conta para assinar." : m.includes("SV-02") ? "Sua assinatura já está ativa." : "Não foi possível criar o pedido agora." });
    } finally { setBusy(false); }
  };
  return (
    <View style={s.root}>
      <ScreenHeader title="Assinatura" />
      {info === null ? <ActivityIndicator style={{ marginTop: spacing.xl }} color={colors.brandPrimary} /> : info === false ? <Text style={[s.d, { padding: spacing.lg }]}>Não foi possível carregar o plano.</Text> : (
        <ScrollView contentContainerStyle={[s.scroll, { paddingBottom: insets.bottom + spacing.xl }]}>
          <Text style={s.h1} accessibilityRole="header">Assinaturas para você</Text>
          {Platform.OS === "android" && !info.ativo ? (
            <Pressable testID="ilim-google-play" onPress={() => router.push("/assinar-loja" as any)} style={{ minHeight: 48, justifyContent: "center" }} accessibilityRole="button">
              <Text style={[s.body, { color: colors.brandPrimary, fontWeight: "800", textDecorationLine: "underline" }]}>Prefere pagar pelo Google Play? Toque aqui</Text>
            </Pressable>
          ) : null}
          <Text style={s.body}>Todos os serviços pagos ficam liberados: relatórios, simulação, revisão, recurso, perícia, isenção de IR, restituição, guia e planejamento. Cada serviço que usa IA gasta 1 crédito; os de cálculo não gastam. Os créditos renovam todo mês e não acumulam.</Text>
          {info.desconto_retorno ? <Text style={[s.body, { color: colors.success, fontWeight: "800" }]} testID="ilim-desconto-retorno">Que bom ter você de volta! Assinando agora, a primeira mensalidade sai com {info.desconto_retorno}% de desconto.</Text> : null}
          <Text style={s.d} testID="ilim-limite">Básico: 5 créditos por mês. Intermediário: 10. Pró: 20. Acabou? Compre um pacote: {((info.planos || [])[0]?.pacotes_uso || []).map((x: any) => `${x.creditos} créditos por R$ ${Number(x.valor).toFixed(2).replace(".", ",")}`).join(", ")}.</Text>
          {info.ativo ? (<>
            <Text style={[s.body, { color: colors.success, fontWeight: "800" }]} testID="ilim-ativo">Sua assinatura {info.uso?.plano ? (info.planos || []).find((p: any) => p.plano === info.uso.plano)?.nome?.replace("Assinatura ", "") : ""} está ativa{info.pedido?.pago_ate ? ` até ${new Date(info.pedido.pago_ate).toLocaleDateString("pt-BR")}` : ""}.</Text>
            {info.uso ? (
              <View style={s.box} testID="ilim-uso">
                <Text style={s.body}>Créditos do mês: {info.uso.usados} usados de {info.uso.limite}{info.uso.extras ? ` (${info.uso.extras} adicionais)` : ""} · restam {info.uso.restante}</Text>
                <Text style={s.lbl}>Comprar créditos adicionais</Text>
                <View style={s.toggle}>
                  {((info.planos || []).find((p: any) => p.plano === info.uso.plano)?.pacotes_uso || []).map((pc: any) => (
                    <Pressable key={pc.creditos} testID={`ilim-pacote-${pc.creditos}`} disabled={busy} onPress={() => comprarCreditos(pc.creditos)} style={s.tg} accessibilityRole="button">
                      <Text style={s.tgT}>+{pc.creditos} · {brl(pc.valor)}</Text>
                    </Pressable>
                  ))}
                </View>
              </View>
            ) : null}
          </>) : (<>
            <View style={{ gap: spacing.sm, flexDirection: width >= 760 ? "row" : "column" }} accessibilityRole="radiogroup" testID="ilim-planos">
              {(info.planos || [info.plano]).map((p: any) => (
                <Pressable key={p.plano} testID={`ilim-plano-${p.plano}`} onPress={() => setPlano(p.plano)} accessibilityRole="radio" accessibilityState={{ checked: plano === p.plano }} style={[s.box, { minHeight: 56, alignItems: "flex-start" }, width >= 760 && { flex: 1, minHeight: 96 }, plano === p.plano && s.tgOn]}>
                  <Text style={[s.tgT, plano === p.plano && { color: colors.onBrandPrimary }]}>{p.nome.replace("Assinatura ", "")} · {brl(p.tabela_mensal)}/mês</Text>
                  <Text style={[s.d, plano === p.plano && { color: colors.onBrandPrimary }]}>{p.limite_mes} créditos por mês</Text>
                </Pressable>
              ))}
            </View>
            {info.pedido && ["aguardando_pagamento", "aguardando_link"].includes(info.pedido.status) ? (
              <View style={[s.box, { borderColor: colors.warning }]} testID="ilim-aberto">
                <Text style={s.body}>Você tem um pedido em aberto: {info.pedido.nome}.</Text>
                {info.pedido.invoice_url ? <Pressable testID="ilim-aberto-pagar" onPress={() => abrirPagamento(info.pedido.invoice_url)} style={s.cta} accessibilityRole="button"><Text style={s.ctaT}>Pagar o pedido em aberto</Text></Pressable>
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
                {ciclo !== "anual" && pSel?.ciclos ? <Text style={[s.d, { color: colors.success, fontWeight: "700" }]} testID="ilim-reforco-anual">No anual, você paga {brl(pSel.ciclos.find((x: any) => x.ciclo === "anual").por_mes)} por mês e economiza {brl((pSel.tabela_mensal - pSel.ciclos.find((x: any) => x.ciclo === "anual").por_mes) * 12)} no ano (20% de desconto).</Text> : null}
                <Text style={s.d}>{c.meses > 1 ? `${brl(c.total)} a cada ${c.meses} meses · ${c.desconto}% de desconto` : "Preço de tabela, sem compromisso"}</Text>
              </View>
            ) : null}
            {servs.length ? (
              <View style={s.box} testID="ilim-comparar">
                <Text style={s.lbl}>Marque os serviços que pretende usar no mês: cada um que usa IA gasta 1 crédito</Text>
                {servs.map((i) => {
                  const on = marc.includes(i.slug);
                  return (
                    <Pressable key={i.slug} testID={`ilim-comp-${i.slug}`} onPress={() => setMarc(on ? marc.filter((x) => x !== i.slug) : [...marc, i.slug])}
                      accessibilityRole="checkbox" accessibilityState={{ checked: on }} style={s.linha}>
                      <View style={[s.chk, on && s.chkOn]}>{on ? <Text style={{ color: colors.onBrandPrimary, fontWeight: "800" }}>✓</Text> : null}</View>
                      <Text style={[s.d, { flex: 1, color: colors.onSurface }]}>{i.nome}</Text>
                      <Text style={s.v}>{i.creditos_ia === 0 ? "sem crédito" : "1 crédito"}</Text>
                    </Pressable>
                  );
                })}
                <View style={s.sep} />
                <Text style={[s.body, { fontWeight: "800", color: usaCred <= limPlano ? colors.success : colors.warning }]} testID="ilim-comp-resultado">
                  {usaCred <= limPlano ? `Você usaria ${usaCred} de ${limPlano} créditos do mês: este plano cobre.` : `Você usaria ${usaCred} créditos e este plano tem ${limPlano}: escolha um plano maior ou compre um pacote adicional.`}
                </Text>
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
          <PixAutoQr payload={pixAuto?.payload || info?.pedido?.pix_copia_cola} imagem={pixAuto?.imagem || info?.pedido?.pix_qr} />
        </ScrollView>
      )}
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { gap: spacing.md, padding: spacing.lg, width: "100%", maxWidth: 1800, alignSelf: "center" },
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

/** iPhone: Compra no App com a Apple ou Asaas, conforme a regra da Apple; Android e web: Asaas. */
export default function IlimitadoConsumidor() {
  // iPhone: Compra no App com a Apple ou Asaas (regra da Apple no Brasil); Android e web: Asaas completo (Pix, boleto, cartão)
  return compraApple() ? <AssinarLoja /> : modoCompra() === "nenhum" ? <SemCompraIos titulo="Assinatura" rota="ilimitado" /> : <IlimitadoConsumidorTela />;
}
