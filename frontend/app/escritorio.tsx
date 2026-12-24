import { ExcluirEspaco } from "@/src/components/office/ExcluirEspaco";
import { CrmWhatsApp } from "@/src/components/office/crm/CrmWhatsApp";
import { UsuarioExtra } from "@/src/components/office/UsuarioExtra";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { LinhaDoTempo } from "@/src/components/office/LinhaDoTempo";
import { RelatoriosCliente } from "@/src/components/office/RelatoriosCliente";
import { RelatoriosEscritorio } from "@/src/components/office/RelatoriosEscritorio";
import { Esqueleto } from "@/src/components/ui/Esqueleto";
import { IntegraContadorCard } from "@/src/components/office/IntegraContadorCard";
import { Estoque, GestaoCard } from "@/src/components/office/GestaoCard";
import { FaixaTeste } from "@/src/components/office/FaixaTeste";
import { EmpresaVisao } from "@/src/components/office/EmpresaVisao";
import { EmpresaTopo } from "@/src/components/office/EmpresaTopo";
import { useAuth } from "@/src/utils/auth";
import { PaginaCard } from "@/src/components/office/PaginaCard";
import { useCallback, useEffect, useRef, useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, TextInput, View, useWindowDimensions } from "react-native";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { useFocusEffect, useLocalSearchParams, useRouter } from "expo-router";
import { ResumoConta } from "@/src/components/conta/ResumoConta";
import { BoasVindasPerfil } from "@/src/components/office/BoasVindasPerfil";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { Segmentado } from "@/src/components/ui/Abas";
import { BarraInferior } from "@/src/components/BarraInferior";
import { TourEscritorio } from "@/src/components/office/TourEscritorio";
import { CreditosPill } from "@/src/components/office/CreditosPill";
import { ContadorCreditos } from "@/src/components/office/ContadorCreditos";
import { EmpresasGrupo } from "@/src/components/office/EmpresasGrupo";
import { CasosCliente } from "@/src/components/office/CasosCliente";
import { Recolhivel } from "@/src/components/servico/Recolhivel";
import { FinanceiroAsaas } from "@/src/components/office/FinanceiroAsaas";
import { CrmAutomacoes } from "@/src/components/office/crm/CrmAutomacoes";
import { PrimaryButton } from "@/src/components/PrimaryButton";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api } from "@/src/utils/api";
import { BillingCard } from "@/src/components/office/BillingCard";
import { BrandCard } from "@/src/components/office/BrandCard";
import { PrimeiroAto } from "@/src/components/office/PrimeiroAto";
import { EspacoSeletor } from "@/src/components/office/EspacoSeletor";
import { PainelEspaco } from "@/src/components/office/PainelEspaco";
import { msgErro } from "@/src/utils/erro";
import { ClientesServicos } from "@/src/components/office/ClientesServicos";
import { PainelInicio } from "@/src/components/office/PainelInicio";
import { AgendaEscritorio } from "@/src/components/office/AgendaEscritorio";
import { EsocialCard } from "@/src/components/office/EsocialCard";
import { FgtsCard } from "@/src/components/office/FgtsCard";
import { CasosTrilha } from "@/src/components/office/CasosTrilha";
import { compraNoApp } from "@/src/utils/compras";
import { CrmEscritorio, CrmInicio } from "@/src/components/office/crm/CrmEscritorio";
import { DjenCard } from "@/src/components/office/DjenCard";
import { DjenResumo } from "@/src/components/office/DjenResumo";
import { DjenCalendario } from "@/src/components/office/DjenCalendario";
import { SuporteIA } from "@/src/components/SuporteIA";
import { FiscalResumo } from "@/src/components/office/FiscalResumo";
import { AcbrConsole } from "@/src/components/office/AcbrConsole";
import { NfeGuiada } from "@/src/components/office/NfeGuiada";
import { FontesTema, OfficialBanner } from "@/src/components/OfficialNotice";
import { AbaTempoVinculos } from "@/src/components/office/AbaTempoVinculos";
import { CatalogoIntegracoes } from "@/src/components/office/CatalogoIntegracoes";
import { Blocos, Largo } from "@/src/components/ui/Blocos";
import { definirAlvo } from "@/src/utils/servicoAlvo";
import { GuiaEtapas } from "@/src/components/office/GuiaEtapas";
import { gravarGuia, lerGuia } from "@/src/utils/guia";
import { FuncoesServicos } from "@/src/components/office/FuncoesServicos";
import { AREA_DA_ABA } from "@/src/utils/areasFuncao";
import { AtalhosFinanceiro } from "@/src/components/office/AtalhosFinanceiro";
import { PendenciasConferencia } from "@/src/components/office/PendenciasConferencia";
import { PortalPedidos } from "@/src/components/folha/PortalPedidos";

const ROLES = ["advogado", "apoio", "compliance", "contabil"] as const;
const ERR: Record<string, string> = {
  so_proprietario: "Só o proprietário pode fazer isso.", apoio_sem_conteudo: "O papel Apoio não pode registrar conteúdo de análise.",
  ja_convidado: "Esse e-mail já foi convidado.", convite_invalido: "Código inválido, vencido ou de outro e-mail.", membro_nao_encontrado: "Usuário não encontrado.",
  sem_permissao: "Seu papel não permite esta ação.", acesso_recusado: "Seu papel não permite esta ação.",
};
const MOD_DA_ABA: Record<string, string> = { Agenda: "agenda", Fiscal: "notas", Gestão: "financeiro" };  // Gestão do app › Funções por perfil
const TABS = ["Carteira", "CRM", "Agenda", "Publicacoes", "Gestão", "Estoque", "Fiscal", "Clientes", "Acompanhamento", "Serviços", "Pecas", "Tempo", "Vínculos", "Planejamento", "Relatorios", "RelEscritorio", "WhatsApp", "Equipe", "Conta"] as const;
type Aba = (typeof TABS)[number];
// Correção v3.0: áreas da barra por perfil; Atendimento/Clientes têm sub-abas. Equipe e Ajustes ficam atrás do avatar (Ajustes).
// Menu rápido inferior (desliza para os lados): todas as áreas do perfil; a seta do cabeçalho volta à página inicial do app.
// dez/2026: o mesmo escritório para todos os perfis (advocacia, contabilidade e empresa)
// ordem pedida: Início, Clientes (com os casos de cada um), Serviços, Tempo, Média, Fiscal, Calendário, CRM, Financeiro, Equipe, Conta (+ Adicionais no fim)
const AREAS_TODOS: [string, string, Aba[]][] = [["Início", "home-outline", ["Carteira"]], ["Clientes", "account-search-outline", ["Clientes"]], ["Serviços", "toolbox-outline", ["Serviços"]],
  ["Tempo de contribuição", "calculator-variant-outline", ["Tempo"]], ["Média e rendimentos", "cash-multiple", ["Vínculos"]], ["Planejamento", "chart-timeline-variant", ["Planejamento"]], ["Fiscal", "file-document-outline", ["Fiscal"]],
  ["Calendário", "calendar-month-outline", ["Agenda"]], ["Publicações", "newspaper-variant-outline", ["Publicacoes"]], ["CRM", "view-column-outline", ["CRM"]], ["Financeiro", "finance", ["Gestão"]], ["Equipe", "account-group-outline", ["Equipe"]], ["Conta", "account-cog-outline", ["Conta"]]];
// dez/2026 (v2): menu por perfil. CRM e Relatórios soltos; Administrador reúne o fluxo de caixa e a gestão do próprio escritório, Equipe e Publicações (DJEN).
// Advocacia: + Acompanhamento e Peças e análises. Contabilidade: + Acompanhamento, sem Tempo e Média. Empresa: sem Tempo e Média.
const AREA_ADMIN: [string, string, Aba[]] = ["Administrador", "shield-account-outline", ["Gestão", "Equipe", "Publicacoes"]];
const A = (n: string) => AREAS_TODOS.find(([x]) => x === n)!;
const ACOMP: [string, string, Aba[]] = ["Acompanhamento", "timeline-clock-outline", ["Acompanhamento"]];
const PECAS: [string, string, Aba[]] = ["Peças e análises", "file-document-edit-outline", ["Pecas"]];
const RELS: [string, string, Aba[]] = ["Relatórios", "file-chart-outline", ["Relatorios"]];
const WA: [string, string, Aba[]] = ["WhatsApp", "whatsapp", ["WhatsApp"]];  // dez/2026: caixa de conversas e conexão por QR code no menu
const ESTOQUE: [string, string, Aba[]] = ["Estoque", "barcode-scan", ["Estoque"]];  // empresa: estoque em aba própria (fora do Financeiro)
const AREAS: Record<string, [string, string, Aba[]][]> = {
  escritorio: [A("Início"), A("Clientes"), ACOMP, A("Serviços"), PECAS, A("Tempo de contribuição"), A("Média e rendimentos"), A("Planejamento"), A("Fiscal"), A("Calendário"), A("CRM"), WA, RELS, AREA_ADMIN, A("Conta")],
  contabil: [A("Início"), A("Clientes"), ACOMP, A("Serviços"), A("Fiscal"), A("Calendário"), A("CRM"), WA, RELS, AREA_ADMIN, A("Conta")],
  empresa: [A("Início"), A("Clientes"), A("Serviços"), ESTOQUE, A("Fiscal"), A("Calendário"), A("CRM"), WA, RELS, AREA_ADMIN, A("Conta")],
};
// Peças e análises: todas as peças, recursos, pareceres e análises, um por cartão
const FAMILIAS_PECAS = ["prev-adm", "prev-jud", "defesa_e_parecer", "pecas_judiciais", "proprios-prev", "proprios-cont"];
const FISCAL_SERVICOS: [string, string, string, string][] = [["resumo", "Resumo fiscal", "chart-box-outline", "Notas emitidas, impostos do mês e pendências"], ["nfe", "Emitir NF-e", "file-document-edit-outline", "Nota de produto e cupom (NFC-e), com preencher igual à última"],
  ["nfse", "Notas e guias (NFS-e, DAS)", "receipt-text-outline", "Nota de serviço, cancelamento, DAS do Simples e guias"], ["esocial", "eSocial", "account-hard-hat-outline", "Eventos de folha, admissões, afastamentos e retornos"],
  ["fgts", "FGTS Digital", "bank-outline", "Guias do FGTS, conferência e prazos"], ["integra", "Integra Contador", "cloud-sync-outline", "Situação fiscal, DAS, parcelamentos, declarações e caixa postal da Receita"],
  ["acbr", "Consultas ACBr", "magnify", "CNPJ, CEP, situação de notas na SEFAZ e certificados"], ["fontes", "Fontes oficiais", "book-open-outline", "Leis, instruções e manuais usados nos cálculos"]];
const SEL_KEY = "office_cliente_caso";  // cliente e caso escolhidos (voltam ao abrir de novo)
const SUB_LABEL: Record<string, string> = { CRM: "CRM", Clientes: "Clientes", "Serviços": "Serviços", Carteira: "Visão geral", "Gestão": "Fluxo de caixa e gestão", Equipe: "Equipe", Publicacoes: "Publicações" };
// perfis prontos: o que cada pessoa adicionada pode fazer
const ROLE_DESC: Record<string, string> = { advogado: "Casos, serviços, peças e pareceres (com OAB)", apoio: "Cadastra clientes, documentos e prazos; não apaga nem vê análises", compliance: "Consulta, auditoria e relatórios, sem editar", contabil: "Fiscal, folha, notas e financeiro" };
const ROLE_LABEL: Record<string, string> = { proprietario: "Proprietário", advogado: "Advogado", apoio: "Apoio", compliance: "Compliance", contabil: "Contábil" };

/** Etapa 1: escritório (ou contábil/empresa), equipe com papéis fechados e clientes isolados por escritório. */
export default function Escritorio() {
  const [mine, setMine] = useState<any[] | null>(null);
  const [d, setD] = useState<any>(null);
  const [clients, setClients] = useState<any[]>([]);
  const router = useRouter();
  const [inv, setInv] = useState({ email: "", role: "apoio" as string });
  const [cli, setCli] = useState({ name: "", contact: "" });
  const [msg, setMsg] = useState<{ ok: boolean; t: string } | null>(null);
  const [fichaCli, setFichaCli] = useState<string | null>(null);
  const djenY = useRef(0);
  const trilhaY = useRef(0);  // Serviços: rola até o passo do cliente quando ele falta
  const rolagem = useRef<{ scrollTo: (o: { y: number; animated: boolean }) => void } | null>(null);
  const [busy, setBusy] = useState(false);
  const [cur, setCur] = useState<string | null>(null);
  const [lastCode, setLastCode] = useState<string | null>(null);
  const [cases, setCases] = useState<any[]>([]);
  const [caseTitle, setCaseTitle] = useState("");
  const [check, setCheck] = useState<Record<string, boolean>>({});
  const [tab, setTab] = useState<Aba>("Carteira");
  useEffect(() => { rolagem.current?.scrollTo({ y: 0, animated: false }); }, [tab]);  // cada área abre no topo
  const [casoAba, setCasoAba] = useState<string | null>(null);
  const [cliAtivo, setCliAtivo] = useState<string | null>(null);  // troca rápida: cliente em foco nas telas do escritório
  const [trocarCli, setTrocarCli] = useState(false);
  // dez/2026: cliente e caso escolhidos valem para todos os serviços e ficam guardados (ao voltar, tudo como deixou)
  const escolherCliente = (id: string) => {
    setCliAtivo(id);
    const cs0 = cases.filter((x) => x.client_id === id);
    const guardado = selRef.current.casos[id];
    const caso = (guardado && cs0.find((x) => x.case_id === guardado)?.case_id) || cs0.find((x) => !["encerrado", "arquivado"].includes(x.status))?.case_id || cs0[0]?.case_id || null;
    setCasoAba(caso);
    selRef.current = { cli: id, casos: { ...selRef.current.casos, ...(caso ? { [id]: caso } : {}) } };
    AsyncStorage.setItem(SEL_KEY, JSON.stringify(selRef.current)).catch(() => {});
  };
  const escolherCaso = (caso: string) => {
    setCasoAba(caso);
    if (cliAtivo) { selRef.current = { cli: cliAtivo, casos: { ...selRef.current.casos, [cliAtivo]: caso } }; AsyncStorage.setItem(SEL_KEY, JSON.stringify(selRef.current)).catch(() => {}); }
  };
  const selRef = useRef<{ cli: string | null; casos: Record<string, string> }>({ cli: null, casos: {} });
  const casosDoCli = cases.filter((x) => x.client_id === cliAtivo);
  // cliente escolhido em qualquer tela: Tempo e Média abrem o caso dele
  const casoSel = (casoAba && (!cliAtivo || cases.find((x) => x.case_id === casoAba)?.client_id === cliAtivo) ? casoAba : null) || cases.find((x) => x.client_id === cliAtivo && !["encerrado", "arquivado"].includes(x.status))?.case_id || casoAba;
  const novoClienteRapido = async (nome: string) => {  // calendário: cadastra só com o nome
    try { const r = await api<any>("/office/clients", { method: "POST", body: JSON.stringify({ name: nome, contact: "" }), ...oh(cur) }); load(); return r.client_id as string; }
    catch { setMsg({ ok: false, t: "Não foi possível cadastrar agora." }); return null; }
  };  // caso aberto a partir de Casos
  const [fiscalSel, setFiscalSel] = useState<string | null>(null);  // Fiscal: um serviço por vez
  const [alvoK, setAlvoK] = useState(0);
  const [empK, setEmpK] = useState(0);  // troca da empresa ativa: recarrega a visão e o financeiro dela  // tour com serviço-alvo: reabre a tela da integração já nesse serviço
  const [tourDestaque, setTourDestaque] = useState<string | null>(null);  // passo do tour fora das áreas (Adicionais)  // Acesso rápido: últimas 5 funções usadas
  const [novoCli, setNovoCli] = useState(false);
  const [voltarServicos, setVoltarServicos] = useState(false);
  const [cliNovoNome, setCliNovoNome] = useState("");  // cliente recém-cadastrado pelo passo 1 de Serviços  // cadastro aberto pelo passo 1 de Serviços: ao salvar, volta para lá
  const [outro, setOutro] = useState(false);
  const { perfil: perfilParam, servico: servicoParam, aba: abaParam, tour: tourParam, tipo: tipoParam, fiscal: fiscalParam, caso: casoParam, docs: docsParam } = useLocalSearchParams<{ perfil?: string; servico?: string; aba?: string; tour?: string; tipo?: string; fiscal?: string; caso?: string; docs?: string }>();
  useEffect(() => {  // serviço do Jurídico que leva ao Tempo de contribuição: já abre o cliente e o caso escolhidos
    const c = casoParam && cases.find((x) => x.case_id === casoParam);
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (c) { setCliAtivo(c.client_id); setCasoAba(c.case_id); }
  }, [casoParam, cases]);
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => { if (fiscalParam) setFiscalSel(fiscalParam); }, [fiscalParam]);  // serviço de integração tocado no catálogo
  // eslint-disable-next-line react-hooks/set-state-in-effect
  useEffect(() => { if (tab === "Estoque" && d?.office?.kind && d.office.kind !== "empresa") setTab("Carteira"); }, [tab, d?.office?.kind]);  // estoque é só da empresa
  useEffect(() => { if (abaParam === "Casos") setTab("Clientes"); else if (abaParam && (TABS as readonly string[]).includes(abaParam)) setTab(abaParam as Aba); }, [abaParam]);  // Casos agora fica dentro de Clientes  // atalho do menu da esquerda
  const { user: eu } = useAuth() as any;
  const perfilIni = perfilParam || (["escritorio", "contabil", "empresa"].includes(eu?.perfil_inicial) ? eu.perfil_inicial : undefined);  // não pergunta de novo o que já foi escolhido
  const [encerrado, setEncerrado] = useState(false);
  // veio de "Serviços dos outros perfis" sem espaço desse tipo: mostra a criação e depois abre o serviço
  const faltaEspaco = !!(servicoParam && perfilParam && mine && mine.length && !mine.some((m: any) => m.kind === perfilParam));
  const [rk, setRk] = useState(0);
  const seqRef = useRef(0);
  const { width } = useWindowDimensions();
  const wide = width >= 900;
  const oh = (id: string | null) => (id ? { headers: { "X-Office-Id": id } } : {});

  const [assento, setAssento] = useState<string | null>(null);
  const [gestIni, setGestIni] = useState<{ aba: string; tipo?: string; k: number } | null>(null);
  const perfilFeito = useRef(false);
  const load = useCallback(async () => {
    setAssento(null);
    try {
      ++seqRef.current;  // descarta respostas de uma troca anterior (evita lista do espaço antigo)
      // dez/2026: pedidos em paralelo e a tela só aparece quando tudo chegou (antes eram 5 em fila e a página surgia por partes)
      const [m0, esp0] = await Promise.all([api<any[]>("/offices/mine"), api<any>("/espacos").catch(() => null)]);
      let m = m0;
      const kindConta = (eu as any)?.perfil_inicial;
      if (!m.length && ["escritorio", "contabil", "empresa"].includes(kindConta) && !servicoParam) {  // dez/2026: a página fica ligada à conta, sem criar escritório
        await api("/offices", { method: "POST", body: JSON.stringify({ name: String(eu?.name || "Meu espaço").slice(0, 80), kind: kindConta }) }).catch(() => {});
        m = await api<any[]>("/offices/mine");
      }
      let esp = m.length ? (m0.length ? esp0 : await api<any>("/espacos").catch(() => null)) : null;
      // dez/2026: perfis autônomos — ao entrar num perfil (Jurídico, Contador ou Empresa) abre o espaço desse perfil; sem espaço dele, cria um novo (assinatura própria)
      // perfil pedido no link ou o perfil da conta (escolhido na tela de perfis); só na entrada: a troca manual pelo seletor continua valendo
      const pedido = ["escritorio", "contabil", "empresa"].includes(String(perfilParam)) ? String(perfilParam) : ["escritorio", "contabil", "empresa"].includes(kindConta) ? kindConta : null;
      const alvo = !perfilFeito.current ? pedido : null;
      perfilFeito.current = true;
      if (perfilParam) router.setParams({ perfil: undefined } as any);
      const atualK = m.find((x: any) => x.office_id === esp?.espacos?.find((e: any) => e.atual)?.office_id)?.kind || m[0]?.kind;
      if (alvo && m.length && atualK !== alvo && !servicoParam) {
        let dele = m.find((x: any) => x.kind === alvo && x.role === "proprietario") || m.find((x: any) => x.kind === alvo);
        if (!dele) {
          const nomeNovo = `${String(eu?.name || "Meu espaço").slice(0, 60)} · ${alvo === "contabil" ? "Contador" : alvo === "empresa" ? "Empresa" : "Jurídico"}`;
          const r = await api<any>("/offices", { method: "POST", body: JSON.stringify({ name: nomeNovo, kind: alvo }) }).catch(() => null);
          m = await api<any[]>("/offices/mine");
          dele = m.find((x: any) => x.office_id === r?.office_id) || m.find((x: any) => x.kind === alvo);
        }
        if (dele) {
          await api("/espacos/ativo", { method: "POST", body: JSON.stringify({ office_id: dele.office_id }) }).catch(() => {});
          esp = await api<any>("/espacos").catch(() => esp);
        }
      }
      const id = esp?.espacos?.find((e: any) => e.atual)?.office_id || m[0]?.office_id || null;  // o espaço ativo vem da sessão
      if (id) {
        const [dm, cl, cs] = await Promise.all([api<any>("/office/members", oh(id)), api<any[]>("/office/clients", oh(id)), api<any[]>("/office/cases", oh(id))]);
        setClients(cl); setCases(cs); setD(dm);
        if (!selRef.current.cli) {  // volta com o cliente e o caso da última vez
          const g = JSON.parse((await AsyncStorage.getItem(SEL_KEY).catch(() => null)) || "null");
          if (g?.cli && cl.some((c: any) => c.client_id === g.cli)) { selRef.current = g; setCliAtivo(g.cli); if (g.casos?.[g.cli] && cs.some((c: any) => c.case_id === g.casos[g.cli])) setCasoAba(g.casos[g.cli]); }
        }
      } else { setD(null); setClients([]); setCases([]); }
      setCur(id); setMine(m);
    } catch (e: any) {
      const m = String(e?.message || "");
      if (m === "vinculo_encerrado") { setEncerrado(true); setCur(null); }
      else if (m.includes("AS-01")) setAssento(msgErro(e, "Todos os usuários do plano do seu escritório estão conectados."));  // barrado pelo limite: não é "sem escritório"
      else setMine([]);
    }
  }, [cur, eu, servicoParam, perfilParam, router]);
  useFocusEffect(useCallback(() => { load(); }, [load]));
  const [guia, setGuia] = useState(0);  // acesso guiado "Estou começando": etapa atual (0 = sem guia)
  // eslint-disable-next-line react-hooks/preserve-manual-memoization
  useFocusEffect(useCallback(() => { lerGuia().then((n) => { setGuia(n); if (n === 1 && (!abaParam || abaParam === "Clientes")) { setTab("Clientes"); setNovoCli(true); } }); }, [abaParam]));  // volta da trilha: a etapa já avançou
  const guiaPara = (n: number) => { setGuia(n); gravarGuia(n); };
  const irEtapa = (n: number) => {  // leva direto à tela da etapa
    setMsg(null);
    if (n <= 1) { setFichaCli(null); setTab("Clientes"); setNovoCli(true); }
    else if (n === 2) setTab("Serviços");
    else if (n <= 4) { setFichaCli(cliAtivo); setTab("Clientes"); }
    else setTab("Agenda");
  };

  const run = async (fn: () => Promise<any>, ok: string, after?: (r: any) => void) => {
    setBusy(true); setMsg(null);
    try { const r = await fn(); after?.(r); setMsg({ ok: true, t: ok }); await load(); }
    catch (e: any) { setMsg({ ok: false, t: ERR[String(e?.message || "")] || "Não foi possível agora. Confira os dados." }); }
    finally { setBusy(false); }
  };

  const owner = d?.role === "proprietario";
  const formCli = (foco: boolean) => (
    <>
      <Text style={styles.h}>Novo cliente</Text>
      <TextInput testID="office-client-name" autoFocus={foco} style={styles.input} value={cli.name} onChangeText={(v) => setCli({ ...cli, name: v })} placeholder="Nome do cliente" placeholderTextColor={colors.muted} />
      <TextInput testID="office-client-contact" style={styles.input} value={cli.contact} onChangeText={(v) => setCli({ ...cli, contact: v })} placeholder="Telefone com DDD ou e-mail" placeholderTextColor={colors.muted} />
      <PrimaryButton testID="office-client-add" title="Adicionar cliente" variant="outline" loading={busy} disabled={cli.name.trim().length < 2}
        onPress={() => run(() => api("/office/clients", { method: "POST", body: JSON.stringify(cli), ...oh(cur) }), guia === 1 ? "Cliente cadastrado. Etapa 2: escolha o serviço que ele precisa." : "Cliente adicionado.", (r: any) => { setCliNovoNome(cli.name); setCli({ name: "", contact: "" }); setNovoCli(false);
          if (guia === 1 && r?.client_id) { guiaPara(2); setCliAtivo(r.client_id); setTab("Serviços"); return; }  // guia: segue sozinho
          if (voltarServicos) { setVoltarServicos(false); if (r?.client_id) escolherCliente(r.client_id); setTab("Serviços"); } })} />
      {foco ? <Pressable testID="clientes-form-cancelar" onPress={() => { setNovoCli(false); setVoltarServicos(false); }} style={{ minHeight: 44, justifyContent: "center", alignItems: "center" }} accessibilityRole="button"><Text style={styles.small}>Cancelar</Text></Pressable> : null}
    </>
  );

  const areas = (AREAS[d?.office?.kind] || AREAS.escritorio)  // apoio não vê Financeiro nem Fiscal (sai a sub-aba; a área some se ficar vazia)
    .map(([n, i, ts]) => [n, i, d?.role === "apoio" ? ts.filter((t) => t !== "Gestão" && t !== "Fiscal" && t !== "Estoque") : ts] as [string, string, Aba[]])
    .map(([n, i, ts]) => [n, i, ts.filter((t) => t !== "Publicacoes" || (!d?.modulos_desligados?.includes("djen") && (d?.office?.kind === "escritorio" ? ["advogado", "proprietario"].includes(d?.role) : d?.role !== "apoio")))] as [string, string, Aba[]])
    .map(([n, i, ts]) => [n, i, d?.role === "apoio" ? ts.filter((t) => t !== "Relatorios") : ts] as [string, string, Aba[]])
    .map(([n, i, ts]) => [n, i, ts.filter((t) => !(MOD_DA_ABA[t] && d?.modulos_desligados?.includes(MOD_DA_ABA[t])))] as [string, string, Aba[]])  // módulo desligado no perfil: a aba some
    .map(([n, i, ts]) => [n, i, d?.areas ? ts.filter((t) => !AREA_DA_ABA[t] || d.areas.includes(AREA_DA_ABA[t])) : ts] as [string, string, Aba[]]).filter(([, , ts]) => ts.length);  // serviços liberados para a função  // Publicações: advogado (OAB) ou contabilidade/empresa (por nome)
  const atual = areas.find(([, , ts]) => ts.includes(tab)) || (tab === "RelEscritorio" ? areas[0] : undefined);  // Relatórios do escritório: aberto pelo Início
  const subs = atual && atual[2].length > 1 && atual[2].includes(tab) ? atual[2] : null;
  const subRotulo = (t: string) => (t === atual?.[0] ? "Cadastro" : SUB_LABEL[t]);  // a subseção nunca repete o nome da área
  // computador: o menu rápido vira o menu da esquerda; celular: barra inferior que desliza
  const lado = width >= 1024;

  const irArea = (nome: string) => { setFichaCli(null); setGestIni(null); setTab(areas.find(([n]) => n === nome)![2][0]); };
  const barra = <BarraInferior lateral={lado} areas={[...areas.map(([nome, icone, ts]) => ({ id: nome, rotulo: !lado && nome === "Tempo de contribuição" ? "Tempo" : !lado && nome === "Média e rendimentos" ? "Média" : !lado && nome === "Administrador" ? "Admin" : nome, icone, testID: `office-tab-${ts[0]}` })),
    ...(d?.office?.kind === "empresa" && lado ? [{ id: "/os?filtro=aberta", rotulo: "Serviços em aberto", icone: "clipboard-clock-outline", testID: "office-tab-os-abertas" }, { id: "/folha?ponto=1", rotulo: "Ponto e presença", icone: "fingerprint", testID: "office-tab-ponto" }] : []),
    { id: "__adicionais", rotulo: "Adicionais", icone: "cart-plus", testID: "office-tab-adicionais", destaque: true }]} ativa={tourDestaque || atual?.[0]}
    aoTrocar={(nome) => { if (nome === "__adicionais") router.push("/adicionais" as any); else if (nome.startsWith("/")) router.push(nome as any); else irArea(nome); }} />;
  // sem espaço ainda (tela de criar o escritório): o computador mantém o menu da esquerda do app
  const menuApp = <BarraInferior lateral areas={[["/(tabs)", "Início", "home-outline"], ["/(tabs)/documentos", "Documentos", "folder-outline"], ["/comecar", "Estou começando", "map-marker-path"], ["/(tabs)/profile", "Conta", "account-outline"]].map(([id, rotulo, icone]) => ({ id, rotulo, icone, testID: `office-menu-app-${rotulo}` }))}
    aoTrocar={(id) => router.push(id as any)} />;
  return (
    <View style={[styles.root, lado && { flexDirection: "row" }]}>
      {d && !faltaEspaco && lado ? barra : lado && mine && (!mine.length || faltaEspaco) ? menuApp : null}
      <View style={{ flex: 1, minWidth: 0 }}>
      <ScreenHeader title={(d?.office?.kind || perfilParam || eu?.perfil_inicial) === "contabil" ? "Minha contabilidade" : (d?.office?.kind || perfilParam || eu?.perfil_inicial) === "empresa" ? "Minha empresa" : "Meu escritório"} onBack={() => router.replace("/(tabs)" as any)}
        acao={tab === "Conta" ? { texto: "Trocar perfil", icone: "account-switch-outline", testID: "office-trocar-perfil", onPress: () => router.push("/perfil-inicial" as any) }
          : { texto: "Ajustes", icone: "account-cog-outline", testID: "office-ajustes", onPress: () => setTab("Conta") }} />
      {d && !faltaEspaco && subs ? (
        <View style={styles.bar}>
          <View style={[styles.barIn, wide && { flexDirection: "row", alignItems: "center" }]}>
            {subs ? <View style={wide ? { flexShrink: 0, minWidth: 130 * subs.length } : undefined}><Segmentado testID="office-subabas" abas={subs.map((t) => ({ valor: t, titulo: subRotulo(t), testID: `office-sub-${t}` }))} valor={tab} onEscolher={setTab} /></View> : null}
          </View>
        </View>
      ) : null}
      <ScrollView ref={rolagem as any} contentContainerStyle={{ padding: wide ? spacing.xl : spacing.md, gap: spacing.md, paddingBottom: spacing.xl, width: "100%", alignSelf: "center" }}>
        {d && !faltaEspaco ? <CreditosPill /> : null}
        {d && !faltaEspaco && (clients.length > 0 || ["Serviços", "Pecas", "Tempo", "Vínculos"].includes(tab)) && ["Tempo", "Vínculos", "Serviços", "Pecas", "Agenda", "Acompanhamento", "Relatorios"].includes(tab) ? (
          <View style={styles.faixaCli} testID="faixa-cliente">
            <MaterialCommunityIcons name="account-circle-outline" size={20} color={colors.brandPrimary} />
            <Text style={[styles.small, { flex: 1, color: colors.onSurface, fontWeight: "700" }]} numberOfLines={2}>Cliente: {clients.find((c) => c.client_id === cliAtivo)?.name || "nenhum escolhido"}{cliAtivo && ["Tempo", "Vínculos", "Serviços", "Pecas"].includes(tab) ? ` · Caso: ${cases.find((c) => c.case_id === casoSel && c.client_id === cliAtivo)?.title || "nenhum aberto"}` : ""}</Text>
            <Pressable onPress={() => setTrocarCli(!trocarCli)} style={styles.faixaBtn} testID="faixa-cliente-trocar" accessibilityRole="button" accessibilityState={{ expanded: trocarCli }}><Text style={styles.faixaBtnT}>{trocarCli ? "Fechar" : "Trocar"}</Text></Pressable>
          </View>
        ) : null}
        {trocarCli && d && !faltaEspaco ? (
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs }} testID="faixa-cliente-lista">
            {clients.map((c) => (
              <Pressable key={c.client_id} onPress={() => { escolherCliente(c.client_id); setTrocarCli(false); }} style={[styles.faixaChip, cliAtivo === c.client_id && { backgroundColor: colors.brandPrimary }]} testID={`faixa-cli-${c.client_id}`} accessibilityRole="button">
                <Text style={[styles.small, { fontWeight: "700", color: cliAtivo === c.client_id ? colors.onBrandPrimary : colors.onSurface }]} numberOfLines={1}>{c.name}</Text>
              </Pressable>
            ))}
            <Pressable onPress={() => { setTrocarCli(false); setVoltarServicos(true); setFichaCli(null); setNovoCli(true); setTab("Clientes"); }} style={[styles.faixaChip, { borderColor: colors.brandPrimary }]} testID="faixa-cli-novo" accessibilityRole="button">
              <Text style={[styles.small, { fontWeight: "800", color: colors.brandPrimary }]}>+ Cadastrar cliente</Text>
            </Pressable>
          </ScrollView>
        ) : null}
        {d && !faltaEspaco && cliAtivo && ["Tempo", "Vínculos", "Serviços", "Pecas"].includes(tab) && casosDoCli.length > 1 && trocarCli ? (
          <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ gap: spacing.xs, alignItems: "center" }} testID="faixa-caso-lista">
            <Text style={styles.small}>Caso:</Text>
            {casosDoCli.map((c) => (
              <Pressable key={c.case_id} onPress={() => { escolherCaso(c.case_id); setTrocarCli(false); }} style={[styles.faixaChip, casoSel === c.case_id && { backgroundColor: colors.brandPrimary }]} testID={`faixa-caso-${c.case_id}`} accessibilityRole="button" accessibilityState={{ selected: casoSel === c.case_id }}>
                <Text style={[styles.small, { fontWeight: "700", color: casoSel === c.case_id ? colors.onBrandPrimary : colors.onSurface }]} numberOfLines={1}>{c.title}</Text>
              </Pressable>
            ))}
          </ScrollView>
        ) : null}
        {msg ? <Text testID="office-msg" style={[styles.t, { color: msg.ok ? colors.success : colors.error, fontWeight: "700" }]}>{msg.t}</Text> : null}
        {assento ? (
          <View style={styles.card} testID="office-assento-bloqueado">
            <Text style={[styles.t, { color: colors.error, fontWeight: "700" }]}>{assento}</Text>
            <PrimaryButton testID="office-assento-tentar" title="Tentar de novo" onPress={() => { setRk((x: number) => x + 1); load(); }} />
          </View>
        ) : null}
        {d && !faltaEspaco && guia > 0 ? <GuiaEtapas etapa={guia} onIr={irEtapa} onSair={() => guiaPara(0)}
          onProxima={() => { if (guia >= 5) { guiaPara(0); setMsg({ ok: true, t: "Guia concluído. Você pode reabrir em Estou começando." }); } else { guiaPara(guia + 1); irEtapa(guia + 1); } }} /> : null}
        {d && !faltaEspaco && tourParam === "1" ? <TourEscritorio uid={eu?.user_id} forcar kind={d.office?.kind || "escritorio"} onAba={(a, f, al) => { setFichaCli(null); setTourDestaque(a === "__adicionais" ? a : null); if (al) { definirAlvo(al); setAlvoK((k) => k + 1); } if (f) setFiscalSel(f); if ((TABS as readonly string[]).includes(a)) setTab(a as Aba); }} /> : null}
        {mine && mine.length > 0 && !outro && !faltaEspaco && tab === "Conta" ? (
          <EspacoSeletor recarregar={rk} sujo={!!(cli.name || caseTitle || inv.email)} onTrocou={(id) => { setCli({ name: "", contact: "" }); setCaseTitle(""); setTab("Carteira"); setCur(id); }} onAbrirOutro={() => setOutro(true)} />
        ) : null}
        {encerrado ? (
          <View style={styles.card} testID="office-vinculo-encerrado">
            <Text style={styles.t}>Seu acesso a este espaço foi encerrado pelo administrador.</Text>
            <PrimaryButton testID="office-encerrado-ok" title="Entendi" onPress={() => { setEncerrado(false); setRk(rk + 1); load(); }} />
          </View>
        ) : null}
        {!d && !encerrado && !assento && !(mine && (!mine.length || outro || faltaEspaco)) ? <Esqueleto wide={wide} testID="office-carregando" /> : null}
        {mine && (!mine.length || outro || faltaEspaco) ? (
          <PrimeiroAto inicial={perfilIni} reduzido={outro || faltaEspaco} onCancelar={() => { setOutro(false); if (faltaEspaco) router.back(); }} onCriado={() => {
            setOutro(false); setCur(null); setRk(rk + 1); setMsg({ ok: true, t: "Espaço criado." });
            if (servicoParam) router.replace({ pathname: "/espaco-servico/[slug]", params: { slug: String(servicoParam) } } as any);  // volta sozinho ao serviço escolhido
            else load();
          }} />
        ) : null}

        {d && !outro && !faltaEspaco ? (<Blocos>
          {tab === "Conta" || tab === "Equipe" ? <View style={styles.card} testID="office-team">
            <Text style={styles.h}>{d.office.name}</Text>
            <Text style={styles.small}>Seu papel: {ROLE_LABEL[d.role]}</Text>
            {d.members.map((m: any) => (
              <View key={m.email + m.status} style={styles.memberRow}>
                <View style={styles.memberInfo}>
                  <Text style={styles.t} numberOfLines={1} ellipsizeMode="middle">{m.email}</Text>
                  <Text style={styles.small}>{ROLE_LABEL[m.role]} · {m.status}</Text>
                </View>
                {owner && m.role !== "proprietario" && m.status !== "inativo" ? (
                  <Pressable testID={`office-deactivate-${m.email}`} accessibilityRole="button" accessibilityLabel={`Desativar ${m.email}`} disabled={busy}
                    style={({ pressed }) => [styles.smallBtn, { opacity: busy ? 0.5 : pressed ? 0.7 : 1 }]}
                    onPress={() => run(() => api(`/office/members/${encodeURIComponent(m.email)}/deactivate`, { method: "POST", ...oh(cur) }), "Usuário desativado.")}>
                    <Text style={styles.smallBtnText}>Desativar</Text>
                  </Pressable>
                ) : null}
              </View>
            ))}
            {owner ? (<>
              <UsuarioExtra membros={d.members.filter((m: any) => m.status === "ativo" || m.status === "convidado").length} />
              <TextInput testID="office-invite-email" style={styles.input} value={inv.email} onChangeText={(v) => setInv({ ...inv, email: v })} autoCapitalize="none" keyboardType="email-address" placeholder="E-mail da pessoa a adicionar" placeholderTextColor={colors.muted} />
              <Text style={styles.small}>Escolha um perfil pronto para a pessoa:</Text>
              <View style={styles.wrap}>
                {ROLES.map((r) => { const on = inv.role === r; return (
                  <Pressable key={r} testID={`office-role-${r}`} onPress={() => setInv({ ...inv, role: r })} accessibilityRole="radio" accessibilityState={{ selected: on }} aria-checked={on}
                    style={[styles.tab, { flexDirection: "column", flexGrow: 1, flexBasis: 220, alignItems: "flex-start", gap: 2, minHeight: 64, paddingVertical: spacing.sm }, on && styles.tabOn]}>
                    <Text style={[styles.tabT, on && styles.tabTOn]}>{ROLE_LABEL[r]}</Text>
                    <Text style={[styles.small, on && { color: colors.onBrandPrimary }]}>{ROLE_DESC[r]}</Text>
                  </Pressable>); })}
              </View>
              <PrimaryButton testID="office-invite" title="Adicionar usuário" loading={busy} disabled={!inv.email.includes("@")}
                onPress={() => run(() => api("/office/invites", { method: "POST", body: JSON.stringify(inv), ...oh(cur) }), "Convite enviado por e-mail.", (r) => { setLastCode(r.invite_token); setInv({ email: "", role: inv.role }); })} />
              {lastCode ? <Text style={styles.small} selectable testID="office-last-code">Código do último convite (vale 7 dias): {lastCode}</Text> : null}
            </>) : null}
          </View> : null}
          {tab === "Equipe" && owner ? <><PortalPedidos /><FuncoesServicos /></> : null}
          {compraNoApp() && tab === "Conta" && cur ? <Pressable testID="office-open-plans" style={styles.planLink} onPress={() => router.push({ pathname: "/planos", params: { office: cur } } as any)} accessibilityRole="button">
            <View style={{ flex: 1 }}><Text style={styles.h}>Planos</Text><Text style={styles.small}>Básico, Intermediário, Pró e Volume, com franquia mensal</Text></View>
            <MaterialCommunityIcons name="chevron-right" size={26} color={colors.muted} />
          </Pressable> : null}
          {tab === "Conta" && cur && ["proprietario", "contabil", "compliance"].includes(d.role) ? <BillingCard officeId={cur} owner={owner} /> : null}
          {tab === "Conta" && cur && owner ? <ExcluirEspaco officeId={cur} /> : null}
          {tab === "Conta" && cur && d.role !== "apoio" ? <BrandCard officeId={cur} owner={owner} onNome={load} kind={d.office?.kind} /> : null}
          {tab === "Conta" && cur && d.role !== "apoio" ? <PaginaCard officeId={cur} owner={owner} /> : null}
          {tab === "Conta" ? <SuporteIA /> : null}
          {tab === "Conta" ? <PrimaryButton testID="office-ajuda" title="Ajuda e suporte" variant="outline" onPress={() => router.push("/help" as any)} /> : null}
          {(tab === "Tempo" || tab === "Vínculos" || tab === "Planejamento") && cur ? <AbaTempoVinculos key={`${tab}-${cliAtivo || ""}-${casoSel || ""}`} tipo={tab === "Tempo" ? "tempo" : tab === "Planejamento" ? "planejamento" : "vinculos"} casos={cases} clientes={clients} cliente={cliAtivo} caso={casoSel} onEscolherCliente={() => { setTrocarCli(true); rolagem.current?.scrollTo({ y: 0, animated: true }); }} onIrMedia={(c) => { setCasoAba(c); setTab("Vínculos"); }} onIrTempo={(c) => { setCasoAba(c); setTab("Tempo"); }} docsAbertos={docsParam === "1"}
            onAbrirCasos={() => { setFichaCli(cliAtivo); setTab("Clientes"); }} /> : null}
          {tab === "Acompanhamento" ? <LinhaDoTempo cid={cliAtivo} onEscolher={() => setTrocarCli(true)} onIr={(a, caso) => { if (caso) escolherCaso(caso); setFichaCli(a === "Clientes" ? cliAtivo : null); setTab((TABS as readonly string[]).includes(a) ? (a as Aba) : "Clientes"); }} /> : null}
          {tab === "Relatorios" ? <RelatoriosCliente cid={cliAtivo} onEscolher={() => setTrocarCli(true)} /> : null}
          {tab === "RelEscritorio" ? <RelatoriosEscritorio kind={d.office?.kind || "escritorio"} onIr={(a) => setTab(a as Aba)} /> : null}
          {tab === "Pecas" && cur ? <CasosTrilha soFamilias={FAMILIAS_PECAS} apoio={d.role === "apoio"} onAbrirAba={(a, f) => { if (f) setFiscalSel(f); setTab(a as Aba); }} key={`pc-${cliAtivo || ""}-${casoSel || ""}`} onFaltaCliente={() => { setTrocarCli(true); rolagem.current?.scrollTo({ y: 0, animated: true }); }} clienteNovo={cliAtivo} clienteNovoNome={clients.find((c) => c.client_id === cliAtivo)?.name} casoAtivo={casoSel} onCliente={escolherCliente} kind={d.office.kind} casos={cases} clientes={clients} officeId={cur} onNovoCliente={() => { setVoltarServicos(true); setNovoCli(true); setTab("Clientes"); }} onCasoCriado={load} /> : null}
          {tab === "Serviços" && cur && d.role !== "apoio" ? <Largo><ContadorCreditos /></Largo> : null}
          {tab === "Serviços" && cur ? <Largo><View onLayout={(e) => { trilhaY.current = e.nativeEvent.layout.y; }}><CasosTrilha apoio={d.role === "apoio"} onAbrirAba={(a, f) => { if (f) setFiscalSel(f); setTab(a as Aba); }} onFaltaCliente={() => { setTrocarCli(true); rolagem.current?.scrollTo({ y: 0, animated: true }); }} key={`ct-${tipoParam || ""}-${cliAtivo || ""}-${casoSel || ""}`} casoAtivo={casoSel} onCliente={escolherCliente} tipoInicial={tipoParam} clienteNovo={cliAtivo} clienteNovoNome={clients.find((c) => c.client_id === cliAtivo)?.name || cliNovoNome} kind={d.office.kind} casos={cases} clientes={clients} officeId={cur} onNovoCliente={() => { setVoltarServicos(true); setNovoCli(true); setTab("Clientes"); }} onCasoCriado={load} /></View></Largo> : null}
          {tab === "Carteira" ? <Largo><EmpresaTopo nome={d.office.name} owner={owner} onNome={load} kind={d.office?.kind || "escritorio"} pode={(a) => areas.some(([, , ts]) => ts.includes(a as Aba))}
            onIr={(a, f) => { setFichaCli(null); if (f) setFiscalSel(f); setTab(a as Aba); }} /></Largo> : null}
          {tab === "Carteira" ? (<Largo>
            <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }} testID="inicio-botoes">
              {d.office?.kind !== "empresa" ? <Pressable testID="inicio-escolher-cliente" onPress={() => { setFichaCli(cliAtivo); setTab("Clientes"); }} style={[styles.iniBtn, { backgroundColor: colors.brandPrimary }]} accessibilityRole="button">
                <MaterialCommunityIcons name="account-search-outline" size={20} color={colors.onBrandPrimary} />
                <Text style={[styles.iniBtnT, { color: colors.onBrandPrimary }]} numberOfLines={1}>{cliAtivo ? `Cliente: ${clients.find((c) => c.client_id === cliAtivo)?.name || "escolher"}` : "Escolher cliente"}</Text>
              </Pressable> : null}
              {d.role !== "apoio" ? <Pressable testID="inicio-rel-escritorio" onPress={() => setTab("RelEscritorio")} style={styles.iniBtn} accessibilityRole="button">
                <MaterialCommunityIcons name="file-chart-outline" size={20} color={colors.brandPrimary} />
                <Text style={styles.iniBtnT} numberOfLines={1}>{d.office?.kind === "empresa" ? "Relatórios da empresa" : d.office?.kind === "contabil" ? "Relatórios da contabilidade" : "Relatórios do escritório"}</Text>
              </Pressable> : null}
            </View>
          </Largo>) : null}
          {tab === "Carteira" && cur ? <Largo><FaixaTeste oid={cur} /></Largo> : null}
          {tab === "Carteira" && cur && owner ? <Largo><BoasVindasPerfil officeId={cur} /></Largo> : null}
          {tab === "Carteira" && d.role !== "apoio" && (!d.areas || d.areas.includes("financeiro")) ? <PendenciasConferencia /> : null}
          {tab === "Agenda" ? <><AgendaEscritorio key={`ag-${cliAtivo || ""}`} clients={clients} clienteAtivo={cliAtivo} onNovoCliente={novoClienteRapido} />{d.office?.kind === "escritorio" ? ((d.role === "advogado" || d.role === "proprietario") ? <DjenCalendario /> : null) : d.role !== "apoio" ? <DjenCalendario /> : null}</> : null}
          {tab === "Carteira" && d.office?.kind === "empresa" && d.role !== "apoio" ? <EmpresasGrupo onTrocar={() => setEmpK((k) => k + 1)} /> : null}
          {tab === "Carteira" && d.office?.kind === "empresa" && d.role !== "apoio" ? <Largo><EmpresaVisao key={`ev-${empK}`} wide={wide} onAbrir={(aba, tipo) => { setGestIni({ aba, tipo, k: Date.now() }); if (aba === "nfse" || aba === "imp") setFiscalSel("nfse"); setTab(aba === "nfse" || aba === "imp" ? "Fiscal" : aba === "est" || aba === "venda" ? "Estoque" : "Gestão"); }} /></Largo> : null}
          {tab === "Carteira" && !(d.office?.kind === "empresa" && d.role !== "apoio") ? <Largo><PainelInicio permitida={(a) => !d.areas || !AREA_DA_ABA[a] || d.areas.includes(AREA_DA_ABA[a])} nome={eu?.name} escritorio={d.office?.name} kind={d.office?.kind} onIr={(a, f) => { setFichaCli(null); if (f) setFiscalSel(f); setTab(a as Aba); }} clients={clients} cases={cases} wide={wide} podeRelatorio={d.role !== "apoio"}
            onVerClientes={() => { setFichaCli(null); setTab("Clientes"); }} onVerAgenda={() => setTab("Agenda")} onAbrirCliente={(id) => { setFichaCli(id); setTab("Clientes"); }} /></Largo> : null}
          {tab === "Gestão" && cur && d.role !== "apoio" ? <>
            <ResumoConta />
            <AtalhosFinanceiro kind={d.office?.kind || "escritorio"} />
            {/* os painéis fiscais ficam só na aba Fiscal (não repetir no Financeiro) */}
            <GestaoCard key={`${cur}-${gestIni?.k || 0}-${empK}`} kind={d.office?.kind || "escritorio"} abaInicial={gestIni?.aba} tipoInicial={gestIni?.tipo} />
            {/* dez/2026: a Conta Digital é a principal; a conta Asaas própria fica numa faixa recolhida */}
            <Recolhivel testID="gestao-asaas-propria" titulo="Integrar a conta Asaas própria do escritório" resumo="Opcional: ligue a sua conta Asaas para ver o saldo e cobrar clientes por ela."><FinanceiroAsaas owner={owner} /></Recolhivel>
          </> : null}
          {tab === "Estoque" && cur && d.role !== "apoio" && d.office?.kind === "empresa" ? <Estoque key={`est-${cur}-${gestIni?.k || 0}-${empK}`} venda={gestIni?.aba === "venda"} /> : null}
          {tab === "Fiscal" && cur && d.role !== "apoio" ? <>
            {/* uma tela por serviço: o usuário escolhe o serviço fiscal e a tela foca nele */}
            <View style={styles.card} testID="fiscal-escolha">
              <Text style={styles.h}>Qual serviço fiscal?</Text>
              <View style={{ flexDirection: "row", flexWrap: "wrap", gap: spacing.sm }}>
                {FISCAL_SERVICOS.map(([id, nome, icone, desc]) => { const on = fiscalSel === id; return (
                  <Pressable key={id} testID={`fiscal-servico-${id}`} onPress={() => setFiscalSel(on ? null : id)} accessibilityRole="button" accessibilityState={{ selected: on }} aria-selected={on}
                    style={[styles.tab, { flexDirection: "column", flexGrow: 1, flexBasis: 240, maxWidth: 420, gap: 4, minHeight: 72, paddingVertical: spacing.sm, alignItems: "flex-start" }, on && styles.tabOn]}>
                    <View style={{ flexDirection: "row", alignItems: "center", gap: 6 }}><MaterialCommunityIcons name={icone as any} size={20} color={on ? colors.onBrandPrimary : colors.brandPrimary} />
                    <Text style={[styles.tabT, on && styles.tabTOn]}>{nome}</Text></View>
                    <Text style={[styles.small, on && { color: colors.onBrandPrimary }]}>{desc}</Text>
                  </Pressable>); })}
              </View>
            </View>
            {!fiscalSel ? <ContadorCreditos /> : null}
            {!fiscalSel ? <View style={styles.card}><CatalogoIntegracoes idPrefixo="fiscal-intcat" onAbrir={(f) => setFiscalSel(f)} /></View> : null}
            {fiscalSel === "resumo" ? <FiscalResumo /> : null}
            {fiscalSel === "nfe" ? <NfeGuiada /> : null}
            {fiscalSel === "nfse" || fiscalSel === "integra" ? <CrmAutomacoes /> : null}
            {fiscalSel === "nfse" ? <GestaoCard key={`f-${cur}-${gestIni?.k || 0}`} kind={d.office?.kind || "escritorio"} abaInicial={gestIni?.aba || "nfse"} tipoInicial={gestIni?.tipo} fiscal /> : null}
            {fiscalSel === "esocial" ? <EsocialCard key={`es-${alvoK}`} /> : null}
            {fiscalSel === "fgts" ? <FgtsCard key={`fg-${alvoK}`} /> : null}
            {fiscalSel === "integra" ? <IntegraContadorCard key={`ic-${alvoK}`} owner={owner} /> : null}
            {fiscalSel === "acbr" ? <AcbrConsole key={`acbr-${alvoK}`} /> : null}
            {fiscalSel === "fontes" ? <FontesTema tema="fiscal" testID="fiscal-fontes" /> : null}
          </> : null}
          {tab === "CRM" ? <CrmEscritorio key={cur || ""} wide={wide} /> : null}
          {tab === "WhatsApp" ? <CrmWhatsApp key={`wa-${cur || ""}`} wide={wide} /> : null}
          {tab === "Carteira" && d.role !== "apoio" && (!d.areas || d.areas.includes("crm")) ? <CrmInicio key={`ci-${cur}`} wide={wide} /> : null}
          {tab === "Publicacoes" && !d.modulos_desligados?.includes("djen") && (d.office?.kind === "escritorio" ? ["advogado", "proprietario"].includes(d.role) : d.role !== "apoio") ? <><Text style={styles.small}>{d.office?.kind === "escritorio" ? "Publicações do Diário de Justiça (DJEN) no nome do escritório ou do advogado com OAB cadastrada." : "Publicações do Diário de Justiça (DJEN) em que o nome acompanhado aparece como parte."} Toque numa publicação para criar o prazo no Calendário.</Text><DjenResumo onVer={() => rolagem.current?.scrollTo({ y: Math.max(djenY.current - spacing.md, 0), animated: true })} /><View onLayout={(e) => { djenY.current = e.nativeEvent.layout.y; }}><DjenCard porNome={d.office?.kind !== "escritorio"} /></View><DjenCalendario /></> : null}
          {tab === "Clientes" && novoCli ? <View style={[styles.card, { borderColor: colors.brandPrimary }]} testID="clientes-form">{formCli(true)}</View> : null}
          {tab === "Clientes" ? <ClientesServicos key={`${clients.length}-${fichaCli || ""}`} abrirId={fichaCli} clients={clients} onCadastrar={() => setNovoCli(true)}
            onSelecionar={(id) => { if (id) escolherCliente(id); }}
            casosDoCliente={(id, resultados) => <CasosCliente key={`cc-${id}`} fixo resultados={resultados} clienteInicial={id} clientes={clients} casos={cases} headers={oh(cur)}
              onExcluir={["apoio", "compliance"].includes(d.role) ? undefined : (cid) => run(() => api(`/office/cases/${cid}`, { method: "DELETE", ...oh(cur) }), "Caso excluído.", () => { if (casoAba === cid) setCasoAba(null); })}
              onTempo={(c) => { setMsg(null); escolherCaso(c); setTab("Tempo"); }} onMedia={(c) => { setMsg(null); escolherCaso(c); setTab("Vínculos"); }}
              onNovoCaso={(clientId) => { api("/office/clientes/" + clientId + "/pasta", { method: "POST", ...oh(cur) }).then(() => api<any[]>("/office/cases", oh(cur))).then((cs) => setCases(cs)).catch(() => {}); }}
              verificar={d.role === "apoio" ? (cid) => (
                <PrimaryButton testID={`office-verify-${cid}`} title={check[cid] === undefined ? "Verificar integridade (equipe)" : check[cid] ? "Íntegro ✓" : "Adulterado ✗"} variant={check[cid] === false ? "danger" : "outline"}
                  onPress={() => api<any>(`/office/cases/${cid}/verify`, oh(cur)).then((x) => setCheck((k) => ({ ...k, [cid]: x.ok }))).catch(() => setMsg({ ok: false, t: "Não foi possível verificar agora." }))} />
              ) : undefined} />}
            podeApagar={d.role !== "apoio"} onMudou={(t) => { setMsg({ ok: !/Não foi/.test(t), t }); load(); }}
            onAbrirCaso={(c) => run(() => api("/office/cases", { method: "POST", body: JSON.stringify({ title: `Atendimento de ${c.name}`, client_id: c.client_id }), ...oh(cur) }), "Caso aberto para o cliente.")} /> : null}
        </Blocos>) : null}
        {!encerrado && !faltaEspaco && tab === "Carteira" ? <><Secao t="Plano e uso" /><PainelEspaco key={rk} /></> : null}
        {tab === "Carteira" ? <Pressable testID="office-gestao-app" onPress={() => router.push((eu?.role === "admin" ? "/admin" : "/admin-login") as any)} accessibilityRole="link" accessibilityLabel="Gestão do app"
          style={{ alignSelf: "center", minHeight: 44, justifyContent: "center", paddingHorizontal: spacing.sm, marginTop: spacing.md }}><Text style={{ fontSize: fontSize.sm, color: colors.muted }}>Gestão do app</Text></Pressable> : null}
        {tab === "Carteira" ? <OfficialBanner testID="office-official-banner" /> : null}
      </ScrollView>
      </View>
      {d && !faltaEspaco && !lado ? barra : null}
    </View>
  );
}

function Secao({ t }: { t: string }) {  // título de seção do Início: o usuário sabe em que parte está
  return <Text style={styles.secao} accessibilityRole="header">{t}</Text>;
}

const styles = StyleSheet.create({
  iniBtn: { flexDirection: "row", alignItems: "center", gap: 8, minHeight: 48, paddingHorizontal: spacing.md, borderRadius: radius.md, borderWidth: 1.5, borderColor: colors.brandPrimary, backgroundColor: colors.surface, flexGrow: 1, flexBasis: 220, maxWidth: 380 },
  iniBtnT: { flexShrink: 1, fontSize: fontSize.base, fontWeight: "800", color: colors.brandPrimary },
  secao: { marginTop: spacing.sm, paddingBottom: 4, borderBottomWidth: 2, borderBottomColor: colors.brandPrimary, fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary, textTransform: "uppercase", letterSpacing: 0.5 },
  faixaCli: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  faixaBtn: { minHeight: 44, paddingHorizontal: spacing.sm, justifyContent: "center" },
  faixaBtnT: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  faixaChip: { minHeight: 44, maxWidth: 220, justifyContent: "center", paddingHorizontal: spacing.sm, borderRadius: 20, borderWidth: 1, borderColor: colors.border },
  rapido: { gap: spacing.xs, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.brandTertiary, backgroundColor: colors.surfaceSecondary },
  rapidoT: { fontSize: fontSize.base, fontWeight: "800", color: colors.onSurface },
  rapidoChip: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44, paddingHorizontal: spacing.md, borderRadius: 22, borderWidth: 1, borderColor: colors.brandPrimary, backgroundColor: colors.surface },
  rapidoChipT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  root: { flex: 1, backgroundColor: colors.surfaceSecondary },
  caseCard: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  caseIcon: { width: 44, height: 44, borderRadius: 10, backgroundColor: colors.brandTertiary, alignItems: "center", justifyContent: "center" },
  card: { gap: spacing.sm, padding: spacing.md, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  bar: { borderBottomWidth: 1, borderBottomColor: colors.divider, backgroundColor: colors.surface },
  barIn: { width: "100%", maxWidth: 1800, alignSelf: "center", paddingHorizontal: spacing.md, paddingVertical: spacing.sm, gap: spacing.sm },
  search: { flexDirection: "row", alignItems: "center", gap: spacing.xs, minHeight: 48, paddingHorizontal: spacing.sm, borderRadius: radius.sm, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceTertiary },
  searchIn: { flex: 1, minHeight: 44, fontSize: fontSize.sm, color: colors.onSurface },
  tabs: { flexDirection: "row", gap: spacing.xs, paddingBottom: spacing.sm },
  tab: { flexDirection: "row", alignItems: "center", gap: 6, minHeight: 44, paddingHorizontal: spacing.md, borderRadius: 22, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  tabOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  tabT: { fontSize: fontSize.sm, fontWeight: "700", color: colors.muted },
  tabTOn: { color: colors.onBrandPrimary, fontWeight: "800" },
  mrow: { minHeight: 64, justifyContent: "center", paddingVertical: spacing.xs, borderBottomWidth: 1, borderBottomColor: colors.divider },
  planLink2: { minHeight: 44, justifyContent: "center", alignSelf: "flex-start" },
  linkT2: { fontSize: fontSize.sm, fontWeight: "700", color: colors.brandPrimary },
  planLink: { flexDirection: "row", alignItems: "center", gap: spacing.sm, padding: spacing.md, minHeight: 72, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surfaceSecondary },
  h: { fontSize: fontSize.lg, fontWeight: "800", color: colors.onSurface },
  t: { fontSize: fontSize.base, color: colors.onSurface, lineHeight: 24 },
  small: { fontSize: fontSize.sm, color: colors.muted },
  memberRow: { flexDirection: "row", alignItems: "center", gap: spacing.sm, paddingVertical: spacing.xs, borderBottomWidth: 1, borderBottomColor: colors.border },
  memberInfo: { flex: 1, minWidth: 0 },
  smallBtn: { flexShrink: 0, minHeight: 44, paddingHorizontal: spacing.sm, borderRadius: radius.md, borderWidth: 2, borderColor: colors.error, alignItems: "center", justifyContent: "center" },
  smallBtnText: { fontSize: fontSize.sm, fontWeight: "700", color: colors.error },
  wrap: { flexDirection: "row", flexWrap: "wrap", gap: spacing.xs },
  input: { minHeight: 56, borderWidth: 1, borderColor: colors.border, borderRadius: radius.md, paddingHorizontal: spacing.sm, fontSize: fontSize.base, color: colors.onSurface },
});
