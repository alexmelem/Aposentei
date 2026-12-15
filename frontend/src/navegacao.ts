export type Papel = "proprietario" | "responsavel_tecnico" | "apoio" | "contabil" | "compliance";
export type Area = { id: string; rotulo: string; icone: string; perfis: string[]; papelMinimo?: Papel };
export const AREAS: Area[] = [
  { id: "inicio", rotulo: "Inicio", icone: "view-dashboard-outline", perfis: ["escritorio", "contabil", "empresa"] },
  { id: "atendimento", rotulo: "Atendimento", icone: "account-group-outline", perfis: ["escritorio"] },
  { id: "servicos", rotulo: "Servicos", icone: "briefcase-outline", perfis: ["escritorio", "contabil", "empresa"] },
  { id: "clientes", rotulo: "Clientes", icone: "account-multiple-outline", perfis: ["contabil", "empresa"] },
  { id: "financeiro", rotulo: "Financeiro", icone: "cash-multiple", perfis: ["escritorio", "empresa"] },
  { id: "fiscal", rotulo: "Fiscal", icone: "file-document-outline", perfis: ["contabil", "empresa"] },
];
export const areasDe = (perfil: string, papel: Papel) =>
  AREAS.filter((a) => a.perfis.includes(perfil) && (!a.papelMinimo || a.papelMinimo === papel));
export const AJUSTES = [
  { id: "marca", rotulo: "Marca propria" },
  { id: "pagina", rotulo: "Pagina publica" },
  { id: "portal", rotulo: "Portal do cliente" },
  { id: "assinatura", rotulo: "Assinatura e cobranca" },
  { id: "equipe", rotulo: "Equipe e convites" },
  { id: "excluir", rotulo: "Excluir este espaco" },
];
export const ABAS_ATENDIMENTO = [
  { id: "funil", rotulo: "Funil" },
  { id: "acompanhamento", rotulo: "Acompanhamento" },
  { id: "canais", rotulo: "Canais" },
];
