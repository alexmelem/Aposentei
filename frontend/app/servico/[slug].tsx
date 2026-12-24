import { PedidoOrgao } from "@/src/components/servico/PedidoOrgao";
import { PixAutoQr } from "@/src/components/PixAutoQr";
import { OfficialBanner } from "@/src/components/OfficialNotice";
import { SemDocsAceite } from "@/src/components/servico/SemDocsAceite";
import { useCallback, useState } from "react";
import { ActivityIndicator, Linking, Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import { useFocusEffect, useLocalSearchParams, useRouter } from "expo-router";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { ServicoBeneficios } from "@/src/components/ServicoBeneficios";
import { DESTINO } from "@/src/components/home/Vitrine";
import { CONECTADOS, OfertasPagas } from "@/src/components/home/OfertasPagas";
import { PECA_SLUGS, PecaGuiada } from "@/src/components/pecas/PecaGuiada";
import { Simulador } from "@/src/components/servico/Simulador";
import { PreparoPericia } from "@/src/components/servico/PreparoPericia";
import { ResultadoLeitura } from "@/src/components/servico/ResultadoLeitura";
import { SegundoGrau } from "@/src/components/pecas/SegundoGrau";
import { GuiaDocs, GuiaUso } from "@/src/components/servico/GuiaUso";
import { MotorServico } from "@/src/components/servico/MotorServico";
import { EnviarDoc } from "@/src/components/servico/EnviarDoc";
import { AnaliseEspecial } from "@/src/components/servico/AnaliseEspecial";
import { CpfNaHora } from "@/src/components/servico/CpfNaHora";
import { CreditosAviso } from "@/src/components/funcoes/CreditosAviso";
import { useAssinaturaDesde } from "@/src/utils/assinaturaDesde";

const PECA_PROFISSIONAL = ["peca-judicial-recurso", "acao-justica", "peticao-revisao", "analise-revisao", "revisao-beneficio"];
const COM_MOTOR = ["isencao-ir-doenca-grave", "restituicao-teto", "guia-contribuicao-atraso", "planejamento-empresario", "requerimento-beneficio", "bpc-loas", "auxilio-acidente"];
const COM_FERRAMENTA = ["simulacao-beneficio", "preparacao-pericia", "revisao-beneficio", "pagamento-nao-recebido", ...COM_MOTOR];  // resultado na própria página  // petição judicial: só advogado no espaço do escritório
import { PrazoRecurso } from "@/src/components/prazos/PrazoRecurso";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { useAuth } from "@/src/utils/auth";
import { compraNoApp, compraApple } from "@/src/utils/compras";
import { abrirPagamento } from "@/src/utils/pagamento";
import { Balao } from "@/src/components/servico/Balao";
import { ArquivoEnviado } from "@/src/components/servico/ArquivoEnviado";

const brl = (c?: number | null) => (c == null ? "" : `R$ ${(c / 100).toFixed(2).replace(".", ",").replace(",00", "")}`);
// o que cada serviço entrega, mostrado na página de pagamento
const RESULTA: Record<string, string[]> = {
  "diagnostico-caso": ["Perguntas simples sobre a sua vida de trabalho", "Diz se o seu caso está de acordo com as regras de um benefício", "Guia para dar entrada no Meu INSS"],
  "relatorio-caso": ["Leitura do seu CNIS, vínculo por vínculo", "Tempo de contribuição e carência conferidos", "O que falta comprovar e como corrigir", "Relatório em PDF para guardar ou levar ao advogado"],
  "relatorio-caso-especial": ["Tudo do Relatório do meu caso", "Conferência do PPP, o formulário da empresa sobre os riscos do seu trabalho", "Tempo de trabalho com risco à saúde que pode contar a mais", "Relatório em PDF"],
  "revisao-beneficio": ["Conferência da carta de concessão com o seu CNIS", "Períodos, salários e datas que ficaram de fora", "Lista do que pode ser revisto, com o trecho de cada documento", "Relatório em PDF"],
  "pagamento-nao-recebido": ["Conferência do extrato de pagamento mês a mês", "Meses não pagos, pagos a menor ou em dobro", "Descontos sem autorização", "Relatório em PDF"],
  "simulacao-beneficio": ["Leitura do CNIS (com salários) e da carteira de trabalho", "Regras comuns, especial, professor, pessoa com deficiência, rural e servidor público", "Data provável em que você atinge cada regra e estimativa do valor", "Requerimento ao INSS para corrigir vínculos que faltam no CNIS"],
  "recurso-negativa": ["Leitura da carta de negativa do INSS", "Motivos da negativa e documentos que respondem a cada um", "Passo a passo para apresentar o recurso"],
  "preparacao-pericia": ["Conferência do laudo: CID, data, assinatura e CRM", "Lista do que levar no dia da perícia", "Orientação do que dizer e do que não esquecer"],
  "isencao-ir-doenca-grave": ["Confere se a doença está na lista da lei e o que o laudo precisa ter", "Calcula o imposto a restituir desde a data do laudo, ano a ano (até 5 anos)", "Passo a passo do pedido no Meu INSS e da declaração retificadora", "Relatório em PDF"],
  "restituicao-teto": ["Soma os seus empregos mês a mês e compara com o teto do INSS", "Mostra quanto foi descontado a mais em cada mês", "Passo a passo do pedido de restituição na Receita", "Relatório em PDF"],
  "guia-contribuicao-atraso": ["Calcula cada mês em atraso com multa e juros (Selic)", "Código de pagamento e dados para preencher a guia", "Passo a passo para emitir e pagar no site da Receita", "Avisos sobre carência e prazo de 5 anos"],
  "planejamento-empresario": ["Simulador com o seu objetivo, a média atual e o valor que deseja receber", "Data provável da aposentadoria e período de contribuição que falta", "Custo mensal e custo total até aposentar, comparando pró-labore, autônomo e MEI", "Quanto contribuir por mês para chegar ao valor desejado"],
  "acompanhamento-caso": ["Acompanhamento mensal do seu pedido no INSS", "Aviso quando houver exigência ou mudança", "Renovação automática a cada mês (ou ano)", "Cancela quando quiser"],
};

const FORMAS = [["PIX", "Pix", "Confirmação em minutos"], ["BOLETO", "Boleto", "Compensa em até 3 dias úteis"], ["CREDIT_CARD", "Cartão de crédito", "Confirmação imediata"]];
type Ex = { kind: string; label: string; formato: string; obrigatorio: boolean; essencial?: boolean; enviado: boolean; arquivos?: { doc_id: string; nome: string; em?: string | null }[] };

/** Serviço pago: primeiro o pagamento; confirmado, a página do serviço com o documento exigido para começar. */
export default function Servico() {
  const [pixAuto, setPixAuto] = useState<{ payload?: string; imagem?: string } | null>(null);
  const router = useRouter();
  const { slug = "" } = useLocalSearchParams<{ slug: string }>();
  const [pg, setPg] = useState<any>(null);
  const [per, setPer] = useState<"mensal" | "anual">("mensal");
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [pedeCpf, setPedeCpf] = useState<string | null>(null);  // forma escolhida, esperando o CPF
  const [atualizar, setAtualizar] = useState<string | null>(null);  // documento já enviado que o cliente quer trocar
  const desde = useAssinaturaDesde();
  const { user } = useAuth();
  // visitante vê o serviço e o preço; o cadastro é pedido ao contratar
  const load = useCallback(() => {
    if (!user) { api<any>("/catalogo?perfil=consumidor").then((r) => { const it = (r.itens || []).find((i: any) => i.slug === slug); setPg(it ? { item: it, liberado: false, exigencias: [] } : false); }).catch(() => setPg(false)); return; }
    api<any>(`/servicos/${slug}/pagina`).then(setPg).catch(() => setPg(false));
  }, [slug, user]);
  useFocusEffect(load);

  const pagar = async (forma: string) => {
    if (!user) { await AsyncStorage.setItem("apos_login", `/servico/${slug}`); router.push("/(auth)/pin" as any); return; }
    setBusy(true); setMsg(null); setPedeCpf(null);
    try {
      const r = await api<any>(`/servicos/${slug}/pedido`, { method: "POST", body: JSON.stringify({ forma, periodicidade: per }) });
      if (r.status === "pago") { setMsg({ ok: true, t: r.isento ? "Liberado sem custo (conta interna)." : "Serviço liberado." }); load(); return; }
      if (r.pix_copia_cola) { setPixAuto({ payload: r.pix_copia_cola, imagem: r.pix_qr }); setMsg({ ok: true, t: "Pague o Pix abaixo e autorize no app do banco. As próximas mensalidades saem sozinhas." }); load(); return; }
      if (r.invoice_url) abrirPagamento(r.invoice_url);
      setMsg({ ok: true, t: r.invoice_url ? "Abrimos a página de pagamento. Quando o pagamento for confirmado, você envia os documentos aqui mesmo." : "Pedido registrado. A equipe envia o link de pagamento." });
      load();
    } catch (e: any) {
      const m = String(e?.message || "");
      if (m === "cpf_obrigatorio") setPedeCpf(forma);
      else if (m.includes("TE-12")) setMsg({ ok: false, t: "Existe um estorno em análise neste caso. Você poderá contratar de novo quando ele for concluído." });
      else setMsg({ ok: false, t: "Não foi possível criar o pagamento agora. Tente de novo." });
    } finally { setBusy(false); }
  };

  const usarIlim = async () => {
    setBusy(true); setMsg(null);
    try { await api<any>(`/servicos/${slug}/usar-ilimitado`, { method: "POST" }); setMsg({ ok: true, t: "Serviço liberado pela sua assinatura." }); load(); }
    catch (e: any) { setMsg({ ok: false, t: String(e?.message || "") === "limite_uso_mes" ? "Os créditos do mês acabaram. Compre um pacote adicional acima; os do plano renovam no próximo mês." : "Não foi possível liberar agora." }); }
    finally { setBusy(false); }
  };
  const item = pg?.item;
  const assin = item?.modelo === "assinatura";
  const preco = assin ? (per === "anual" ? item?.preco_anual_centavos : item?.preco_mensal_centavos) : item?.preco_centavos;
  const cred = item?.creditos_ia ?? (item?.usa_ia === false ? 0 : 1);  // 1 crédito por serviço que usa IA
  const ped = pg?.pedido;
  const gratis = !!item && (item.modelo === "gratuito" || !(item.preco_centavos || item.preco_mensal_centavos));  // diagnóstico: sem pagamento e sem cadastro
  const aguardando = ped && ["aguardando_pagamento", "aguardando_link", "suspenso_inadimplencia"].includes(ped.status) && !pg?.liberado;
  const ex: Ex[] = pg?.exigencias || [];
  const faltam = ex.filter((d) => d.obrigatorio && !d.enviado);
  const ferramenta = COM_FERRAMENTA.includes(slug) || PECA_SLUGS.includes(slug);  // o resultado sai nesta tela
  const relatorio = DESTINO[slug]?.pathname === "/conferencia";
  const comecar = () => router.push((DESTINO[slug] || { pathname: "/(tabs)" }) as any);
  // primeiro anexa (já antes de contratar), depois o serviço analisa todos juntos
  const docsBloco = user && pg && ex.length ? (<>
              <Text style={s.h2}>Documentos que este serviço pede</Text>
              <Text style={s.small}>Envie aqui mesmo. Foto nítida, com luz natural e a folha inteira, ou o PDF.</Text>
              {ex.map((d) => (
                <View key={d.kind} style={s.doc} testID={`exig-${d.kind}`}>
                  <MaterialCommunityIcons name={d.enviado ? "check-circle" : "file-upload-outline"} size={26} color={d.enviado ? colors.success : colors.brandPrimary} />
                  <View style={{ flex: 1, gap: 4 }}>
                    <Text style={s.formaT}>{d.label}{d.essencial ? " (essencial)" : d.obrigatorio ? "" : " (se tiver)"}</Text>
                    <Text style={s.small}>{d.enviado ? "Recebido (já está em Meus documentos e vale para todos os serviços)" : d.formato}</Text>
                    {(d.arquivos || []).map((a) => <ArquivoEnviado key={a.doc_id} a={a} onExcluido={load} />)}
                    {!d.enviado ? <EnviarDoc kind={d.kind} onSent={load} testID={`exig-enviar-${d.kind}`} />
                      : atualizar === d.kind ? <EnviarDoc kind={d.kind} onSent={() => { setAtualizar(null); load(); }} testID={`exig-atualizar-${d.kind}`} />
                      : <Pressable testID={`exig-novo-${d.kind}`} onPress={() => setAtualizar(d.kind)} style={{ minHeight: 44, justifyContent: "center" }} accessibilityRole="button"><Text style={[s.small, { color: colors.brandPrimary, fontWeight: "700", textDecorationLine: "underline" }]}>Enviar arquivo novo (atualizar)</Text></Pressable>}
                  </View>
                </View>
              ))}
              <View style={[s.ok, { borderWidth: 1, borderRadius: radius.md, padding: spacing.sm, borderColor: faltam.length ? colors.warning : colors.success }]} testID="servico-docs-status">
                <MaterialCommunityIcons name={faltam.length ? "alert-circle-outline" : "check-circle"} size={20} color={faltam.length ? colors.warning : colors.success} />
                <Text style={[s.okT, faltam.length ? { color: colors.onSurface } : null]}>{faltam.length ? `Ainda falta enviar: ${faltam.map((d) => d.label).join(", ")}.` : ex.some((d) => !d.enviado) ? "Documentos obrigatórios recebidos. Se tiver os opcionais, envie para um resultado mais completo." : "Todos os documentos recebidos."}</Text>
              </View>
              {ex.some((d) => d.kind === "dtc" || d.kind === "ctc") ? <PedidoOrgao tipos={["dtc", "ctc"]} testID="servico-pedido-orgao" /> : null}
              {pg.liberado ? <SemDocsAceite slug={slug} ex={ex} aviso={pg.aviso_sem_docs} aceito={!!pg.aceite_sem_docs} onDone={load} /> : null}
            </>) : null;
  return (
    <View style={s.root}>
      <ScreenHeader title={pg?.liberado ? "Seu serviço" : pg?.item && !(pg.item.preco_centavos || pg.item.preco_mensal_centavos) ? "Serviço gratuito" : "Contratar serviço"} />
      <ScrollView contentContainerStyle={s.scroll}>
        {slug === "bpc-loas" ? (
          <Pressable testID="servico-abrir-bpc" accessibilityRole="button" onPress={() => router.push({ pathname: "/bpc", params: { caso: "meu-caso" } } as never)} style={s.atalho}>
            <Text style={s.atalhoT}>Analisar o BPC pelas condições da família (renda, CadÚnico, gastos e relatório social) →</Text>
          </Pressable>
        ) : null}
        {["simulacao-beneficio", "simulacao-aposentadoria"].some((x) => slug.startsWith(x)) ? (
          <Pressable testID="servico-abrir-planejamento" accessibilityRole="button" onPress={() => router.push({ pathname: "/planejamento", params: { caso: "meu-caso" } } as never)} style={s.atalho}>
            <Text style={s.atalhoT}>Planejamento previdenciário: quando vai se aposentar e quanto contribuir até lá →</Text>
          </Pressable>
        ) : null}
        {pg === null ? <ActivityIndicator color={colors.brandPrimary} /> : pg === false ? <Text style={s.lead}>Serviço não encontrado.</Text> : (<>
          <View style={s.card} testID="servico-resumo">
            <Text style={s.ato}>{item.ato}</Text>
            <Text style={s.h1}>{item.nome}</Text>
            {item.descricao ? <Balao titulo="Sobre este serviço" texto={item.descricao} testID="servico-descricao-texto" /> : null}
            {!pg.liberado ? <ServicoBeneficios item={item} /> : null}
            {pg.liberado ? <View style={s.ok} testID="servico-liberado"><MaterialCommunityIcons name="check-circle" size={20} color={colors.success} /><Text style={s.okT}>{ped?.isento ? "Liberado sem custo (conta interna)" : pg.ilimitado ? "Incluído na sua assinatura" : preco ? "Pagamento confirmado" : "Gratuito"}</Text></View>
              : pg.oferta ? <View testID="servico-oferta"><Text style={[s.small, { textDecorationLine: "line-through" }]}>{brl(preco)}</Text><Text style={s.preco}>{brl(pg.oferta.preco_oferta_centavos)}</Text><Text style={[s.small, { color: colors.success, fontWeight: "700" }]}>Oferta especial: {pg.oferta.pct}% de desconto</Text></View>
              : <Text style={s.preco} testID="servico-preco">{!preco ? "Gratuito" : assin ? `${brl(preco)}${per === "anual" ? " por ano" : " por mês"}` : cred ? "Na assinatura · 1 crédito de IA" : "Na assinatura · uso livre"}</Text>}
            {!pg.liberado && assin && per === "anual" && preco ? <Text style={s.small} testID="servico-parcelas">Total anual {brl(preco)}, em {Math.floor(preco / 12) * 12 === preco ? `12x de ${brl(preco / 12)}` : `11x de ${brl(Math.floor(preco / 12))} e 1x de ${brl(preco - Math.floor(preco / 12) * 11)}`}</Text> : null}
            {(compraNoApp() || compraApple()) && !pg.liberado && !assin && preco && !pg.ilimitado_plano ? (
              <Pressable testID="servico-assinar" onPress={() => router.push("/ilimitado" as any)} style={s.btnIlim} accessibilityRole="button">
                <Text style={s.btnIlimT}>Assinar para usar{desde ? ` (a partir de ${desde})` : ""}</Text>
              </Pressable>) : null}
            {pg.item?.usa_ia === false ? <Balao titulo="Créditos de IA" icone="lightning-bolt-outline" previa={false} texto="Na assinatura este serviço é liberado: é só cálculo e não gasta créditos de IA. Só a leitura automática dos documentos gasta 1 crédito." testID="servico-sem-ia" /> : null}
            {!pg.liberado && pg.ilimitado_plano && pg.ilimitado_uso ? (
              (pg.ilimitado_uso.restante ?? 0) >= cred ? (
                <Pressable testID="servico-usar-ilimitado" disabled={busy} onPress={usarIlim} style={s.btnIlim} accessibilityRole="button">
                  <Text style={s.btnIlimT}>{cred ? `Usar pela assinatura (${cred} ${cred === 1 ? "crédito" : "créditos"} de IA · restam ${pg.ilimitado_uso.restante} no mês)` : "Usar pela assinatura (liberado: só cálculo, não gasta créditos de IA)"}</Text>
                </Pressable>
              ) : (<View testID="servico-ilim-limite" style={{ gap: spacing.xs }}>
                <Text style={s.small}>Os créditos do mês acabaram (restam {pg.ilimitado_uso.restante}). {compraNoApp() ? "Compre um pacote adicional aqui mesmo; o" : "O"}s créditos do plano renovam no próximo mês.</Text>
                {pg.ilimitado_pacotes?.length ? <CreditosAviso uso={pg.ilimitado_uso} pacotes={pg.ilimitado_pacotes} onDone={load} /> : null}
              </View>)
            ) : null}
            {compraNoApp() && !pg.liberado && preco && assin && !pg.ilimitado_plano ? <Pressable testID="servico-ver-ilimitado" onPress={() => router.push("/ilimitado" as any)} accessibilityRole="link" style={{ minHeight: 44, justifyContent: "center" }}><Text style={[s.small, { color: colors.brandPrimary, fontWeight: "700", textDecorationLine: "underline" }]}>Ou use este e todos os outros na Assinatura{desde ? `, a partir de ${desde}` : ""}</Text></Pressable> : null}
          </View>
          {user && slug === "recurso-negativa" ? <PrazoRecurso pedirData testID="servico-prazo" /> : null}
          {slug === "recurso-negativa" && !pg.liberado ? <Balao titulo="Primeiro grau do recurso" texto="Você está contratando o primeiro grau: o recurso contra a decisão do INSS. Se a decisão for mantida, o segundo grau é uma nova contratação." testID="servico-grau" /> : null}
          {assin && pg.liberado && ped?.pago_ate ? <Text style={s.small} testID="servico-renova">Renovação automática. Acesso garantido até {new Date(ped.pago_ate).toLocaleDateString("pt-BR")}.</Text> : null}
          {ped?.status === "suspenso_inadimplencia" ? <Text style={[s.small, { color: colors.warning }]} testID="servico-suspenso">Acompanhamento suspenso por falta de pagamento. Pague a cobrança em aberto para reativar.</Text> : null}
          {RESULTA[slug] && !pg.liberado ? (
            <Balao titulo="O que você recebe" icone="gift-outline" previa={false} testID="servico-descricao">
              {RESULTA[slug].map((x) => (
                <View key={x} style={{ flexDirection: "row", gap: spacing.sm, alignItems: "flex-start" }}>
                  <MaterialCommunityIcons name="check" size={20} color={colors.success} />
                  <Text style={[s.lead, { flex: 1, color: colors.onSurface }]}>{x}</Text>
                </View>
              ))}
            </Balao>
          ) : null}
          {msg ? <Text style={[s.lead, { color: msg.ok ? colors.success : colors.error }]} testID="servico-msg">{msg.t}</Text> : null}
          {!pg.liberado && docsBloco ? <View style={s.card} testID="servico-docs-antes"><Text style={s.small}>Já pode anexar os documentos. A análise de todos eles começa assim que o serviço for liberado.</Text>{docsBloco}</View> : null}

          {pg.liberado ? (<>
            {["relatorio-caso-especial", "simulacao-beneficio"].includes(slug) ? <SemDocsAceite slug={slug} ex={ex} aviso={pg.aviso_sem_docs} aceito={!!pg.aceite_sem_docs} onDone={load} /> : docsBloco}
            {ferramenta ? null : (
              <Pressable testID="servico-comecar" disabled={!pg.pronto} onPress={comecar} style={[s.btn, !pg.pronto && { opacity: 0.5 }]} accessibilityRole="button">
                <Text style={s.btnT}>{!pg.pronto ? (ex.some((d) => d.essencial && !d.enviado) ? "Envie o documento essencial acima" : "Envie os documentos ou aceite seguir sem eles") : relatorio ? "Ir para o relatório (já pago)" : "Começar o serviço"}</Text>
              </Pressable>
            )}
            {PECA_SLUGS.includes(slug) && !PECA_PROFISSIONAL.includes(slug) ? <PecaGuiada slug={slug} gerar="/pecas" listar="/pecas" arquivo={(id) => `/pecas/${id}/arquivo`} guiada testID="servico-peca" /> : null}
            {slug === "preparacao-pericia" ? <PreparoPericia url="/pericia/consumidor" testID="servico-per" /> : null}
            {slug === "relatorio-caso-especial" ? <AnaliseEspecial modo="consumidor" testID="servico-especial" /> : null}
            {slug === "simulacao-beneficio" ? <Simulador url="/simulacao/consumidor" ultima="/simulacao/consumidor/ultima" documentos testID="servico-sim" /> : null}
            {slug === "revisao-beneficio" ? <ResultadoLeitura tipo="revisao" testID="servico-rev" /> : null}
            {slug === "pagamento-nao-recebido" ? <ResultadoLeitura tipo="pagamentos" testID="servico-pag" /> : null}
            {COM_MOTOR.includes(slug) ? <MotorServico slug={slug} base="/motores" testID="servico-motor" /> : null}
            <GuiaUso slug={slug} testID="servico-guia" />
            <GuiaDocs testID="servico-docs" enviados={pg.enviados} so={ex.length ? ex.map((d) => d.kind).filter((k) => !COM_MOTOR.includes(slug) || !["dtc", "ctc"].includes(k)) : undefined} />
            {pg.segundo?.aplica && pg.segundo.tem_primeiro ? <SegundoGrau sg={pg.segundo} slug={slug} onMudou={load} centavos={item?.preco_centavos} /> : null}
            {CONECTADOS[slug] && compraNoApp() ? <OfertasPagas slugs={CONECTADOS[slug]} titulo="Deixe seu resultado mais completo" testID="servico-conectados" /> : null}
            {ped?.status === "pago" && preco && !ped?.isento ? <Pressable testID="servico-estorno" onPress={() => router.push("/estornos" as any)} style={s.link}><Text style={s.linkT}>{pg.estorno ? "Acompanhar estorno" : "Desistir ou pedir estorno"}</Text></Pressable> : null}
          </>) : aguardando ? (<>
            <Text style={s.lead} testID="servico-aguardando">Aguardando a confirmação do pagamento. Assim que for confirmado, esta tela mostra os documentos que o serviço pede.</Text>
            <PixAutoQr payload={pixAuto?.payload || ped.pix_copia_cola} imagem={pixAuto?.imagem || ped.pix_qr} />
            {ped.invoice_url && compraNoApp() ? <Pressable testID="servico-abrir-pagamento" onPress={() => abrirPagamento(ped.invoice_url)} style={s.btn}><Text style={s.btnT}>Abrir a página de pagamento</Text></Pressable> : null}
            <Pressable testID="servico-conferir" onPress={load} style={s.link}><Text style={s.linkT}>Já paguei, conferir de novo</Text></Pressable>
          </>) : (<>
            {assin && compraNoApp() ? (
              <View style={s.toggle}>
                {(["mensal", "anual"] as const).map((p) => (
                  <Pressable key={p} testID={`servico-${p}`} onPress={() => setPer(p)} accessibilityRole="radio" accessibilityState={{ selected: per === p }} style={[s.tg, per === p && s.tgOn]}>
                    <Text style={[s.tgT, per === p && { color: colors.onBrandPrimary }]}>{p === "mensal" ? "Mensal" : "Anual · 20% de desconto"}</Text>
                  </Pressable>
                ))}
              </View>
            ) : null}
            {gratis ? (
              <Pressable testID="servico-gratis" onPress={() => router.push((DESTINO[slug] || { pathname: "/(onboarding)/quiz" }) as any)} style={s.btn} accessibilityRole="button">
                <Text style={s.btnT}>Começar grátis</Text>
              </Pressable>
            ) : assin && compraNoApp() ? <Text style={s.h2}>Como você quer pagar?</Text> : null}
            {pedeCpf ? <CpfNaHora onOk={() => pagar(pedeCpf)} testID="servico-cpf" /> : null}
            {!gratis && assin && compraNoApp() && [["PIX_AUTOMATICO", "Pix Automático", "Autoriza uma vez; as mensalidades saem sozinhas"], ...FORMAS].map(([f, t, d]) => (
              <Pressable key={f} testID={`servico-forma-${f}`} disabled={busy} onPress={() => pagar(f)} accessibilityRole="button" style={({ pressed }) => [s.forma, pressed && { borderColor: colors.brandPrimary }]}>
                <View style={{ flex: 1 }}><Text style={s.formaT}>{t}</Text><Text style={s.small}>{d}</Text></View>
                <MaterialCommunityIcons name="chevron-right" size={26} color={colors.muted} />
              </Pressable>
            ))}
            {busy ? <ActivityIndicator color={colors.brandPrimary} /> : null}
          </>)}
        </>)}
        <OfficialBanner testID="servico-official" />
      </ScrollView>
    </View>
  );
}

const s = StyleSheet.create({
  atalho: { minHeight: 52, justifyContent: "center", padding: spacing.md, borderRadius: radius.md, borderWidth: 1.5, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  atalhoT: { fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  root: { flex: 1, backgroundColor: colors.surface },
  scroll: { padding: spacing.lg, gap: spacing.md, width: "100%", maxWidth: "100%", alignSelf: "center" },
  card: { padding: spacing.lg, borderRadius: radius.md, backgroundColor: colors.surfaceSecondary, borderWidth: 1, borderColor: colors.border, gap: spacing.xs },
  ato: { fontSize: fontSize.sm, fontWeight: "600", color: colors.brandPrimary },
  h1: { fontSize: 26, lineHeight: 32, fontWeight: "800", color: colors.onSurface },
  h2: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  preco: { fontSize: 28, fontWeight: "800", color: colors.onSurface, marginTop: spacing.xs },
  ok: { flexDirection: "row", alignItems: "center", gap: spacing.xs, marginTop: spacing.xs },
  okT: { fontSize: fontSize.base, fontWeight: "700", color: colors.success },
  lead: { fontSize: fontSize.base, lineHeight: 24, color: colors.muted },
  small: { fontSize: fontSize.sm, color: colors.muted },
  btnIlim: { minHeight: 52, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md, paddingVertical: spacing.sm, marginTop: spacing.sm },
  btnIlimT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onBrandPrimary, textAlign: "center" },
  toggle: { flexDirection: "row", borderWidth: 1, borderColor: colors.border, borderRadius: radius.sm, overflow: "hidden" },
  tg: { flex: 1, minHeight: 52, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.sm },
  tgOn: { backgroundColor: colors.brandPrimary },
  tgT: { fontSize: fontSize.base, fontWeight: "700", color: colors.muted, textAlign: "center" },
  forma: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 72, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  doc: { flexDirection: "row", alignItems: "center", gap: spacing.sm, minHeight: 72, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  formaT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onSurface },
  mini: { minHeight: 44, paddingHorizontal: spacing.md, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center" },
  miniT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.onBrandPrimary },
  btn: { minHeight: 56, borderRadius: radius.sm, backgroundColor: colors.brandPrimary, alignItems: "center", justifyContent: "center", paddingHorizontal: spacing.md },
  btnT: { fontSize: fontSize.base, fontWeight: "700", color: colors.onBrandPrimary },
  link: { minHeight: 48, alignItems: "center", justifyContent: "center" },
  linkT: { fontSize: fontSize.base, fontWeight: "700", color: colors.brandPrimary, textDecorationLine: "underline" },
});
