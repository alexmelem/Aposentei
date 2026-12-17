/** Lâmpada dos documentos: o que é, onde se emite e o passo a passo (com o site oficial, quando houver). */
export type DocGuia = { nome: string; oQue: string; passos: string[]; site?: { rotulo: string; url: string } };

const MEU_INSS = { rotulo: "Abrir o Meu INSS", url: "https://meu.inss.gov.br" };
const RECEITA = { rotulo: "Abrir o site da Receita Federal", url: "https://www.gov.br/receitafederal" };

export const DOC_GUIA: Record<string, DocGuia> = {
  cnis: { nome: "CNIS com remunerações", oQue: "Extrato do INSS com todos os vínculos, contribuições e salários. É a base de qualquer cálculo de aposentadoria.", site: MEU_INSS,
    passos: ["Entre no Meu INSS com a conta gov.br.", "Toque em Extrato de contribuição (CNIS).", "Escolha Relações Previdenciárias e Remunerações (com os salários).", "Baixe o PDF e anexe aqui."] },
  ppp: { nome: "PPP", oQue: "Perfil Profissiográfico Previdenciário: formulário da empresa com os riscos do trabalho (ruído, químicos, eletricidade). Comprova tempo especial.", site: MEU_INSS,
    passos: ["Vínculos de 2023 em diante: no Meu INSS, procure PPP e baixe o PDF enviado pela empresa.", "Vínculos antigos: peça ao RH da empresa, assinado, com carimbo e CNPJ.", "Empresa fechada: peça ajuda ao sindicato da categoria.", "Anexe todas as páginas legíveis."] },
  ltcat: { nome: "LTCAT", oQue: "Laudo técnico das condições do ambiente de trabalho. É a base técnica que sustenta o PPP.",
    passos: ["Peça ao RH ou ao setor de segurança do trabalho da empresa.", "Confira se tem assinatura do engenheiro ou médico do trabalho e a data.", "Anexe o PDF completo."] },
  ctps: { nome: "Carteira de Trabalho", oQue: "Registro dos empregos, datas de entrada e saída e salários. Corrige vínculos que faltam no CNIS.", site: { rotulo: "Abrir a Carteira Digital", url: "https://www.gov.br/pt-br/servicos/obter-a-carteira-de-trabalho" },
    passos: ["Carteira física: fotografe a página da foto, a de qualificação e cada contrato.", "Carteira digital: abra o app Carteira de Trabalho Digital (gov.br) e exporte em PDF.", "Anexe as páginas legíveis, sem cortes."] },
  rg: { nome: "RG ou CNH", oQue: "Documento de identidade com foto, para identificar o titular.", passos: ["Fotografe frente e verso, sem reflexo.", "CNH digital: exporte o PDF no app Carteira Digital de Trânsito.", "Anexe aqui."] },
  cpf: { nome: "CPF", oQue: "Número de cadastro na Receita. Muitas vezes já consta no RG ou na CNH.", site: RECEITA, passos: ["Use o RG/CNH com o CPF ou emita o comprovante no site da Receita.", "Anexe aqui."] },
  comprovante: { nome: "Comprovante de residência", oQue: "Conta recente (luz, água, telefone) com o endereço do titular.", passos: ["Use uma conta dos últimos 3 meses.", "Se estiver em nome de outra pessoa, junte uma declaração de residência.", "Anexe aqui."] },
  laudo: { nome: "Laudo médico", oQue: "Relatório do médico com diagnóstico (CID), limitações e tempo de tratamento.", passos: ["Peça ao médico um laudo recente, com CID, data, carimbo e CRM.", "Peça que descreva as limitações para o trabalho.", "Anexe aqui."] },
  atestado: { nome: "Atestado médico", oQue: "Declaração do médico sobre afastamento ou condição de saúde.", passos: ["Confira data, CID, carimbo e CRM.", "Anexe aqui."] },
  exame: { nome: "Exames", oQue: "Resultados que comprovam o diagnóstico (imagem, laboratório).", passos: ["Junte os laudos dos exames, não só as imagens.", "Prefira os mais recentes.", "Anexe aqui."] },
  receita: { nome: "Receitas", oQue: "Receitas de medicamentos que mostram o tratamento contínuo.", passos: ["Junte as receitas dos últimos meses.", "Anexe aqui."] },
  cadunico: { nome: "CadÚnico (Folha Resumo)", oQue: "Cadastro social do governo. É exigido no BPC/LOAS e em contribuições de baixa renda.", site: { rotulo: "Abrir o Meu CadÚnico", url: "https://www.gov.br/pt-br/servicos/consultar-dados-do-cadastro-unico" },
    passos: ["Abra o app Meu CadÚnico ou vá ao CRAS da cidade.", "Peça a Folha Resumo atualizada (até 2 anos).", "Anexe aqui."] },
  cat: { nome: "CAT", oQue: "Comunicação de Acidente de Trabalho, emitida pela empresa, sindicato ou médico.", site: MEU_INSS, passos: ["Peça à empresa a CAT registrada ou consulte no Meu INSS.", "Anexe aqui."] },
  contrato_trabalho: { nome: "Contrato de trabalho", oQue: "Contrato assinado que comprova o vínculo e as condições.", passos: ["Peça cópia ao RH, se não tiver.", "Anexe aqui."] },
  certidao_obito: { nome: "Certidão de óbito", oQue: "Exigida na pensão por morte.", site: { rotulo: "Pedir no cartório online", url: "https://www.registrocivil.org.br" }, passos: ["Peça a 2ª via no cartório ou no Registro Civil online.", "Anexe aqui."] },
  certidao_nascimento: { nome: "Certidão de nascimento", oQue: "Comprova filiação e idade de dependentes.", site: { rotulo: "Pedir no cartório online", url: "https://www.registrocivil.org.br" }, passos: ["Peça a 2ª via no cartório ou no Registro Civil online.", "Anexe aqui."] },
  certidao_casamento: { nome: "Certidão de casamento", oQue: "Comprova a união para pensão e dependência.", site: { rotulo: "Pedir no cartório online", url: "https://www.registrocivil.org.br" }, passos: ["Peça a 2ª via atualizada no cartório ou online.", "Anexe aqui."] },
  guia_inss: { nome: "Guia do INSS (GPS ou DARF)", oQue: "Comprovante de contribuição paga como autônomo ou facultativo.", site: MEU_INSS, passos: ["Junte as guias pagas e os comprovantes do banco.", "Anexe aqui."] },
  ctc: { nome: "CTC", oQue: "Certidão de Tempo de Contribuição do regime próprio (servidor concursado). Leva esse tempo para o INSS.", passos: ["Peça no instituto de previdência ou RH do órgão.", "Confira os períodos e a assinatura.", "Anexe aqui."] },
  dtc: { nome: "DTC e DTS", oQue: "Declarações do órgão público com o tempo de contribuição e de serviço de contratados e comissionados.", passos: ["Peça ao RH do órgão no modelo do INSS (Anexo IV da IN 128/2022).", "Anexe aqui."] },
  ficha_financeira: { nome: "Ficha financeira", oQue: "Relação dos salários pagos pelo órgão público.", passos: ["Peça ao RH do órgão.", "Anexe aqui."] },
  carta_inss: { nome: "Carta do INSS", oQue: "Carta de concessão ou de negativa do benefício. Mostra o que o INSS decidiu e o prazo para recorrer.", site: MEU_INSS,
    passos: ["No Meu INSS, abra Consultar pedidos.", "Abra o pedido e baixe a Carta de decisão.", "Anexe aqui."] },
  extrato_pagamento: { nome: "Extrato de pagamento", oQue: "Mostra quanto o benefício paga mês a mês.", site: MEU_INSS, passos: ["No Meu INSS, abra Extrato de pagamento.", "Baixe o PDF e anexe aqui."] },
  decisao_junta: { nome: "Decisão da Junta de Recursos", oQue: "Resposta ao recurso de primeiro grau. Necessária para o recurso seguinte.", site: MEU_INSS, passos: ["No Meu INSS, abra o recurso em Consultar pedidos.", "Baixe o acórdão ou decisão.", "Anexe aqui."] },
  autodeclaracao_rural: { nome: "Autodeclaração rural", oQue: "Formulário do INSS em que o trabalhador rural conta o período de atividade.", site: MEU_INSS, passos: ["Baixe o modelo no site do INSS ou peça no sindicato rural.", "Preencha, assine e anexe aqui."] },
  nf: { nome: "Notas fiscais emitidas", oQue: "Notas do período, para conferência fiscal e de faturamento.", passos: ["Exporte do emissor de notas da prefeitura ou do sistema da empresa.", "Anexe aqui."] },
  pgdas: { nome: "PGDAS-D ou DAS", oQue: "Declaração e guia do Simples Nacional do período.", site: { rotulo: "Abrir o Portal do Simples", url: "https://www8.receita.fazenda.gov.br/SimplesNacional" }, passos: ["No Portal do Simples, abra PGDAS-D e consulte as declarações.", "Baixe o extrato e anexe aqui."] },
  cartao_cnpj: { nome: "Cartão CNPJ", oQue: "Comprovante de inscrição da empresa na Receita.", site: RECEITA, passos: ["No site da Receita, emita o Comprovante de Inscrição e Situação Cadastral.", "Anexe aqui."] },
};

const ALIAS: Record<string, string> = { rg_cpf: "rg", residencia: "comprovante", laudos: "laudo", receitas: "receita", carta_ppp: "ppp", dts: "dtc" };
Object.assign(DOC_GUIA, {
  procuracao: { nome: "Procuração", oQue: "Autoriza o profissional a agir em nome do cliente perante o INSS, a Receita ou a Justiça.", passos: ["Use o modelo do escritório ou do órgão.", "O cliente assina (à mão ou pelo gov.br).", "Anexe aqui."], site: { rotulo: "Assinar pelo gov.br", url: "https://www.gov.br/pt-br/servicos/assinatura-eletronica" } },
  procuracao_ecac: { nome: "Procuração eletrônica no e-CAC", oQue: "Dá ao contador acesso aos dados fiscais do cliente na Receita.", site: { rotulo: "Abrir o e-CAC", url: "https://cav.receita.fazenda.gov.br" }, passos: ["O cliente entra no e-CAC com a conta gov.br.", "Abra Senhas e Procurações > Cadastro de Procuração.", "Informe o CPF/CNPJ do procurador e marque os serviços.", "Anexe o comprovante aqui."] },
  fiscal: { nome: "Documentos fiscais", oQue: "Notas, guias e declarações do período em análise.", passos: ["Exporte do sistema fiscal ou do portal da prefeitura/Receita.", "Anexe aqui."] },
  renda: { nome: "Comprovante de renda", oQue: "Mostra a renda de cada pessoa da família (contracheque, extrato do benefício ou declaração).", passos: ["Junte os comprovantes do último mês de cada pessoa que mora junto.", "Anexe aqui."] },
  informe_rendimentos: { nome: "Informe de rendimentos", oQue: "Resumo anual do que a fonte pagadora pagou e reteve de IR.", site: MEU_INSS, passos: ["Aposentado: no Meu INSS, abra Extrato para Imposto de Renda.", "Empregado: peça ao RH da empresa.", "Anexe aqui."] },
  peticao: { nome: "Petição ou decisão do processo", oQue: "Peças e decisões já existentes no processo.", passos: ["Baixe no sistema do tribunal (PJe, eproc) pelo número do processo.", "Anexe aqui."] },
});

export function guiaDoc(kind: string, nome?: string): DocGuia {
  kind = ALIAS[kind] || kind;
  return DOC_GUIA[kind] || { nome: nome || "Documento", oQue: "Documento pedido por este serviço para conferir as informações do caso.", passos: ["Use o documento original ou uma cópia legível.", "Confira se está completo e com data.", "Anexe aqui."] };
}
