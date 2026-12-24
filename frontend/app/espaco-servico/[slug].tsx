import { useCallback, useEffect, useRef, useState } from "react";
import { OfficialBanner } from "@/src/components/OfficialNotice";
import { IcNoServico, temIcNoServico } from "@/src/components/office/IcNoServico";
import { Simulador } from "@/src/components/servico/Simulador";
import { CorrecaoVinculos } from "@/src/components/servico/CorrecaoVinculos";
import { AnaliseEspecial } from "@/src/components/servico/AnaliseEspecial";
import { PreparoPericia } from "@/src/components/servico/PreparoPericia";
import { ActivityIndicator, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useLocalSearchParams, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { PECA_SLUGS, PecaGuiada } from "@/src/components/pecas/PecaGuiada";
import { AtrasadosNaPeca } from "@/src/components/pecas/AtrasadosNaPeca";
import { PrevDocs } from "@/src/components/servico/PrevDocs";
import { DocLampada } from "@/src/components/DocLampada";
import { Dica } from "@/src/components/ui/Dica";
import { GuiaDocs, GuiaUso } from "@/src/components/servico/GuiaUso";
import { MotorServico } from "@/src/components/servico/MotorServico";
import { PropostasLista } from "@/src/components/servico/PropostasLista";
import { compraNoApp } from "@/src/utils/compras";

// ferramenta que cobra sozinha ao gerar o resultado: sem o botão "Usar crédito" (não cobra duas vezes)
const COBRA_NA_FERRAMENTA = ["leitura-cnis-ppp", "mapa-tecnico-tempo-especial", "simulacao-aposentadoria", "simulacao-aposentadoria-trabalhador", "correcao-vinculos", "preparacao-pericia", "preparacao-pericia-trabalhador"];
const FERRAMENTA: Record<string, string> = { "correcao-vinculos": "/office-tools", "simulacao-aposentadoria": "/office-tools", "revisao-beneficio-trabalhador": "/office-tools" };
// leitura do CNIS e do PPP e mapa do tempo especial: o envio dos documentos e o preenchimento ficam no Tempo de contribuição do caso (não numa tela à parte)
const NO_TEMPO = ["leitura-cnis", "leitura-cnis-ppp", "mapa-tecnico-tempo-especial"];
type Ex = { kind: string; label: string; formato: string; obrigatorio: boolean };

/** Escritório, contábil e empresa: o serviço consome crédito; consumido, mostra o documento exigido e abre a ferramenta. */
export default function EspacoServico() {
  const router = useRouter();
  const { slug = "", cliente, caso, especie, servico } = useLocalSearchParams<{ slug: string; cliente?: string; caso?: string; especie?: string; servico?: string }>();
  const [pront, setPront] = useState<any>(null);  // balão específico: o caso já tem o Tempo e a Média que o serviço exige?
  const travado = !!(especie && pront && !pront.pronto);
  const [doCliente, setDoCliente] = useState<any>(null);  // dados do CNIS lido na ficha do cliente
  useEffect(() => { if (cliente) api<any>(`/office/clients/${cliente}/calculo-dados`).then(setDoCliente).catch(() => setDoCliente(false)); }, [cliente]);
  const [pg, setPg] = useState<any>(null);
  const [feito, setFeito] = useState<Ex[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);
  const key = useRef(`${slug}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`);
  const [outro, setOutro] = useState(false);
  const [casos, setCasos] = useState<any[]>([]);
  const [casoId, setCasoId] = useState<string | null>(null);
  const alvo = casoId;  // só depois de conferir que o caso é do cliente escolhido (a lista de casos carrega antes)
  const checar = useCallback(() => { if (especie && alvo) api<any>(`/office/cases/${alvo}/prontidao?especie=${especie}`).then(setPront).catch(() => setPront(null)); }, [especie, alvo]);
  useFocusEffect(checar);
  const [versao, setVersao] = useState(0);
  const [transfs, setTransfs] = useState<any[]>([]);
  const [transf, setTransf] = useState<string | null>(null);
  const ehPeca = PECA_SLUGS.includes(slug);
  const naFerramenta = COBRA_NA_FERRAMENTA.includes(slug) || !!pg?.motor;
  useFocusEffect(useCallback(() => {  // o caso do cliente: arquivos, leituras e relatórios ficam guardados por caso
    api<any[]>("/office/cases").then((r) => {
      setCasos(r);
      // o cliente escolhido manda: nunca fica um caso (e os documentos) de outro cliente selecionado
      const doCli = cliente ? r.filter((x) => x.client_id === cliente) : r;
      setCasoId((c) => {
        const ok = (id?: string | null) => (id && doCli.some((x) => x.case_id === id) ? id : null);
        return ok(c) || ok(caso) || (cliente || ehPeca ? doCli[0]?.case_id || null : null);
      });
    }).catch(() => {});
    if (!ehPeca) return;
    api<any[]>("/office/transferencias").then((r) => setTransfs(r.filter((t) => t.status === "vinculada" && t.itens.includes("relatorio")))).catch(() => {});
  }, [ehPeca, caso, cliente]));
  const load = useCallback(() => { api<any>(`/espaco/servico/${slug}/pagina`).then(setPg).catch(() => setPg(false)); }, [slug]);
  useFocusEffect(load);
  // já consumido nas últimas 24 h: mostra o serviço liberado e só cobra de novo se o usuário pedir "usar para outro caso"
  const recente = pg?.consumido?.at && Date.now() - new Date(pg.consumido.at).getTime() < 24 * 3600 * 1000;

  const usar = async () => {
    setBusy(true); setErr(null);
    try { const r = await api<any>(`/espaco/servico/${slug}/usar`, { method: "POST", body: JSON.stringify({ key: key.current, caso_id: alvo || null }) }); setFeito(r.exigencias); setOutro(false); key.current = `${slug}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`; load(); }
    catch (e: any) {
      const m = String(e?.message || "");
      setErr(m === "limite_uso_mes" ? "Os créditos de IA do mês acabaram. Compre um pacote de créditos adicionais para continuar agora." :
        m === "bloqueio_inadimplencia" ? "Uso dos serviços bloqueado por atraso no pagamento. Você continua vendo e baixando o que já fez; o desbloqueio é imediato após o pagamento." :
        m === "saldo_insuficiente" ? "Saldo insuficiente. Assine uma assinatura para usar todos os serviços do seu perfil." : m.includes("TR-") ? (JSON.parse(m).texto || "Serviço indisponível neste espaço.") : m === "apoio_sem_conteudo" ? "O papel de apoio não usa serviços." : "Não foi possível usar o serviço agora.");
    } finally { setBusy(false); }
  };
  // desce até o preenchimento: ao abrir um serviço já liberado (ou cobrado na ferramenta) e logo depois de usar o crédito
  const rolagem = useRef<ScrollView>(null);
  const preenchY = useRef(0);
  const querRolar = useRef(false);
  const rolarPreench = () => {
    if (!querRolar.current || preenchY.current <= 0) return;
    querRolar.current = false;
    setTimeout(() => rolagem.current?.scrollTo({ y: Math.max(0, preenchY.current - spacing.sm), animated: true }), 300);
  };
  const prontoAoAbrir = !!pg && pg.trava?.pode && !travado && (naFerramenta || pg.isento || recente || pg.motor);
  const jaRolou = useRef(false);
  useEffect(() => { if (prontoAoAbrir && !jaRolou.current) { jaRolou.current = true; querRolar.current = true; rolarPreench(); } }, [prontoAoAbrir]);
  useEffect(() => { if (feito) { querRolar.current = true; rolarPreench(); } }, [feito]);
  const ex: Ex[] = feito || pg?.exigencias || [];
  const temCnis = ex.some((d) => d.kind === "cnis");  // o crédito paga a análise com IA; a leitura do CNIS em PDF é de uso livre
  return (
    <View style={s.root}>
      <ScreenHeader title={feito ? "Serviço liberado" : "Usar serviço"} />
      <ScrollView ref={rolagem} contentContainerStyle={s.scroll}>
        {pg === null ? <ActivityIndicator color={colors.brandPrimary} /> : pg === false ? <Text style={s.lead}>Serviço indisponível neste espaço.</Text> : (<>
          <View style={s.card} testID="espaco-servico-resumo">
            <Text style={s.h1}>{servico || pg.nome}</Text>
            {pg.descricao ? <Text style={s.lead} testID="espaco-servico-descricao">{pg.descricao}</Text> : null}
            <Text style={s.lead} testID="espaco-servico-custo">{pg.isento ? "Conta interna: sem consumo de crédito." : pg.ilimitado ? (pg.limite_mes && pg.usos_mes >= pg.limite_mes ? (pg.usos_extras ? `Créditos do mês usados: este serviço sai dos ${pg.usos_extras} créditos adicionais.` : "Os créditos de IA do mês acabaram. Compre um pacote de créditos adicionais no painel.") : `Incluído na sua assinatura · usa ${pg.creditos} crédito(s) · ${pg.usos_mes} de ${pg.limite_mes} usados no mês.`) : pg.teste_gratis ? "Teste grátis: o primeiro uso deste serviço não tem custo." : `${pg.creditos} crédito(s) por uso · saldo ${pg.saldo}`}</Text>
            <Dica termos={["Crédito", "Leitura de documento"]} testID="espaco-servico-gl" />
          </View>
          {!ehPeca && casos.length > 0 && pg.trava?.pode ? (<View style={{ gap: spacing.xs }} testID="espaco-caso">
            <Text style={s.h2}>Cliente / caso</Text>
            <Text style={s.small}>Escolha o caso: os documentos, as leituras e o relatório ficam guardados nele.</Text>
            <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.xs }}>
              <Pressable testID="espaco-caso-nenhum" onPress={() => setCasoId(null)} style={[s.chip, !casoId && s.chipOn]}><Text style={[s.small, !casoId && { color: colors.onBrandPrimary }]}>Sem caso</Text></Pressable>
              {casos.filter((c) => !cliente || c.client_id === cliente).slice(0, 20).map((c) => (
                <Pressable key={c.case_id} testID={`espaco-caso-${c.case_id}`} onPress={() => setCasoId(c.case_id)} style={[s.chip, { maxWidth: "100%" }, casoId === c.case_id && s.chipOn]}><Text numberOfLines={1} style={[s.small, casoId === c.case_id && { color: colors.onBrandPrimary }]}>{c.client_name ? `${c.client_name} · ` : ""}{c.title}</Text></Pressable>
              ))}
            </View>
          </View>) : null}
          {especie && alvo ? <PrevDocs caso={alvo} especie={especie} via={slug === "peca-judicial-previdenciaria" ? "jud" : slug === "recurso-administrativo-previdenciario" ? "rec" : "adm"} /> : null}
          {travado ? (
            <View style={[s.card, { borderColor: colors.error, borderWidth: 2 }]} testID="espaco-prontidao">
              <Text style={s.h2}>Antes de montar a peça, complete o caso</Text>
              {pront.faltas.map((f: any) => (
                <View key={f.item} style={{ gap: spacing.xs }} testID={`espaco-falta-${f.item}`}>
                  <Text style={s.lead}>⚠ {f.texto}</Text>
                  <Pressable testID={`espaco-ir-${f.item}`} onPress={() => { const r: any = router; if (r.canDismiss?.() && r.dismissTo) r.dismissTo({ pathname: "/escritorio", params: { aba: f.aba } }); else router.replace({ pathname: "/escritorio", params: { aba: f.aba } } as any); }} style={s.link} accessibilityRole="button">
                    <Text style={s.linkT}>{f.aba === "Tempo" ? "Ir ao Tempo de contribuição ›" : "Ir à Média e rendimentos ›"}</Text>
                  </Pressable>
                </View>
              ))}
              <Pressable testID="espaco-prontidao-conferir" onPress={checar} style={s.link} accessibilityRole="button"><Text style={s.linkT}>Já completei: conferir de novo</Text></Pressable>
            </View>
          ) : null}
          {pg.bloqueado ? <Text style={[s.lead, { color: colors.error }]} testID="espaco-servico-bloqueado">Uso dos serviços bloqueado por atraso no pagamento. Você continua vendo e baixando o que já fez.</Text> : null}
          {pg.trava?.simplificado ? <Text style={[s.lead, { color: colors.warning }]} testID="espaco-servico-simplificado">{pg.trava.texto}</Text> : null}
          {travado ? null : slug === "folha-pagamento" ? <Text style={s.lead} testID="espaco-folha-preco">Adicional de R$ 49,90 por mês na Assinatura: empresas e funcionários sem limite, sem contar uso do plano.</Text> : !pg.trava?.pode ? <Text style={[s.lead, { color: colors.error }]} testID="espaco-servico-trava">{pg.trava?.texto}</Text> : naFerramenta ? (
            <Text style={s.lead} testID="espaco-servico-na-ferramenta">O crédito é consumido quando o resultado é gerado, abaixo.</Text>
          ) : (feito || (recente && !outro)) ? (<>
            <View style={s.ok}><MaterialCommunityIcons name="check-circle" size={22} color={colors.success} /><Text style={s.okT} testID="espaco-servico-ok">{pg.isento ? "Liberado sem custo." : feito ? "Crédito consumido." : "Já liberado nas últimas 24 horas."}</Text></View>
            {!feito ? <Pressable testID="espaco-servico-outro" onPress={() => setOutro(true)} style={s.link}><Text style={s.linkT}>{pg.ilimitado || pg.isento ? "Usar para outro caso (novo uso)" : "Usar para outro caso (novo crédito)"}</Text></Pressable> : null}
          </>) : (
            <Pressable testID="espaco-servico-usar" disabled={busy} onPress={usar} style={[s.btn, busy && { opacity: 0.6 }]} accessibilityRole="button">
              <Text style={s.btnT}>{pg.isento || pg.ilimitado ? (temCnis ? "Usar o serviço · análise com IA" : "Usar o serviço") : pg.teste_gratis ? "Usar grátis (teste)" : `Usar ${pg.creditos} crédito${pg.creditos > 1 ? "s" : ""}${temCnis ? " · análise com IA" : ""}`}</Text>
            </Pressable>
          )}
          {temCnis && !pg.isento && pg.creditos > 0 ? <Dica t="O crédito paga a análise com IA (conferência dos vínculos, pendências e relatório). A leitura do CNIS em PDF baixado do Meu INSS é feita pelo motor do app e é de uso livre. Foto ou escaneado é lido por IA e usa o saldo de leituras: 1 crédito cobre várias leituras (o mesmo arquivo não conta de novo)." rotulo="O que o crédito paga?" testID="espaco-servico-cnis-aviso" /> : null}
          {err ? <Text style={[s.lead, { color: colors.error }]} testID="espaco-servico-erro">{err}</Text> : null}
          {compraNoApp() && (err?.startsWith("Saldo") || err?.startsWith("Uso dos") || err?.startsWith("Os créditos") || pg?.bloqueado) ? <Pressable testID="espaco-servico-planos" onPress={() => router.push((err?.startsWith("Os créditos") ? "/escritorio" : "/planos") as any)} style={s.link}><Text style={s.linkT}>{err?.startsWith("Saldo") ? "Ver planos" : err?.startsWith("Os créditos") ? "Comprar usos adicionais" : "Pagar a assinatura"}</Text></Pressable> : null}
          <View onLayout={(e) => { preenchY.current = e.nativeEvent.layout.y; rolarPreench(); }} testID="espaco-preenchimento" />
          {ex.length ? (<>
            <Text style={s.h2} accessibilityRole="header">Documentos que este serviço pede</Text>
            {ex.map((d) => (
              <View key={d.kind} style={s.doc} testID={`espaco-exig-${d.kind}`}>
                <MaterialCommunityIcons name="file-document-outline" size={24} color={colors.brandPrimary} />
                <View style={{ flex: 1 }}><Text style={s.t}>{d.label}{d.obrigatorio ? "" : " (se houver)"}</Text><Text style={s.small}>{d.formato}</Text><DocLampada kind={d.kind} nome={d.label} testID={`espaco-lampada-${d.kind}`} /></View>
              </View>
            ))}
          </>) : null}
          {ehPeca && !travado && (feito || (recente && !outro) || pg.isento) ? (<>
            {especie && caso ? null : <Text style={s.h2}>Caso</Text>}
            {especie && caso ? null : !casos.length ? <Text style={s.small}>Crie um caso em Escritório &gt; Casos para guardar o resultado.</Text> : (
              <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.xs }}>
                {casos.filter((c) => !cliente || c.client_id === cliente).slice(0, 12).map((c) => (
                  <Pressable key={c.case_id} testID={`peca-caso-${c.case_id}`} onPress={() => setCasoId(c.case_id)} style={[s.chip, casoId === c.case_id && s.chipOn]}><Text style={[s.small, casoId === c.case_id && { color: colors.onBrandPrimary }]}>{c.title}</Text></Pressable>
                ))}
              </View>
            )}
            {transfs.length ? (<>
              <Text style={s.small}>Usar o relatório que o cliente compartilhou (opcional):</Text>
              <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.xs }}>
                {transfs.map((t) => (
                  <Pressable key={t.transf_id} testID={`peca-transf-${t.transf_id}`} onPress={() => setTransf(transf === t.transf_id ? null : t.transf_id)} style={[s.chip, transf === t.transf_id && s.chipOn]}><Text style={[s.small, transf === t.transf_id && { color: colors.onBrandPrimary }]}>{t.titular}</Text></Pressable>
                ))}
              </View>
            </>) : null}
            {casoId && slug === "peca-judicial-previdenciaria" ? <AtrasadosNaPeca key={`atr-${casoId}`} casoId={casoId} /> : null}
            {casoId ? <PecaGuiada key={`${casoId}-${transf}`} slug={slug} gerar={`/office/cases/${casoId}/pecas`} listar={`/office/cases/${casoId}/pecas`} arquivo={(id) => `/office/pecas/${id}/arquivo`} extra={{ ...(transf ? { transf_id: transf } : {}), ...(especie ? { especie_chave: especie, especie: servico } : {}) }} pedeRelato={!transf} revisar simplificado={!!pg.trava?.simplificado} testID="espaco-peca" /> : null}
          </>) : null}
          {doCliente ? (
            <View style={s.ok} testID="espaco-do-cliente">
              <MaterialCommunityIcons name="account-check-outline" size={22} color={colors.success} />
              <Text style={[s.small, { flex: 1 }]}>Preenchido com o CNIS da ficha de {doCliente.cliente}. {(doCliente.avisos || []).join(" ")}</Text>
            </View>
          ) : doCliente === false ? <Text style={[s.small, { color: colors.error }]} testID="espaco-do-cliente-erro">Não foi possível trazer os dados da ficha do cliente. Leia o CNIS na ficha primeiro.</Text> : null}
          {temIcNoServico(slug) && pg.trava?.pode ? <IcNoServico slug={slug} /> : null}
          {pg.motor && pg.trava?.pode ? <MotorServico key={casoId || "sem-caso"} slug={slug} base="/office/motores" caseId={casoId || undefined} clienteId={cliente || undefined} testID="espaco-motor" onResultado={() => setVersao((v) => v + 1)} inicial={doCliente?.dados} /> : null}
          {slug === "planejamento-empresario" && pg.trava?.pode ? <PropostasLista versao={versao} /> : null}
          {!pg.motor && !NO_TEMPO.includes(slug) && slug !== "diagnostico-caso" && slug !== "folha-pagamento" && (feito || (recente && !outro)) ? <Pressable testID="espaco-servico-abrir" onPress={() => router.push((FERRAMENTA[slug] || (pg.papel ? "/office-empresa" : "/escritorio")) as any)} style={s.btn}><Text style={s.btnT}>Abrir o serviço e enviar os documentos</Text></Pressable> : null}
          {["preparacao-pericia", "preparacao-pericia-trabalhador"].includes(slug) ? <PreparoPericia url="/office/pericia" caseId={casoId || undefined} testID="espaco-per" /> : null}
          {NO_TEMPO.includes(slug) && pg.trava?.pode ? (
            <View style={s.card} testID="espaco-ir-tempo">
              <Text style={s.h2}>Enviar os documentos e preencher no Tempo de contribuição</Text>
              <Text style={s.lead}>{alvo ? "O CNIS, o PPP, o LTCAT e a carteira de trabalho são enviados e lidos no Tempo de contribuição do caso: os vínculos, o tempo especial e os salários entram sozinhos no Tempo e na Média." : "Escolha o cliente / caso acima para abrir o Tempo de contribuição dele."}</Text>
              <Pressable testID="espaco-abrir-tempo" disabled={!alvo} onPress={() => router.push({ pathname: "/escritorio", params: { aba: "Tempo", caso: alvo || "", docs: "1" } } as any)} style={[s.btn, !alvo && { opacity: 0.5 }]} accessibilityRole="button">
                <Text style={s.btnT}>Abrir o Tempo de contribuição</Text>
              </Pressable>
            </View>
          ) : null}
          {slug === "mapa-tecnico-tempo-especial" && alvo && pg.trava?.pode ? <AnaliseEspecial key={casoId || "sem-caso"} modo="espaco" slug={slug} caseId={casoId || undefined} testID="espaco-especial" /> : null}
          {slug === "correcao-vinculos" ? <CorrecaoVinculos caseId={casoId || undefined} testID="espaco-vin" /> : null}
          {["simulacao-aposentadoria", "simulacao-aposentadoria-trabalhador"].includes(slug) ? <Simulador url="/office/simulacao" caseId={casoId || undefined} testID="espaco-sim" prefill={doCliente?.prefill} /> : null}
          {slug === "folha-pagamento" ? <Pressable testID="espaco-folha-abrir" onPress={() => router.push("/folha" as any)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Abrir a folha de pagamento</Text></Pressable> : null}
          {slug === "diagnostico-caso" ? <Pressable testID="espaco-triagem-abrir" onPress={() => router.push({ pathname: "/(onboarding)/quiz", params: { modo: "advogado" } } as any)} style={s.btn} accessibilityRole="button"><Text style={s.btnT}>Abrir a triagem do caso do cliente</Text></Pressable> : null}
          {pg.trava?.simplificado ? null : <GuiaUso slug={slug} testID="espaco-servico-guia" />}
          <GuiaDocs testID="espaco-servico-docs" />
        </>)}
        <OfficialBanner testID="espaco-servico-official" />
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: 1800, alignSelf: "center" },
  card: { padding: spacing.lg, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border, borderLeftWidth: 4, borderLeftColor: colors.brandPrimary, gap: spacing.xs, boxShadow: "0px 1px 6px rgba(15, 23, 42, 0.08)" },
  h1: { fontSize: 24, lineHeight: 30, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface, paddingTop: spacing.sm, paddingBottom: spacing.xs, borderBottomWidth: 2, borderBottomColor: colors.divider },
  lead: { fontSize: fontSize.base, lineHeight: 24, color: colors.muted },
  small: { fontSize: fontSize.sm, color: colors.muted },
  t: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  ok: { flexDirection: "row", alignItems: "center", gap: spacing.xs },
  okT: { fontSize: fontSize.base, fontWeight: "700", color: colors.success },
  doc: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 64, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, boxShadow: "0px 1px 6px rgba(15, 23, 42, 0.08)" },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  chip: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, justifyContent: "center" },
  chipOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  link: { minHeight: 48, alignItems: "center", justifyContent: "center" },
  linkT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary, textDecorationLine: "underline" },
});
