import { useEffect, useState } from "react";
import { router } from "expo-router";
import { api } from "@/src/utils/api";
import { AREA_DA_ABA, AREA_DA_ROTA, liberado } from "@/src/utils/areasFuncao";
import { BarraInferior } from "@/src/components/BarraInferior";
import { useAuth } from "@/src/utils/auth";
import { moduloDesligado, useLiberados } from "@/src/utils/liberados";

// item do menu ligado a um módulo que a equipe pode desligar no perfil (Gestão do app › Funções por perfil)
const MODULO_DO_ITEM: Record<string, string> = { "@Fiscal": "notas", "@Agenda": "agenda", "@Gestão": "financeiro", "/conta-digital": "conta-digital", "/conferencia-nf": "notas", "/painel-vendas": "notas", "/gastos": "financeiro", "/fornecedores": "financeiro", "/agenda-pagamentos": "financeiro" };

const ABAS: [string, string, string][] = [["index", "Início", "home-outline"], ["meu-caso", "Meu caso", "file-document-outline"], ["documentos", "Documentos", "folder-outline"]];
// funções gerais do aparelho: abrem a área certa do escritório (quem ainda não tem espaço vê a criação dele)
const GERAIS: [string, string, string][] = [["Clientes", "Clientes", "account-search-outline"], ["Serviços|prev", "Serviços previdenciários", "account-clock-outline"], ["Serviços|cont", "Serviços contábeis", "calculator-variant-outline"], ["Serviços|adm", "Serviços administrativos", "briefcase-outline"],
  ["Tempo", "Tempo de contribuição", "timer-sand"], ["Vínculos", "Média e rendimentos", "cash-multiple"], ["Planejamento", "Planejamento", "chart-timeline-variant"], ["Fiscal", "Fiscal", "file-document-outline"], ["Agenda", "Calendário", "calendar-month-outline"], ["CRM", "CRM", "view-column-outline"], ["Gestão", "Financeiro", "finance"], ["Equipe", "Equipe", "account-group-outline"]];

/** Menu da esquerda no computador: áreas do app + funções gerais, todos os perfis. */
// menu por perfil (como no escritório): advocacia e contabilidade juntam CRM, Financeiro e Equipe em Administrador; contabilidade e empresa não têm Tempo nem Média
// dez/2026 (v2): CRM e Relatórios soltos; Administrador = fluxo de caixa e gestão do escritório; Acompanhamento (advocacia e contabilidade); Peças e análises (advocacia)
const geraisDo = (perfil?: string): [string, string, string][] => [
  ...(perfil !== "empresa" ? [["Acompanhamento", "Acompanhamento", "timeline-clock-outline"] as [string, string, string]] : []),
  ...(perfil === "empresa" ? [["Estoque", "Estoque", "barcode-scan"] as [string, string, string]] : []),
  ...GERAIS.filter(([a]) => !["CRM", "Gestão", "Equipe"].includes(a) && !((perfil === "contabil" || perfil === "empresa") && (a === "Tempo" || a === "Vínculos" || a === "Planejamento"))),
  ...(perfil !== "contabil" && perfil !== "empresa" ? [["Pecas", "Peças e análises", "file-document-edit-outline"] as [string, string, string]] : []),
  ["CRM", "CRM", "view-column-outline"], ["WhatsApp", "WhatsApp", "whatsapp"], ["Relatorios", "Relatórios", "file-chart-outline"], ["Gestão", "Administrador", "shield-account-outline"]];

export function MenuLateral({ state, navigation, descriptors, prof, cliente, perfil }: { state: any; navigation: any; descriptors?: any; prof: boolean; cliente?: boolean; perfil?: string }) {
  const ativa = state.routes[state.index]?.name;
  const { user } = useAuth() as any;
  const admin = user?.role === "admin";
  const oculto = descriptors?.[state.routes[state.index]?.key]?.options?.tabBarStyle?.display === "none";
  const [fn, setFn] = useState<{ minhas: string[] | null; papel?: string } | null>(null);  // serviços liberados para a função de quem está no escritório
  useEffect(() => { if (cliente || !user) return; api<any>("/office/funcoes").then(setFn).catch(() => setFn(null)); }, [cliente, user]);
  const lib = useLiberados(!cliente && !!user && !!perfil);
  const fora = (id: string) => (perfil !== "empresa" && ["/os?filtro=aberta", "/folha?ponto=1"].includes(id)) || (perfil === "escritorio" && ["/painel-vendas", "/agenda-pagamentos", "/fornecedores"].includes(id)) || (perfil === "contabil" && id === "/painel-vendas");  // só o que combina com a profissão
  const pode = (id: string) => !fora(id) && !(MODULO_DO_ITEM[id] && moduloDesligado(lib, MODULO_DO_ITEM[id])) && (!fn || liberado(id.startsWith("@") ? AREA_DA_ABA[id.slice(1).split("|")[0]] : AREA_DA_ROTA[id], fn.minhas, fn.papel));
  const todas = [
    // profissional: mesma ordem do escritório (Início, Clientes, Serviços, Tempo, Média, Fiscal, Calendário, CRM, Financeiro, Equipe, Conta, Adicionais)
    ...ABAS.filter(([id]) => (prof && !cliente ? id === "index" : !(cliente && id === "meu-caso"))).map(([id, rotulo, icone]) => ({ id, rotulo, icone, testID: `menu-${id}` })),
    ...(cliente ? [] : geraisDo(perfil).map(([aba, rotulo, icone]) => ({ id: `@${aba}`, rotulo, icone, testID: `menu-geral-${aba.replace("|", "-")}` }))),
    ...(cliente ? [] : [{ id: "/conta-digital", rotulo: "Conta Digital", icone: "bank-outline", testID: "menu-conta-digital" }]),
    { id: "profile", rotulo: "Conta", icone: "account-outline", testID: "menu-profile" },
    ...(cliente ? [] : [{ id: "/adicionais", rotulo: "Adicionais", icone: "cart-plus", testID: "menu-adicionais", destaque: true }]),
    ...(cliente ? [] : [{ id: "/os?filtro=aberta", rotulo: "Serviços em aberto", icone: "clipboard-clock-outline", testID: "menu-os-abertas" }, { id: "/folha?ponto=1", rotulo: "Ponto e presença", icone: "fingerprint", testID: "menu-ponto" },
      { id: "/documentos-clientes", rotulo: "Documentos dos clientes", icone: "folder-file-outline", testID: "menu-documentos" }, { id: "/fornecedores", rotulo: "Fornecedores", icone: "truck-outline", testID: "menu-fornecedores" }, { id: "/agenda-pagamentos", rotulo: "Agenda de pagamentos", icone: "calendar-clock", testID: "menu-agenda-pagamentos" },
      { id: "/conferencia-nf", rotulo: "Conferência com nota", icone: "file-compare", testID: "menu-conferencia-nf" }, { id: "/painel-vendas", rotulo: "Vendas e notas", icone: "chart-timeline-variant", testID: "menu-painel-vendas" },
      { id: "/gastos", rotulo: "Gastos por categoria", icone: "chart-donut", testID: "menu-gastos" }]),
    // dez/2026: serviços da equipe (painel de gestão) no menu lateral, só para quem é da equipe
    ...(admin ? [
      { id: "/admin?tab=resumo", rotulo: "Equipe: Resumo", icone: "view-dashboard-outline", testID: "menu-adm-resumo" },
      { id: "/admin?tab=tarefas", rotulo: "Equipe: Atendimento", icone: "clipboard-check-multiple", testID: "menu-adm-atendimento" },
      { id: "/admin?tab=escritorios", rotulo: "Equipe: Clientes", icone: "account-group", testID: "menu-adm-clientes" },
      { id: "/admin/empresas", rotulo: "Equipe: Empresas", icone: "domain", testID: "menu-adm-empresas" },
      { id: "/admin?tab=cnis", rotulo: "Equipe: Serviços", icone: "briefcase-check", testID: "menu-adm-servicos" },
      { id: "/admin?tab=financeiro", rotulo: "Equipe: Financeiro", icone: "cash-multiple", testID: "menu-adm-financeiro" },
      { id: "/admin/conta-digital", rotulo: "Equipe: Conta Digital", icone: "bank-outline", testID: "menu-adm-conta-digital" },
      { id: "/admin?tab=ajustes", rotulo: "Equipe: Configurações", icone: "cog-outline", testID: "menu-adm-config" },
    ] : []),
  ];
  const areas = todas.filter((x) => pode(x.id));
  if (oculto) return null;  // página da escolha inicial: sem menu
  return <BarraInferior lateral areas={areas} ativa={ativa}
    aoTrocar={(id) => (id.startsWith("/") ? router.push(id as any) : id.startsWith("@") ? router.push({ pathname: "/escritorio", params: { aba: id.slice(1).split("|")[0], tipo: id.split("|")[1] || "" } } as any) : navigation?.navigate ? navigation.navigate(id) : router.navigate((id === "index" ? "/(tabs)" : `/(tabs)/${id}`) as any))} />;  // expo-router 58: a barra personalizada não recebe "navigation"
}
