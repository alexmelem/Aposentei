// dez/2026: balões específicos do previdenciário do advogado (administrativo e judicial separados).
// Cada balão abre a peça no caso escolhido na faixa e só libera quando o Tempo e a Média do caso estiverem completos.
export type BalaoPrev = { slug: string; nome: string; resumo: string; especie: string; via: "adm" | "jud"; base: string };

const ADM = "peca-administrativa-previdenciaria";
const REC = "recurso-administrativo-previdenciario";
const JUD = "peca-judicial-previdenciaria";

const adm = (especie: string, nome: string, resumo: string, base = ADM): BalaoPrev => ({ slug: `${base === REC ? "rec" : "adm"}-${especie}`, nome, resumo, especie, via: "adm", base });
const jud = (especie: string, nome: string, resumo: string): BalaoPrev => ({ slug: `jud-${especie}`, nome, resumo, especie, via: "jud", base: JUD });

export const BALOES_ADM: BalaoPrev[] = [
  adm("apos_idade", "Requerimento de aposentadoria por idade", "Idade urbana: regra permanente e transição da idade (EC 103/2019), com a carência conferida."),
  adm("apos_idade_rural", "Requerimento de aposentadoria por idade rural", "Segurado especial ou trabalhador rural: idade reduzida e prova da atividade rural."),
  adm("apos_hibrida", "Requerimento de aposentadoria híbrida", "Soma do tempo rural e urbano para a aposentadoria por idade."),
  adm("apos_tempo", "Requerimento de aposentadoria por tempo de contribuição", "Regras de transição (pedágios 50% e 100%, pontos, idade mínima) e direito adquirido."),
  adm("apos_especial", "Requerimento de aposentadoria especial", "Atividade insalubre ou perigosa com PPP e LTCAT; conversão de tempo especial até 13/11/2019."),
  adm("apos_professor", "Requerimento de aposentadoria do professor", "Tempo de magistério na educação básica, com as regras próprias do professor."),
  adm("apos_pcd", "Requerimento de aposentadoria da pessoa com deficiência", "LC 142/2013: por idade ou por tempo, conforme o grau da deficiência."),
  adm("pensao_morte", "Requerimento de pensão por morte", "Qualidade de segurado do falecido, dependência e cálculo da cota."),
  adm("aux_incapacidade", "Requerimento de auxílio por incapacidade temporária", "Antigo auxílio-doença: carência, qualidade de segurado e laudos para a perícia."),
  adm("apos_incapacidade", "Requerimento de aposentadoria por incapacidade permanente", "Antiga invalidez: incapacidade total e definitiva, com o adicional de 25% se precisar de ajuda."),
  adm("aux_acidente", "Requerimento de auxílio-acidente", "Sequela que reduz a capacidade de trabalho após acidente de qualquer natureza."),
  adm("sal_maternidade", "Requerimento de salário-maternidade", "Parto, adoção ou guarda: carência conforme a categoria da segurada."),
  adm("revisao", "Pedido de revisão administrativa", "Revisão do benefício no INSS: tempo não computado, salários errados ou regra mais vantajosa."),
  adm("averbacao", "Averbação de tempo e emissão de CTC", "Inclusão de períodos no CNIS (rural, especial, militar, aluno-aprendiz) e certidão de tempo."),
  adm("apos_tempo", "Recurso ao CRPS (indeferimento)", "Recurso administrativo contra a decisão do INSS, a partir da análise do caso.", REC),
];

export const BALOES_JUD: BalaoPrev[] = [
  jud("apos_idade", "Ação de concessão de aposentadoria por idade", "Petição inicial após o indeferimento, com o Tempo e a Média do caso."),
  jud("apos_idade_rural", "Ação de aposentadoria por idade rural", "Prova da atividade rural com início de prova material e testemunhas."),
  jud("apos_hibrida", "Ação de aposentadoria híbrida", "Reconhecimento do tempo rural somado ao urbano (Tema 1007 do STJ)."),
  jud("apos_tempo", "Ação de aposentadoria por tempo de contribuição", "Reconhecimento de períodos e concessão pela melhor regra de transição."),
  jud("apos_especial", "Ação de aposentadoria especial", "Reconhecimento de tempo especial com PPP, LTCAT ou perícia técnica."),
  jud("apos_professor", "Ação de aposentadoria do professor", "Reconhecimento do magistério e concessão pela regra do professor."),
  jud("apos_pcd", "Ação de aposentadoria da pessoa com deficiência", "Avaliação biopsicossocial do grau da deficiência em juízo."),
  jud("pensao_morte", "Ação de pensão por morte", "Prova da dependência (união estável) ou da qualidade de segurado do falecido."),
  jud("aux_incapacidade", "Ação de auxílio por incapacidade temporária", "Concessão após indeferimento na perícia, com pedido de perícia judicial."),
  jud("restabelecimento", "Ação de restabelecimento de benefício", "Benefício cessado indevidamente (alta programada), com tutela de urgência."),
  jud("apos_incapacidade", "Ação de aposentadoria por incapacidade permanente", "Conversão do auxílio ou concessão direta, com o adicional de 25%."),
  jud("aux_acidente", "Ação de auxílio-acidente", "Concessão a partir da cessação do auxílio por incapacidade, com perícia."),
  jud("sal_maternidade", "Ação de salário-maternidade", "Concessão negada no INSS, inclusive para seguradas rurais e desempregadas."),
  jud("revisao", "Ação de revisão de benefício", "Revisão judicial: tempo especial, atividades concomitantes, salários e teto."),
  jud("mandado_seguranca", "Mandado de segurança pela demora do INSS", "O INSS passou do prazo para analisar o pedido: ordem para decidir."),
];
