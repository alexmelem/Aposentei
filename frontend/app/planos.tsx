import { useCallback, useEffect, useRef, useState } from "react";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View, useWindowDimensions } from "react-native";
import { useFocusEffect, useLocalSearchParams, useRouter } from "expo-router";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { compraNoApp } from "@/src/utils/compras";
import { SemCompraIos } from "@/src/components/SemCompraIos";
import { abrirPagamento } from "@/src/utils/pagamento";
import { ComparativoPlanos } from "@/src/components/planos/ComparativoPlanos";
import { CodigoIndicacao } from "@/src/components/CodigoIndicacao";

const brl = (v: number) => `R$ ${v.toLocaleString("pt-BR", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
const CICLOS: [string, string][] = [["mensal", "Mensal"], ["semestral", "Semestral −10%"], ["anual", "Anual −20%"]];

/** Assinaturas do perfil (planilha v9): quatro ciclos com desconto crescente, usuários extras e marca própria sempre mensais. */
function PlanosTela() {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { width } = useWindowDimensions();
  const wide = width >= 820;
  const { office, nivel } = useLocalSearchParams<{ office?: string; nivel?: string }>();  // nivel=inter: vem do aviso do CRM, já escolhe o Intermediário
  const [oid, setOid] = useState<string | null>(office || null);
  const [planos, setPlanos] = useState<any[] | null>(null);
  const [owner, setOwner] = useState(false);
  const [sub, setSub] = useState<any>(null);
  const [iaPreco, setIaPreco] = useState(49.9);
  const [marcaPreco, setMarcaPreco] = useState(49.9);
  const [tol, setTol] = useState(5);
  const [sel, setSel] = useState<string | null>(null);
  const [ciclo, setCiclo] = useState("anual");
  const cicloIni = useRef(false);
  const [extras, setExtras] = useState(0);
  const [marca, setMarca] = useState(false);
  const [ia, setIa] = useState(false);
  const [folha, setFolha] = useState(false);
  const [folhaPreco, setFolhaPreco] = useState<number | null>(null);
  const [peca, setPeca] = useState(false);
  const [pecaPreco, setPecaPreco] = useState<number | null>(null);
  const [pagar, setPagar] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [semEscritorio, setSemEscritorio] = useState(false);

  useFocusEffect(useCallback(() => {
    (async () => {
      try {
        const id = office || (await api<any[]>("/offices/mine"))[0]?.office_id;
        if (!id) { setSemEscritorio(true); return; }
        setOid(id);
        const h = { headers: { "X-Office-Id": id } };
        const [b, m] = await Promise.all([api<any>("/office/billing", h), api<any>("/office/members", h).catch(() => null)]);
        const ps = b.catalogo.ilimitados || [];
        setPlanos(ps); setSub(b.assinatura || null); setOwner(m?.role === "proprietario");
        setMarcaPreco(b.catalogo.marca_propria || 49.9); setIaPreco(b.catalogo.ia_preco ?? 49.9); setFolhaPreco(b.catalogo.folha ?? null); setPecaPreco(b.catalogo.peca ?? null); setTol(b.catalogo.tolerancia_dias_uteis || 5);
        const atual = ps.find((x: any) => x.plano === b.assinatura?.plano)?.plano;
        const pedido = nivel ? ps.find((x: any) => x.plano.endsWith(`_${nivel}`))?.plano : null;
        setSel((x) => x || pedido || atual || ps[ps.length - 1]?.plano || null);
        const cicloAtual = b.assinatura?.status === "ativa" ? b.assinatura?.periodicidade : null;  // troca de plano no mesmo ciclo que já paga
        if (cicloAtual && CICLOS.some(([k]) => k === cicloAtual) && !cicloIni.current) setCiclo(cicloAtual);
        cicloIni.current = true;  // só na primeira abertura: não desfaz o ciclo escolhido à mão  // o plano atual ou o de mais usuários do perfil
      } catch { setMsg({ ok: false, t: "Não foi possível carregar os planos. Tente de novo." }); }
    })();
  }, [office, nivel]));

  const p = planos?.find((x) => x.plano === sel);
  const c = p?.ciclos.find((x: any) => x.ciclo === ciclo);
  const proInclui = !!sel?.endsWith("_pro");  // no Pró, marca própria e peças já vêm incluídas
  const adicionais = p ? extras * p.assento_extra + (marca && !proInclui ? marcaPreco : 0) + (ia ? iaPreco : 0) + (folha && folhaPreco ? folhaPreco : 0) + (peca && pecaPreco && !proInclui ? pecaPreco : 0) : 0;
  const [soAdic, setSoAdic] = useState(false);  // assinante: compra só usuários extras ou marca própria
  const ativo = (!!sub?.ilimitado && sub?.status === "ativa" && planos?.some((x) => x.plano === sub?.plano)) || (!!sub?.conta && sub?.status === "ativa");  // assinatura de outro espaço da conta também vale aqui
  // troca no meio do ciclo: os dias que sobram do plano atual viram desconto (só para plano maior ou ciclo mais longo)
  const [troca, setTroca] = useState<any>(null);
  useEffect(() => {
    setTroca(null);
    if (!ativo || !oid || !sel) return;
    api<any>(`/office/billing/troca?plano=${sel}&ciclo=${ciclo}`, { headers: { "X-Office-Id": oid } }).then(setTroca).catch(() => setTroca(null));
  }, [ativo, oid, sel, ciclo]);
  const bloqTroca = !!troca?.troca && !troca.permitida;
  const pedir = async (forma: string) => {
    if (!oid || !p) return;
    setBusy(true); setMsg(null);
    try {
      const r = await api<any>("/office/billing/orders", { method: "POST", headers: { "X-Office-Id": oid }, body: JSON.stringify({ plano: soAdic ? null : p.plano, periodicidade: soAdic ? "mensal" : ciclo, assentos_extra: extras, marca_propria: marca, ia, folha, peca, pacote_creditos: 0, forma }) });
      setPagar(false);
      setMsg({ ok: true, t: r.isento ? "Plano ativado sem custo (conta interna)." : r.status === "pago" ? "Troca feita: o saldo do plano atual pagou o novo, que já está ativo." : r.invoice_url ? "Pedido criado. Abrimos a página de pagamento." : "Pedido criado. A equipe envia o link de pagamento." });
      if (r.invoice_url) abrirPagamento(r.invoice_url);
    } catch (e: any) {
      const ERR: Record<string, string> = { peca_exige_recorrente: "As peças judiciais são adicional da Assinatura: escolha um plano.", peca_ja_ativa: "O adicional de peças já está ativo.",
        folha_exige_recorrente: "A folha é adicional da Assinatura: escolha um plano.", folha_ja_ativa: "O adicional da folha já está ativo.", troca_nao_permitida: "Plano menor ou ciclo mais curto só na renovação." };
      setMsg({ ok: false, t: ERR[String(e?.message)] || "Não foi possível criar o pedido agora." });
    }
    finally { setBusy(false); }
  };

  return (
    <View style={styles.root} testID="plans-screen">
      <ScrollView contentContainerStyle={[styles.scroll, { paddingTop: insets.top + spacing.md, paddingHorizontal: wide ? spacing.xl : spacing.lg, maxWidth: wide ? 1100 : 640 }]}>
        <View style={styles.titleRow}>
          <Pressable testID="header-back" onPress={() => (router.canGoBack() ? router.back() : router.replace("/(tabs)/profile" as any))} accessibilityRole="button" accessibilityLabel="Voltar" hitSlop={10} style={styles.back}>
            <MaterialCommunityIcons name="arrow-left" size={28} color={colors.onSurface} />
          </Pressable>
          <Text style={styles.h1} accessibilityRole="header">Escolha seu plano</Text>
        </View>
        <Text style={styles.lead}>Assinatura: acesso a qualquer serviço do seu perfil, sem cobrar por serviço. Quanto maior o ciclo, maior o desconto.</Text>
        <Text style={styles.muted} testID="planos-uso-justo">Cada serviço que usa IA gasta 1 crédito da franquia do mês (não acumula): veja o número em cada plano. Notas fiscais e declarações também têm franquia; acima dela, o excedente nunca passa do valor do plano seguinte.{((planos || [])[0]?.pacotes_uso || []).length ? ` Acabou? Pacotes de ${((planos || [])[0]?.pacotes_uso || []).map((x: any) => `${x.creditos} créditos por ${brl(x.valor)}`).join(", ")}.` : ""}</Text>
        <Text style={styles.muted} testID="planos-crm">Serviços vendidos só pela assinatura (sem compra avulsa). O CRM vem incluído no Intermediário, no Pró e no Volume. Adicionais (marca própria, IA por conversa, folha de pagamento e peças judiciais): R$ 49,90 por mês cada.</Text>
        <CodigoIndicacao />
        {planos?.length ? <ComparativoPlanos planos={planos} sel={sel} atual={sub?.plano} adicional={marcaPreco} onEscolher={(x) => { setSel(x); setSoAdic(false); }} /> : null}

        {sub?.bloqueado ? <Text style={[styles.lead, { color: colors.error, fontWeight: "700" }]} testID="plans-bloqueado">Uso dos serviços bloqueado por atraso. Pague a cobrança em aberto para desbloquear na hora.</Text> : null}
        {sub?.aviso_cobranca?.invoice_url ? (
          <Pressable testID="plans-pagar-aberto" onPress={() => abrirPagamento(sub.aviso_cobranca.invoice_url)} style={styles.cta} accessibilityRole="button"><Text style={styles.ctaT}>Pagar a cobrança em aberto</Text></Pressable>
        ) : null}

        {semEscritorio ? (
          <View style={{ gap: spacing.md }}>
            <Text style={styles.lead}>Para você e sua família, assine pelo plano pessoal. Para escritório, contabilidade ou empresa, crie o seu espaço e escolha o plano.</Text>
            <Pressable testID="plans-go-pessoal" style={styles.cta} onPress={() => router.push("/ilimitado" as any)}><Text style={styles.ctaT}>Assinar para mim ou minha família</Text></Pressable>
            <Pressable testID="plans-go-office" style={styles.cta} onPress={() => router.push("/escritorio" as any)}><Text style={styles.ctaT}>Criar meu espaço profissional</Text></Pressable>
          </View>
        ) : !planos ? (msg ? <Text style={styles.err}>{msg.t}</Text> : <ActivityIndicator color={colors.brandPrimary} style={{ marginTop: spacing.xl }} />) : pagar && p && c ? (
          <View style={{ gap: spacing.md }} testID="plans-pagamento">
            <Text style={styles.nome}>Como você quer pagar o {p.nome}?</Text>
            <Text style={styles.lead} testID="plans-pagamento-valor">{soAdic ? `Adicionais: ${brl(adicionais)} por mês` : troca?.troca ? `Troca de plano: ${brl(troca.a_pagar)} (já com ${brl(troca.credito)} de desconto)` : `Plano ${CICLOS.find(([k]) => k === ciclo)?.[1].split(" ")[0].toLowerCase()}: ${brl(c.total)}`}{!soAdic && adicionais ? ` + adicionais ${brl(adicionais)} por mês` : ""}. {soAdic ? "Entram" : "O plano começa"} quando o pagamento for confirmado.</Text>
            {[["PIX", "Pix", "Confirmação em minutos"], ["BOLETO", "Boleto", "Compensa em até 3 dias úteis"], ["CREDIT_CARD", "Cartão de crédito", "Confirmação imediata"]].map(([f, t, d]) => (
              <Pressable key={f} testID={`plans-forma-${f}`} disabled={busy} onPress={() => pedir(f)} accessibilityRole="button" style={({ pressed }) => [styles.card, { flexDirection: "row", alignItems: "center", minHeight: 72 }, pressed && styles.cardOn]}>
                <View style={{ flex: 1 }}><Text style={styles.nome}>{t}</Text><Text style={styles.muted}>{d}</Text></View>
                <MaterialCommunityIcons name="chevron-right" size={26} color={colors.muted} />
              </Pressable>
            ))}
            {busy ? <ActivityIndicator color={colors.brandPrimary} /> : null}
            <Pressable testID="plans-pagamento-voltar" onPress={() => setPagar(false)} style={styles.ghost} accessibilityRole="button"><Text style={styles.ghostT}>Voltar aos planos</Text></Pressable>
          </View>
        ) : (<>
          <View style={styles.toggle} testID="plans-ciclo" accessibilityRole="radiogroup">
            {CICLOS.map(([k, t]) => (
              <Pressable key={k} testID={`plans-ciclo-${k}`} onPress={() => setCiclo(k)} accessibilityRole="radio" accessibilityState={{ checked: ciclo === k }} style={[styles.tg, ciclo === k && styles.tgOn]}>
                <Text style={[styles.tgT, ciclo === k && { color: colors.onBrandPrimary }]}>{t}</Text>
              </Pressable>
            ))}
          </View>
          <View style={[styles.grid, wide && { flexDirection: "row" }]}>
            {planos.map((x) => {
              const on = sel === x.plano;
              const cc = x.ciclos.find((y: any) => y.ciclo === ciclo);
              return (
                <Pressable key={x.plano} testID={`plan-${x.plano}`} accessibilityRole="radio" accessibilityState={{ checked: on }} onPress={() => setSel(x.plano)} style={[styles.card, wide && { flex: 1 }, on && styles.cardOn]}>
                  <View style={[styles.radio, on && styles.radioOn]} />
                  <Text style={styles.nome}>{x.nome}{sub?.plano === x.plano ? " · atual" : ""}</Text>
                  <Text style={styles.muted}>Todos os serviços do perfil · {x.assentos} usuário{x.assentos > 1 ? "s" : ""} ao mesmo tempo</Text>
                  <View style={styles.priceRow}><Text style={styles.price} testID={`plan-preco-${x.plano}`}>{brl(cc.por_mes)}</Text><Text style={styles.muted}>/mês</Text></View>
                  {cc.meses > 1 ? <Text style={styles.muted}>{brl(cc.total)} no ciclo de {cc.meses} meses · {cc.desconto}% de desconto</Text> : <Text style={styles.muted}>Preço de tabela, sem compromisso</Text>}
                  <Text style={styles.muted} testID={`plan-limite-${x.plano}`}>{x.limite_mes} créditos de IA por mês, para usar em qualquer serviço · pacote adicional disponível</Text>
                  {x.plano.endsWith("_pro") ? <Text style={[styles.muted, { color: colors.success, fontWeight: "700" }]} testID={`plan-inclui-${x.plano}`}>Inclui marca própria (seu logo) e peças adicionais</Text> : null}
                  <Text style={styles.muted}>Usuário extra: {brl(x.assento_extra)} por mês</Text>
                </Pressable>
              );
            })}
          </View>
          {p ? (
            <View style={styles.card} testID="plans-adicionais">
              <Text style={styles.nome}>Adicionais (sempre mensais)</Text>
              <View style={styles.row}>
                <Text style={[styles.lead, { flex: 1 }]}>Usuários extras ({brl(p.assento_extra)} cada)</Text>
                <Pressable testID="plans-extra-menos" onPress={() => setExtras(Math.max(0, extras - 1))} style={styles.step} accessibilityRole="button" accessibilityLabel="Menos um usuário"><Text style={styles.stepT}>−</Text></Pressable>
                <Text style={styles.nome} testID="plans-extra-n">{extras}</Text>
                <Pressable testID="plans-extra-mais" onPress={() => setExtras(Math.min(50, extras + 1))} style={styles.step} accessibilityRole="button" accessibilityLabel="Mais um usuário"><Text style={styles.stepT}>+</Text></Pressable>
              </View>
              {proInclui ? <Text style={[styles.muted, { color: colors.success, fontWeight: "700" }]} testID="plans-pro-inclui">Marca própria e peças adicionais já incluídas no Pró.</Text> : null}
              {proInclui ? null : <Pressable testID="plans-marca" onPress={() => setMarca(!marca)} style={styles.row} accessibilityRole="checkbox" accessibilityState={{ checked: marca }}>
                <View style={[styles.box, marca && styles.radioOn]}>{marca ? <MaterialCommunityIcons name="check" size={18} color={colors.onBrandPrimary} /> : null}</View>
                <Text style={[styles.lead, { flex: 1 }]}>Marca própria: seu logo nos documentos e nas telas ({brl(marcaPreco)} por mês)</Text>
              </Pressable>}
              <Pressable testID="plans-ia" onPress={() => setIa(!ia)} style={styles.row} accessibilityRole="checkbox" accessibilityState={{ checked: ia }}>
                <View style={[styles.box, ia && styles.radioOn]}>{ia ? <MaterialCommunityIcons name="check" size={18} color={colors.onBrandPrimary} /> : null}</View>
                <Text style={[styles.lead, { flex: 1 }]}>Adicional de IA: use os serviços conversando com a IA, 150 conversas por mês ({brl(iaPreco)} por mês)</Text>
              </Pressable>
              {pecaPreco && !proInclui ? (sub?.peca?.ativa ? <Text style={styles.muted} testID="plans-peca-ativa">Peças judiciais: adicional ativo.</Text> : (
                <Pressable testID="plans-peca" onPress={() => setPeca(!peca)} style={styles.row} accessibilityRole="checkbox" accessibilityState={{ checked: peca }}>
                  <View style={[styles.box, peca && styles.radioOn]}>{peca ? <MaterialCommunityIcons name="check" size={18} color={colors.onBrandPrimary} /> : null}</View>
                  <Text style={[styles.lead, { flex: 1 }]}>Peças judiciais: crie as minutas das peças a partir dos fatos de cada caso ({brl(pecaPreco)} por mês)</Text>
                </Pressable>
              )) : null}
              {folhaPreco ? (sub?.folha?.ativa ? <Text style={styles.muted} testID="plans-folha-ativa">Folha de pagamento: adicional ativo.</Text> : (
                <Pressable testID="plans-folha" onPress={() => setFolha(!folha)} style={styles.row} accessibilityRole="checkbox" accessibilityState={{ checked: folha }}>
                  <View style={[styles.box, folha && styles.radioOn]}>{folha ? <MaterialCommunityIcons name="check" size={18} color={colors.onBrandPrimary} /> : null}</View>
                  <Text style={[styles.lead, { flex: 1 }]}>Folha de pagamento: empresas e funcionários sem limite, holerites, guias, documentos para a Receita e o contábil, envio ao cliente ({brl(folhaPreco)} por mês)</Text>
                </Pressable>
              )) : null}
              {ciclo !== "mensal" && adicionais ? <Text style={styles.muted}>No ciclo {ciclo}, os adicionais têm cobrança mensal separada do plano.</Text> : null}
            </View>
          ) : null}
          {msg ? <Text testID="plans-msg" style={[styles.lead, { color: msg.ok ? colors.success : colors.error }]}>{msg.t}</Text> : null}
          <Text style={styles.muted} testID="planos-bloqueio">Lembretes antes e depois do vencimento. Com mais de {tol} dias úteis de atraso, o uso dos serviços fica bloqueado até o pagamento; você continua entrando, vendo e baixando o que já fez. O desbloqueio é imediato após o pagamento.</Text>
          <Text style={styles.muted} testID="planos-multa">Desistência em até 7 dias: valor integral de volta.</Text>
          {!owner ? <Text style={styles.muted}>Só o titular do espaço pode escolher o plano.</Text> : (
            <>
            {ativo ? (
              <Pressable testID="plans-so-adicionais" disabled={!adicionais} onPress={() => { setMsg(null); setSoAdic(true); setSel(sub.plano); setPagar(true); }} accessibilityRole="button" style={[styles.ghost, { paddingHorizontal: spacing.lg }, !adicionais && { opacity: 0.5 }]}>
                <Text style={styles.ghostT}>{adicionais ? `Comprar só os adicionais · ${brl(adicionais)}/mês` : "Escolha adicionais para comprar só eles"}</Text>
              </Pressable>
            ) : null}
            {troca?.troca ? (
              <View style={[styles.card, { borderColor: troca.permitida ? colors.brandPrimary : colors.warning }]} testID="plans-troca">
                <Text style={styles.nome}>Troca de plano</Text>
                {troca.permitida ? (<>
                  <Text style={styles.lead}>De {troca.de.nome} ({troca.de.ciclo}) para {troca.para.nome} ({troca.para.ciclo}).</Text>
                  <Text style={styles.lead} testID="plans-troca-credito">Os {troca.dias_restantes} dias que sobram viram {brl(troca.credito)} de desconto{troca.dias_bonus ? ` e mais ${troca.dias_bonus} dias no plano novo` : ""}.</Text>
                  <Text style={styles.nome} testID="plans-troca-pagar">A pagar agora: {brl(troca.a_pagar)}</Text>
                  <Text style={styles.muted}>O novo plano começa assim que o pagamento cair.</Text>
                </>) : <Text style={styles.lead} testID="plans-troca-bloqueada">{troca.motivo}</Text>}
              </View>
            ) : ativo ? <Text style={styles.muted}>Pagar o mesmo plano e ciclo antes do vencimento soma o novo período ao tempo que você já pagou.</Text> : null}
            <Pressable testID="plans-continue" disabled={!p || busy || bloqTroca} onPress={() => { setMsg(null); setSoAdic(false); setPagar(true); }} accessibilityRole="button" style={({ pressed }) => [styles.cta, bloqTroca && { backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border }, pressed && { opacity: 0.8 }]}>
              <Text style={[styles.ctaT, bloqTroca && { color: colors.onSurface }]}>{bloqTroca ? "Disponível na renovação" : troca?.troca && p ? `Trocar · ${brl(troca.a_pagar)}${adicionais ? ` + ${brl(adicionais)}/mês` : ""}` : p && c ? `Continuar · ${brl(c.total)}${adicionais ? ` + ${brl(adicionais)}/mês` : ""}` : "Escolha um plano"}</Text>
            </Pressable>
            </>
          )}
        </>)}
      </ScrollView>
    </View>
  );
}

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { gap: spacing.lg, paddingBottom: spacing.xxl, width: "100%", alignSelf: "center" },
  titleRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm },
  back: { minWidth: 44, minHeight: 44, justifyContent: "center" },
  h1: { flexShrink: 1, fontSize: 30, fontWeight: "800", color: colors.onSurface },
  lead: { fontSize: fontSize.base, color: colors.muted, lineHeight: 24 },
  err: { fontSize: fontSize.base, color: colors.error },
  grid: { gap: spacing.md },
  card: { padding: spacing.lg, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border, gap: spacing.xs },
  cardOn: { borderColor: colors.brandPrimary, borderWidth: 2 },
  toggle: { flexDirection: "row", flexWrap: "wrap", borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, overflow: "hidden" },
  tg: { flexGrow: 1, flexBasis: "25%", minHeight: 52, paddingHorizontal: spacing.xs, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  tgOn: { backgroundColor: colors.brandPrimary },
  tgT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  radio: { position: "absolute", top: spacing.md, right: spacing.md, width: 24, height: 24, borderRadius: 12, borderWidth: 2, borderColor: colors.muted, backgroundColor: colors.surface },
  radioOn: { borderColor: colors.brandPrimary, backgroundColor: colors.brandPrimary },
  nome: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, paddingRight: 32 },
  muted: { fontSize: fontSize.sm, color: colors.muted, lineHeight: 22 },
  priceRow: { flexDirection: "row", alignItems: "baseline", gap: 6, marginTop: spacing.xs },
  price: { fontSize: 32, fontWeight: "800", color: colors.onSurface },
  row: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 48 },
  step: { width: 44, height: 44, borderRadius: 22, borderWidth: 1, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  stepT: { fontSize: 24, fontWeight: "800", color: colors.brandPrimary },
  box: { width: 28, height: 28, borderRadius: 6, borderWidth: 2, borderColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  cta: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.lg },
  ctaT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary, textAlign: "center" },
  ghost: { minHeight: 56, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.onSurface, alignItems: "center", justifyContent: "center", backgroundColor: colors.surface },
  ghostT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
});

/** iPhone: sem compra no app (diretriz 3.1.1 da Apple). */
export default function Planos() {
  return compraNoApp() ? <PlanosTela /> : <SemCompraIos rota="planos" titulo="Planos" />;
}
