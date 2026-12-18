/** Catálogo unificado: serviços iguais com nomes diferentes em cada perfil apontam para o mesmo serviço da trilha.
 * Os que não têm correspondente na trilha entram como atalhos, nas famílias abaixo, abrindo a tela que já executa o serviço. */

export type PerfilEspaco = "escritorio" | "contabil" | "empresa" | "consumidor";

export type FamiliaExtra = "beneficios_e_planejamento" | "pecas_judiciais" | "folha_e_fiscalizacao";
export const FAMILIAS_EXTRAS: { id: FamiliaExtra; titulo: string; subtitulo: string }[] = [
  { id: "beneficios_e_planejamento", titulo: "Benefícios, BPC e Planejamento", subtitulo: "Planejamento da aposentadoria, BPC/LOAS, auxílio-acidente, pedidos e contribuições em atraso." },
  { id: "pecas_judiciais", titulo: "Peças e Ações Judiciais", subtitulo: "Petição inicial, revisão judicial e peça a partir do recurso." },
  { id: "folha_e_fiscalizacao", titulo: "Folha, eSocial e Fiscalização", subtitulo: "Folha, eventos, retenção, compensação, desoneração, autos de infração e passivo." },
];

export type Atalho = { slug: string; nome: string; resumo: string; familia: FamiliaExtra; perfis: PerfilEspaco[]; rota?: "/planejamento" | "/bpc" };

/** Serviços sem correspondente na trilha: continuam ativos pela tela própria. */
export const ATALHOS: Atalho[] = [
  { slug: "planejamento-previdenciario", nome: "Planejamento Previdenciário", resumo: "Quando vai se aposentar, valor em cada data e quanto contribuir até lá, por cenário.", familia: "beneficios_e_planejamento", perfis: ["escritorio", "contabil", "consumidor"], rota: "/planejamento" },
  { slug: "bpc-loas", nome: "BPC/LOAS — Condições Sociais", resumo: "Renda por pessoa da família, idade ou deficiência, CadÚnico, gastos e relatório social.", familia: "beneficios_e_planejamento", perfis: ["escritorio", "consumidor"], rota: "/bpc" },
  { slug: "diagnostico-caso", nome: "Triagem do Caso", resumo: "Direito provável, caminho e documentos que faltam.", familia: "beneficios_e_planejamento", perfis: ["escritorio", "consumidor"] },
  { slug: "auxilio-acidente", nome: "Auxílio-Acidente", resumo: "Indenização por sequela de acidente que reduz a capacidade de trabalho.", familia: "beneficios_e_planejamento", perfis: ["escritorio"] },
  { slug: "requerimento-beneficio-cliente", nome: "Pedido de Benefício ao INSS", resumo: "Requerimento pronto para o cliente ou o funcionário.", familia: "beneficios_e_planejamento", perfis: ["escritorio"] },
  { slug: "requerimento-beneficio-trabalhador", nome: "Pedido de Benefício do Funcionário", resumo: "Requerimento pronto para o funcionário.", familia: "beneficios_e_planejamento", perfis: ["contabil"] },
  { slug: "planejamento-empresario", nome: "Planejamento do Sócio", resumo: "Pró-labore e contribuição ideais para a aposentadoria do sócio.", familia: "beneficios_e_planejamento", perfis: ["escritorio", "contabil", "empresa"] },
  { slug: "guia-contribuicao-atraso", nome: "Contribuições em Atraso", resumo: "Guia calculada para não perder tempo de contribuição.", familia: "beneficios_e_planejamento", perfis: ["escritorio", "contabil"] },
  { slug: "acao-justica", nome: "Petição Inicial", resumo: "Ação com base no CNIS e na carta de concessão.", familia: "pecas_judiciais", perfis: [] },  // repetida: fica a "Peça judicial previdenciária"
  { slug: "peticao-revisao", nome: "Petição de Revisão", resumo: "Pedido judicial para aumentar o benefício.", familia: "pecas_judiciais", perfis: ["escritorio"] },
  { slug: "peca-judicial-recurso", nome: "Peça Judicial a partir do Recurso", resumo: "Aproveita o recurso administrativo para a peça.", familia: "pecas_judiciais", perfis: ["contabil"] },  // no previdenciário fica o "Recurso judicial"
  { slug: "folha-pagamento", nome: "Folha de Pagamento", resumo: "Cadastro, cálculo e documentos da folha.", familia: "folha_e_fiscalizacao", perfis: ["contabil", "empresa"] },
  { slug: "conferencia-evento-folha", nome: "Conferência do eSocial", resumo: "Eventos da folha enviados e divergências.", familia: "folha_e_fiscalizacao", perfis: ["contabil", "empresa"] },
  { slug: "conferencia-retencao", nome: "Retenção de 11% sobre Serviços", resumo: "Conferência da retenção sobre serviços tomados.", familia: "folha_e_fiscalizacao", perfis: ["contabil", "empresa"] },
  { slug: "conferencia-compensacao", nome: "Compensação Previdenciária", resumo: "Cruzamento entre regime próprio e INSS.", familia: "folha_e_fiscalizacao", perfis: ["contabil", "empresa"] },
  { slug: "simulacao-desoneracao", nome: "Desoneração da Folha", resumo: "Enquadramento e cálculo da contribuição.", familia: "folha_e_fiscalizacao", perfis: ["contabil", "empresa"] },
  { slug: "conferencia-enquadramento", nome: "Enquadramento Tributário", resumo: "Conferência da classificação da empresa, anexo e alíquota.", familia: "folha_e_fiscalizacao", perfis: ["contabil", "empresa"] },
  { slug: "mapa-auto-infracao", nome: "Leitura do Auto de Infração", resumo: "O que a fiscalização apontou.", familia: "folha_e_fiscalizacao", perfis: ["escritorio", "contabil", "empresa"] },
  { slug: "tese-defensiva-auto", nome: "Tese de Defesa do Auto", resumo: "A defesa mais forte para o caso.", familia: "folha_e_fiscalizacao", perfis: ["contabil", "empresa"] },
  { slug: "guia-defesa-administrativa", nome: "Defesa Administrativa do Auto", resumo: "Pronta para protocolar.", familia: "folha_e_fiscalizacao", perfis: ["contabil"] },
  { slug: "guia-orientacao-defesa", nome: "Defesa Administrativa do Auto", resumo: "Pronta para protocolar.", familia: "folha_e_fiscalizacao", perfis: ["empresa"] },
  { slug: "diagnostico-passivo", nome: "Passivo Previdenciário", resumo: "Contingência oculta da folha ou da carteira.", familia: "folha_e_fiscalizacao", perfis: ["contabil", "empresa"] },
  { slug: "mapa-envelhecimento", nome: "Mapa de Envelhecimento", resumo: "Quem do quadro se aposenta e quando.", familia: "folha_e_fiscalizacao", perfis: ["contabil", "empresa"] },
];

export const atalhosDoPerfil = (p: PerfilEspaco, busca = "") => {
  const sem = (x: string) => x.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();  // "auxilio" acha "Auxílio"
  const t = sem(busca.trim());
  return ATALHOS.filter((a) => a.perfis.includes(p) && (!t || sem(a.nome).includes(t) || sem(a.resumo).includes(t)));
};
