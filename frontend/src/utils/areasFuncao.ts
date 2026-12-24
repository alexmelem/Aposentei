// serviços por função (dono marca em Equipe): aba do escritório -> serviço liberado
export const AREA_DA_ABA: Record<string, string> = { "Serviços": "servicos", Pecas: "servicos", Tempo: "servicos", "Vínculos": "servicos", Planejamento: "servicos", Acompanhamento: "servicos", Agenda: "agenda", CRM: "crm",
  WhatsApp: "whatsapp", "Gestão": "financeiro", Estoque: "financeiro", Fiscal: "fiscal", Relatorios: "relatorios", Publicacoes: "publicacoes" };
// telas soltas do menu lateral -> serviço (o Apoio nunca usa as de dinheiro)
export const AREA_DA_ROTA: Record<string, string> = { "/fornecedores": "fornecedores", "/agenda-pagamentos": "financeiro", "/conferencia-nf": "financeiro", "/painel-vendas": "fiscal", "/gastos": "financeiro" };
export const SO_SEM_APOIO = ["financeiro", "fiscal", "relatorios", "folha", "fornecedores"];

/** Pode usar? `areas` null = perfil pronto (tudo do papel). */
export const liberado = (area: string | undefined, areas: string[] | null | undefined, papel?: string) =>
  !area || ((papel !== "apoio" || !SO_SEM_APOIO.includes(area)) && (!areas || areas.includes(area)));
