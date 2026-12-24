import { DocLampada } from "@/src/components/DocLampada";
import { RelatorioTrilha } from "@/src/components/pecas/RelatorioTrilha";
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  Platform,
  Pressable,
  ScrollView,
  StyleSheet,
  Text,
  TextInput,
  useWindowDimensions,
  View,
} from "react-native";
import { useSafeAreaInsets } from "react-native-safe-area-context";
import { useRouter, type Href } from "expo-router";
import { servicoOculto, useLiberados } from "@/src/utils/liberados";
import { PeriodosContribuicao } from "@/src/components/PeriodosContribuicao";
import { SalariosContribuicao } from "@/src/components/SalariosContribuicao";
import { PlanejamentoPrevidenciario } from "@/src/components/PlanejamentoPrevidenciario";
import { PainelCasoConteudo } from "@/src/components/PainelCaso";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { IntegraNaTrilha } from "@/src/components/office/IntegraNaTrilha";
import MaterialCommunityIcons from "@react-native-vector-icons/material-design-icons";
import { ScreenHeader } from "@/src/components/ScreenHeader";
import { colors, fontSize, radius, spacing } from "@/src/theme";
import { api, API_URL } from "@/src/utils/api";
import { EnviarDoc } from "@/src/components/servico/EnviarDoc";
import { atalhosDoPerfil, FAMILIAS_EXTRAS, type Atalho, type PerfilEspaco } from "@/src/catalogoUnificado";

// ============================================================================
// 1. TIPOS, EMISSÃO FISCAL, MOTOR DE TETO E CAMINHOS
// ============================================================================

export type PerfilAposentei =
  | "consumidor"
  | "escritorio_advogado"
  | "contador"
  | "empresa";

export type SexoOpcao = "Masculino" | "Feminino";
export type RespostaSimNao = "Sim" | "Não";
export type ModoConducao = "automatizado" | "manual_com_documentos";
export type EtapaTrilha = "inicio" | "meio" | "fim";
export type RitmoUsuario = "novo" | "ativo";
export type TipoLoteConsumo = "ia_leitura" | "operacional_fiscal";

export type AcaoEmissaoFiscal = "emissao" | "retificacao" | "cancelamento";

export type FinalidadeAcaoServico =
  | "pedido"
  | "declaracao"
  | "retificacao"
  | "cancelamento"
  | "acompanhamento";

export interface AtualizacaoProtocoloItem {
  dataHora: string;
  status: string;
  descricao: string;
}

export interface ResultadoProtocoloAcao {
  ok: boolean;
  finalidade: FinalidadeAcaoServico;
  protocolo_recibo: string;
  status_atual: string;
  historico_atualizacoes: AtualizacaoProtocoloItem[];
}

export interface ItemDocumentalTeto {
  competencia: string;
  somaBasesBrl: number;
  tetoVigenciaBrl?: number;
  aliquotaPct?: number;
  selicAcumuladaPct?: number;
}

export interface OpcoesApuracaoTeto {
  dataReferenciaIso: string;
  documentoOrigem: string;
  paginaOrigem?: number;
}

export interface ItemMemoriaCalculo {
  competencia: string;
  tetoBrl: number;
  somaBasesBrl: number;
  excedenteBrl: number;
  valorBrl: number;
}

export interface MemoriaCalculoApuracao {
  versaoTabelaTeto: string;
  apuradoEm: string;
  documentoOrigem: string;
  paginaOrigem?: number;
  aliquotaAplicadaPct: number;
  selicAplicadaPct: number;
  itens: ItemMemoriaCalculo[];
}

export interface ApuracaoRestituicaoTetoResultado {
  competencia: string;
  tetoAplicadoBrl: number;
  baseExcedenteBrl: number;
  valorPrincipalBrl: number;
  valorAtualizadoSelicBrl: number;
  foraPrazoCincoAnos: boolean;
  origemTeto: "documento" | "tabela_oficial";
  memoriaCalculo: MemoriaCalculoApuracao;
}

export interface DocumentoLido {
  status?: string;
  [chave: string]: unknown;
}

export type GrupoFinalidadeId =
  | "vinculos_e_tempo"
  | "regras_e_revisao"
  | "defesa_e_parecer"
  | "rotina_e_escritorio";

export type HistoricoUsoServicos = Record<
  PerfilAposentei,
  Record<string, { usos: number; ultimoAcesso?: string }>
>;

export const AVISO_ESCOPO_APOSENTEI =
  "O APOSENTEI! apura, a partir dos documentos apresentados, o direito e os valores que já existem no histórico do segurado com indicação de origem — não calcula valor definitivo de benefício, não cria direito, não substitui a apuração oficial do INSS nem a revisão do profissional responsável.";

export const AVISO_PRAZO_LEITURA =
  "A leitura detalhada dos documentos leva de 2 a 5 minutos.";

export const TERMO_CONSENTIMENTO_SAUDE_VERSAO =
  "consentimento_dados_sensiveis_v1_2026-12-16";

export const TABELA_TETO_VERSAO = "Portaria MPS 1/2026 · vigência 01/2026";

export const TIMEOUT_LEITURA_DOCUMENTO_MS = 45000;

const CHAVE_HISTORICO_USO_STORAGE = "aposentei_historico_uso_v1";

const TETOS_RGPS_ANUAIS: Record<number, number> = {
  2026: 8475.55,
  2025: 8157.41,
  2024: 7786.02,
  2023: 7507.49,
  2022: 7087.22,
  2021: 6433.57,
};

export class CompetenciaForaDaTabelaError extends Error {
  readonly competencia: string;
  readonly ano: number | null;

  constructor(competencia: string, ano: number | null) {
    super(
      ano === null
        ? `Competência inválida: "${competencia}". Informe no formato MM/AAAA.`
        : `Teto do RGPS não cadastrado para ${ano}. Atualize a tabela de tetos antes de apurar.`
    );
    this.name = "CompetenciaForaDaTabelaError";
    this.competencia = competencia;
    this.ano = ano;
  }
}

export const ACOES_EMISSAO_FISCAL_OPCOES: {
  id: AcaoEmissaoFiscal;
  rotulo: string;
  resumo: string;
}[] = [
  {
    id: "emissao",
    rotulo: "Emissão",
    resumo: "Emite documento fiscal ou guia do período informado.",
  },
  {
    id: "retificacao",
    rotulo: "Retificação",
    resumo: "Retifica documento fiscal ou guia emitida anteriormente.",
  },
  {
    id: "cancelamento",
    rotulo: "Cancelamento",
    resumo: "Cancela documento fiscal ou guia emitida anteriormente.",
  },
];

export const FINALIDADES_ACAO_OPCOES: {
  id: FinalidadeAcaoServico;
  rotulo: string;
  resumo: string;
  camposExtras: CampoInicioServico[];
  checklistFinal: string[];
}[] = [
  {
    id: "pedido",
    rotulo: "Pedido",
    resumo: "Solicitação inicial com base nos documentos e marcos do caso.",
    camposExtras: [
      {
        key: "marco_laudo_beneficio",
        label: "Benefício/IR e data do laudo ou início",
        placeholder: "Ex.: benefício, competência e data do laudo",
        tipo: "texto",
      },
    ],
    checklistFinal: [
      "Conferir laudo e datas informadas para o pedido",
      "Verificar extratos e comprovantes anexados",
      "Confirmar o registro do pedido no caso",
    ],
  },
  {
    id: "declaracao",
    rotulo: "Declaração",
    resumo: "Organização e registro da declaração vinculada ao histórico e documentos.",
    camposExtras: [
      {
        key: "referencia_declaracao",
        label: "Referência ou tipo da declaração",
        placeholder: "Ex.: declaração de situação e documentos do caso",
        tipo: "texto",
      },
    ],
    checklistFinal: [
      "Conferir dados e documentos da declaração",
      "Verificar legibilidade e coerência com o histórico",
      "Confirmar o registro da declaração no caso",
    ],
  },
  {
    id: "retificacao",
    rotulo: "Retificação",
    resumo: "Ajuste ou correção de informações sobre registro/pedido anterior.",
    camposExtras: [
      {
        key: "protocolo_anterior",
        label: "Protocolo, recibo ou identificação anterior",
        placeholder: "Ex.: número do pedido/declaração a retificar",
        tipo: "texto",
      },
      {
        key: "motivo_retificacao",
        label: "Ajuste a retificar",
        placeholder: "Ex.: data do laudo, vínculo ou dado documental",
        tipo: "texto",
      },
    ],
    checklistFinal: [
      "Conferir protocolo anterior e pontos retificados",
      "Verificar documentos comprobatórios do ajuste",
      "Confirmar o registro da retificação",
    ],
  },
  {
    id: "cancelamento",
    rotulo: "Cancelamento",
    resumo: "Solicitação de cancelamento de envio ou registro anterior.",
    camposExtras: [
      {
        key: "protocolo_anterior",
        label: "Protocolo ou recibo a cancelar",
        placeholder: "Ex.: número do protocolo ou recibo",
        tipo: "texto",
      },
      {
        key: "motivo_cancelamento",
        label: "Justificativa do cancelamento",
        placeholder: "Ex.: duplicidade ou ajuste de registro",
        tipo: "texto",
      },
    ],
    checklistFinal: [
      "Conferir protocolo/recibo alvo do cancelamento",
      "Verificar justificativa e documentos do caso",
      "Confirmar o registro do cancelamento",
    ],
  },
  {
    id: "acompanhamento",
    rotulo: "Acompanhamento",
    resumo: "Consulta do status atual e do histórico de atualizações do protocolo.",
    camposExtras: [
      {
        key: "protocolo_anterior",
        label: "Protocolo ou recibo para acompanhar",
        placeholder: "Ex.: número do protocolo ou recibo",
        tipo: "texto",
      },
    ],
    checklistFinal: [
      "Conferir status atual retornado na consulta",
      "Revisar o histórico de atualizações do protocolo",
      "Confirmar se há pendência ou próxima etapa",
    ],
  },
];

export function obterConfigFinalidadeAcao(finalidade: FinalidadeAcaoServico) {
  return (
    FINALIDADES_ACAO_OPCOES.find((f) => f.id === finalidade) ||
    FINALIDADES_ACAO_OPCOES[0]
  );
}

export interface PlanoAssinaturaConfig {
  codigo: "basico" | "intermediario" | "pro";
  nome: string;
  precoMensalBrl: number;
  creditosMensais: number;
  bonusCrm: boolean;
  descontoSemestralPct: number;
  descontoAnualPct: number;
}

export interface RegrasLoteConfig {
  leiturasEnviosIaPorCredito: number;
  atosFiscaisConsultasPorCredito: number;
  tetoCustosVariaveisPct: number;
}

export const PLANOS_APOSENTEI_FALLBACK: PlanoAssinaturaConfig[] = [
  {
    codigo: "basico",
    nome: "Básico",
    precoMensalBrl: 49.9,
    creditosMensais: 5,
    bonusCrm: false,
    descontoSemestralPct: 10,
    descontoAnualPct: 20,
  },
  {
    codigo: "intermediario",
    nome: "Intermediário",
    precoMensalBrl: 149.9,
    creditosMensais: 20,
    bonusCrm: true,
    descontoSemestralPct: 10,
    descontoAnualPct: 20,
  },
  {
    codigo: "pro",
    nome: "Pró",
    precoMensalBrl: 229.9,
    creditosMensais: 30,
    bonusCrm: true,
    descontoSemestralPct: 10,
    descontoAnualPct: 20,
  },
];

export const REGRAS_LOTE_FALLBACK: RegrasLoteConfig = {
  leiturasEnviosIaPorCredito: 2,
  atosFiscaisConsultasPorCredito: 3,
  tetoCustosVariaveisPct: 30,
};

export const CAMINHOS_ROTAS = {
  inicio: "/",
  perfilInicial: "/perfil-inicial",
  escolherPerfil: "/choose-profile",
  consentimentoIa: "/consentimento-ia",
  completarCadastro: "/complete-phone",
  contatos: "/contact",
  consumidorHome: "/(tabs)",
  servicos: "/servicos",
  analise: "/analysis",
  cnis: "/cnis",
  conferencia: "/conferencia",
  documentos: "/documents",
  declaracoes: "/declarations",
  consultas: "/consultas",
  estornos: "/estornos",
  assistenteIa: "/assistente-ia",
  escritorio: "/escritorio",
  officeTools: "/office-tools",
  officeEmpresa: "/office-empresa",
  officeTransferencia: "/office-transferencia",
  planos: "/planos",
  financeiro: "/billing",
  descontoAutomatico: "/debit",
  assinarLoja: "/assinar-loja",
  web: {
    home: "/servicos",
    pin: "/perfil-inicial",
    planos: "/planos",
    cnis: "/cnis",
    conferencia: "/conferencia",
    documentos: "/documents",
    escritorio: "/escritorio",
  },
} as const;

export type TipoCampoInicio =
  | "texto"
  | "numero_brl"
  | "sexo_botoes"
  | "data"
  | "deficiencia_primeiro_laudo";

export interface CampoInicioServico {
  key: string;
  label: string;
  placeholder: string;
  tipo?: TipoCampoInicio;
}

export interface PassoOperacionalServico {
  ordem: number;
  titulo: string;
  detalhe: string;
}

export interface LeituraDocumentoServicoConfig {
  documentoNecessario: string;
  oQuePreenche: string;
  oQuePermiteConferir: string;
}

export interface ServicoAposenteiItem {
  slug: string;
  slugBackend?: string;
  nome: string;
  grupo: GrupoFinalidadeId;
  tipoLote: TipoLoteConsumo;
  resumoDemanda: string;
  perfisAtendidos: PerfilAposentei[];
  rotaApp: Href;
  rotaWeb: Href;
  caminho: string[];
  origemBase: "incluso" | "mercado_e_incluso";
  suportaFinalidadesAcao?: boolean;
  suportaEmissaoFiscal?: boolean;
  apuracaoTetoDocumental?: boolean;
  exigeConsentimentoDadosSensiveis?: boolean;
  camposInicio: CampoInicioServico[];
  passosDetalhados: PassoOperacionalServico[];
  leituraDocumento: LeituraDocumentoServicoConfig;
  dicaMeio: string;
  checklistFim: string[];
  travaApenasParecerCritico: boolean;
}

export interface GrupoFinalidadeConfig {
  id: GrupoFinalidadeId;
  titulo: string;
  subtitulo: string;
}

export interface PainelCreditosResposta {
  saldo_creditos?: number;
  lote_ia_restante?: number;
  lote_fiscal_restante?: number;
  planos?: PlanoAssinaturaConfig[];
  regras_lote?: Partial<RegrasLoteConfig> & {
    ia_leitura_por_credito?: number;
  };
}

export interface ConsumoLoteResposta {
  ok: boolean;
  slug: string;
  tipo: TipoLoteConsumo;
  credito_consumido: number;
  saldo_creditos: number;
  lote_restante: number;
  idempotente?: boolean;
}

export interface TrilhaEstadoResposta {
  caso_id: string;
  codigo_servico: string;
  etapa_atual: EtapaTrilha;
  modo_conducao: ModoConducao;
  dados_informados: Record<string, unknown>;
  checklist_conferidos?: string[];
  rascunho_pronto: boolean;
  conferencia_concluida: boolean;
  concluido: boolean;
}

export interface ParecerHibridoResposta {
  caso_id: string;
  total_vinculos: number;
  pendencias_criticas: unknown[];
  bloqueado_para_emissao_parecer: boolean;
  aviso_escopo: string;
}

export const GRUPOS_FINALIDADE: GrupoFinalidadeConfig[] = [
  {
    id: "vinculos_e_tempo",
    titulo: "CNIS, Vínculos e Tempo Especial",
    subtitulo: "Leitura de extratos, vínculos, PPP e conferência documental.",
  },
  {
    id: "regras_e_revisao",
    titulo: "Regras de Transição, IR e Apuração Documental",
    subtitulo: "Cenários, isenção de IR por doença grave e apuração de teto documental.",
  },
  {
    id: "defesa_e_parecer",
    titulo: "Recurso, Perícia e Parecer",
    subtitulo: "Documentos, declarações, conferência e emissão de parecer.",
  },
  {
    id: "rotina_e_escritorio",
    titulo: "Emissão Fiscal, Consultas e Administrativos",
    subtitulo: "Emissão, retificação e cancelamento de NF/guias, consultas e rotina.",
  },
];

/** Data do evento DD/MM/AAAA (ou vazia = hoje) em ISO, para as tabelas e a Selic da data certa. */
export function isoDataEvento(v?: string): string {
  const m = (v || "").trim().match(/^(\d{2})\/(\d{2})\/(\d{4})$/);
  const d = m ? new Date(`${m[3]}-${m[2]}-${m[1]}T12:00:00Z`) : null;
  return d && !isNaN(d.getTime()) && d.toISOString().slice(5, 7) === m![2] ? d.toISOString() : new Date().toISOString();
}

export const CATALOGO_SERVICOS_APOSENTEI: ServicoAposenteiItem[] = [
  {
    slug: "restituicao-contribuicao-acima-do-teto",
    nome: "Restituição de Contribuição Acima do Teto",
    grupo: "regras_e_revisao",
    tipoLote: "ia_leitura",
    resumoDemanda:
      "Apura valores recolhidos acima do teto documental a partir de CNIS, contracheques, pró-labore, recibos e GPS, com memória de origem.",
    perfisAtendidos: ["consumidor", "escritorio_advogado", "contador"],
    rotaApp: CAMINHOS_ROTAS.conferencia,
    rotaWeb: CAMINHOS_ROTAS.web.conferencia,
    caminho: [
      "APOSENTEI!",
      "Serviços",
      "Restituição de Contribuição Acima do Teto",
    ],
    origemBase: "mercado_e_incluso",
    apuracaoTetoDocumental: true,
    camposInicio: [
      {
        key: "competencia_teto",
        label: "Competência (MM/AAAA, últimos 5 anos)",
        placeholder: "Ex.: 03/2026",
        tipo: "texto",
      },
      {
        key: "data_evento_teto",
        label: "Data do evento: pedido ou pagamento da restituição (DD/MM/AAAA)",
        placeholder: "Vazio = hoje",
        tipo: "texto",
      },
      {
        key: "soma_bases_teto",
        label: "Soma das bases concomitantes nos documentos (R$)",
        placeholder: "Ex.: 12500.00",
        tipo: "numero_brl",
      },
      {
        key: "aliquota_teto",
        label: "Alíquota aplicada (%) · preenchida pela tabela da competência",
        placeholder: "Ex.: 14",
        tipo: "numero_brl",
      },
      {
        key: "selic_estimada_pct",
        label: "Selic acumulada (%) · preenchida pelo Banco Central até a data do evento",
        placeholder: "Ex.: 5.40",
        tipo: "numero_brl",
      },
    ],
    passosDetalhados: [
      {
        ordem: 1,
        titulo: "Informar competência e bases documentais",
        detalhe:
          "Informe a competência (MM/AAAA), a soma das bases concomitantes nos documentos, a alíquota e a Selic aplicada.",
      },
      {
        ordem: 2,
        titulo: "Conferir memória de origem e documentos",
        detalhe:
          "Acompanhe a leitura detalhada (2 a 5 minutos) e revise a memória com documento de origem, tabela de teto e data.",
      },
      {
        ordem: 3,
        titulo: "Validar conferência e concluir",
        detalhe:
          "Confira os comprovantes reunidos e conclua o registro da apuração documental.",
      },
    ],
    leituraDocumento: {
      documentoNecessario:
        "CNIS (Extrato de Contribuição), contracheques/holerites, comprovantes de pró-labore, recibos de autônomo e GPS pagas.",
      oQuePreenche:
        "Bases de contribuição concomitantes da competência, teto de referência e memória de apuração com origem identificada.",
      oQuePermiteConferir:
        "Soma mensal das bases concomitantes, janela de 5 anos, excedente documental frente ao teto e atenção a RPPS ou descontos sem repasse.",
    },
    dicaMeio:
      "Compare mês a mês a soma das bases concomitantes com o teto oficial da competência (R$ 8.475,55 em 2026) e mantenha a memória de origem junto ao valor.",
    checklistFim: [
      "Conferir competência dentro dos últimos 5 anos e teto vigente",
      "Revisar CNIS, holerites, pró-labore, recibos e GPS anexados",
      "Confirmar a memória de origem do valor apurado",
    ],
    travaApenasParecerCritico: false,
  },
  {
    slug: "emissao-fiscal-e-guias",
    nome: "Emissão Fiscal (Emissão, Retificação e Cancelamento)",
    grupo: "rotina_e_escritorio",
    tipoLote: "operacional_fiscal",
    resumoDemanda:
      "Concentra emissão, retificação e cancelamento de NF, comprovantes e guias em lote de até 3 atos fiscais ou consultas por crédito.",
    perfisAtendidos: ["escritorio_advogado", "contador", "empresa"],
    rotaApp: CAMINHOS_ROTAS.officeTools,
    rotaWeb: CAMINHOS_ROTAS.consultas,
    caminho: [
      "APOSENTEI!",
      "Serviços Fiscais",
      "Emissão, Retificação e Cancelamento",
    ],
    origemBase: "mercado_e_incluso",
    suportaEmissaoFiscal: true,
    camposInicio: [
      {
        key: "contribuinte_emissao",
        label: "Contribuinte (CPF/CNPJ)",
        placeholder: "Ex.: documento ou inscrição",
        tipo: "texto",
      },
      {
        key: "competencia_emissao",
        label: "Competência ou período",
        placeholder: "Ex.: mês/ano",
        tipo: "texto",
      },
      {
        key: "tipo_emissao_fiscal",
        label: "Tipo de NF, comprovante ou guia",
        placeholder: "Ex.: NF, guia ou comprovante fiscal",
        tipo: "texto",
      },
    ],
    passosDetalhados: [
      {
        ordem: 1,
        titulo: "Escolher Emissão, Retificação ou Cancelamento",
        detalhe:
          "Selecione a ação fiscal, informe contribuinte, competência, tipo de documento/NF e, se for retificação ou cancelamento, a referência anterior.",
      },
      {
        ordem: 2,
        titulo: "Conduzir em lote e conferir documentos",
        detalhe:
          "Escolha Automatizado ou Manual + Leitura de Documentos (2 a 5 minutos se houver leitura); lote de até 3 atos fiscais ou consultas por crédito.",
      },
      {
        ordem: 3,
        titulo: "Validar dados e concluir ação fiscal",
        detalhe:
          "Confira identificação, competência, referência anterior (quando aplicável) e conclua a etapa.",
      },
    ],
    leituraDocumento: {
      documentoNecessario:
        "Documentos fiscais, NF/guias anteriores (para retificação ou cancelamento) e comprovantes do período.",
      oQuePreenche:
        "Dados do contribuinte, competência, tipo de documento e referência de retificação ou cancelamento.",
      oQuePermiteConferir:
        "Consistência dos dados emitidos, retificados ou cancelados, competência e pendências do período.",
    },
    dicaMeio:
      "Confira os dados de emissão, retificação ou cancelamento e os comprovantes antes de encerrar o lote.",
    checklistFim: [
      "Conferir ação selecionada (Emissão, Retificação ou Cancelamento)",
      "Revisar contribuinte, competência e referência anterior (se houver)",
      "Confirmar conclusão da operação fiscal",
    ],
    travaApenasParecerCritico: false,
  },
  {
    slug: "isencao-ir-e-restituicao-doenca-grave",
    nome: "Isenção de IR e Restituição por Doença Grave",
    grupo: "regras_e_revisao",
    tipoLote: "ia_leitura",
    resumoDemanda:
      "Conduz pedido, declaração, retificação, cancelamento ou acompanhamento com protocolo e consentimento para dado sensível de saúde.",
    perfisAtendidos: ["consumidor", "escritorio_advogado", "contador"],
    rotaApp: CAMINHOS_ROTAS.documentos,
    rotaWeb: CAMINHOS_ROTAS.web.documentos,
    caminho: [
      "APOSENTEI!",
      "Serviços",
      "Isenção de IR e Restituição por Doença Grave",
    ],
    origemBase: "mercado_e_incluso",
    suportaFinalidadesAcao: true,
    exigeConsentimentoDadosSensiveis: true,
    camposInicio: [
      {
        key: "sexo",
        label: "Sexo",
        placeholder: "Selecione Masculino ou Feminino",
        tipo: "sexo_botoes",
      },
      {
        key: "data_nascimento",
        label: "Data de nascimento",
        placeholder: "Ex.: 15/03/1968",
        tipo: "data",
      },
      {
        key: "deficiencia_laudo",
        label: "Deficiência e data do primeiro laudo",
        placeholder: "Data do primeiro laudo emitido",
        tipo: "deficiencia_primeiro_laudo",
      },
    ],
    passosDetalhados: [
      {
        ordem: 1,
        titulo: "Escolher a ação e informar os dados do caso",
        detalhe:
          "Selecione Pedido, Declaração, Retificação, Cancelamento ou Acompanhamento, preencha sexo, nascimento, eventual primeiro laudo de deficiência e os campos específicos da ação.",
      },
      {
        ordem: 2,
        titulo: "Ler documentos, registrar ação e conferir protocolo",
        detalhe:
          "Acompanhe a leitura detalhada dos documentos (2 a 5 minutos), confirme o envio em dois toques e confira o protocolo retornado pelo servidor.",
      },
      {
        ordem: 3,
        titulo: "Registrar consentimento de dado de saúde e concluir",
        detalhe:
          "Confirme o consentimento específico para dado sensível de saúde e valide o checklist da modalidade antes de concluir.",
      },
    ],
    leituraDocumento: {
      documentoNecessario:
        "Laudo médico/pericial, comprovante de aposentadoria/pensão/reforma, informes/extratos ou comprovante de protocolo anterior (conforme a ação).",
      oQuePreenche:
        "Marcos temporais do laudo e do benefício, referência do protocolo/declaração e pontos da ação escolhida no histórico do caso.",
      oQuePermiteConferir:
        "Coerência entre datas do laudo e do benefício, status e histórico de atualizações do protocolo e pendências documentais.",
    },
    dicaMeio:
      "Escolha a modalidade da ação, confira os documentos necessários e registre o envio ou consulta para obter retorno do servidor.",
    checklistFim: [
      "Conferir laudo e datas informadas",
      "Verificar extratos e comprovantes anexados",
      "Confirmar a revisão dos pontos apontados",
    ],
    travaApenasParecerCritico: false,
  },
  {
    slug: "leitura-cnis-e-vinculos",
    nome: "Leitura de CNIS e Grade de Vínculos",
    grupo: "vinculos_e_tempo",
    tipoLote: "ia_leitura",
    resumoDemanda:
      "Lê vínculos e remunerações, organiza a grade e apoia a conferência do histórico.",
    perfisAtendidos: ["consumidor", "escritorio_advogado", "contador"],
    rotaApp: CAMINHOS_ROTAS.cnis,
    rotaWeb: CAMINHOS_ROTAS.web.cnis,
    caminho: ["APOSENTEI!", "Serviços", "Leitura de CNIS e Vínculos"],
    origemBase: "incluso",
    camposInicio: [
      { key: "sexo", label: "Sexo", placeholder: "Selecione Masculino ou Feminino", tipo: "sexo_botoes" },
      { key: "data_nascimento", label: "Data de nascimento", placeholder: "Ex.: 15/03/1968", tipo: "data" },
      {
        key: "deficiencia_laudo",
        label: "Deficiência e data do primeiro laudo",
        placeholder: "Data do primeiro laudo emitido",
        tipo: "deficiencia_primeiro_laudo",
      },
      { key: "base_cnis", label: "CNIS ou vínculo principal", placeholder: "Arquivo enviado ou período", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Informar dados do segurado e CNIS", detalhe: "Selecione Masculino ou Feminino, data de nascimento, eventual primeiro laudo de deficiência e referência do CNIS." },
      { ordem: 2, titulo: "Conferir grade e origens", detalhe: "Revise os vínculos lidos, compare Documento vs. Ajuste Manual e divida ou restaure períodos se necessário." },
      { ordem: 3, titulo: "Validar resumo do histórico", detalhe: "Confira datas, remunerações e pendências antes de concluir a etapa." },
    ],
    leituraDocumento: {
      documentoNecessario: "Extrato CNIS recente ou comprovante de vínculo/remuneração (e primeiro laudo de deficiência, se houver).",
      oQuePreenche: "Grade de vínculos, datas de início/fim, remunerações base e registro do primeiro laudo de deficiência.",
      oQuePermiteConferir: "Datas de vínculos, lacunas contributivas, remunerações e diferenças entre documento e ajuste manual.",
    },
    dicaMeio:
      "Confira os períodos lidos, ajuste o que for preciso e compare o dado do documento com os ajustes manuais.",
    checklistFim: [
      "Conferir datas de início e fim dos vínculos",
      "Revisar os ajustes feitos",
      "Confirmar o resumo do histórico",
    ],
    travaApenasParecerCritico: false,
  },
  {
    slug: "tempo-especial-e-ppp",
    nome: "Tempo Especial e Análise de PPP",
    grupo: "vinculos_e_tempo",
    tipoLote: "ia_leitura",
    resumoDemanda:
      "Organiza os períodos com exposição do PPP e cruza com o histórico do caso.",
    perfisAtendidos: ["consumidor", "escritorio_advogado", "contador", "empresa"],
    rotaApp: `${CAMINHOS_ROTAS.documentos}?kind=ppp` as Href,
    rotaWeb: `${CAMINHOS_ROTAS.web.documentos}?kind=ppp` as Href,
    caminho: ["APOSENTEI!", "Serviços", "Tempo Especial e PPP"],
    origemBase: "mercado_e_incluso",
    camposInicio: [
      { key: "sexo", label: "Sexo", placeholder: "Selecione Masculino ou Feminino", tipo: "sexo_botoes" },
      { key: "data_nascimento", label: "Data de nascimento", placeholder: "Ex.: 15/03/1968", tipo: "data" },
      {
        key: "deficiencia_laudo",
        label: "Deficiência e data do primeiro laudo",
        placeholder: "Data do primeiro laudo emitido",
        tipo: "deficiencia_primeiro_laudo",
      },
      { key: "agente_risco", label: "Atividade ou agente do PPP", placeholder: "Ex.: ruído, químico ou função", tipo: "texto" },
      { key: "periodos_ppp", label: "Períodos informados", placeholder: "Ex.: 01/1995 a 06/2020", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Registrar dados base e períodos do PPP", detalhe: "Informe sexo, nascimento, eventual primeiro laudo de deficiência, agentes/funções e períodos do PPP." },
      { ordem: 2, titulo: "Cruzar com vínculos e anexos", detalhe: "Verifique a correspondência entre os períodos do PPP e o histórico do caso." },
      { ordem: 3, titulo: "Conferir pendências documentais", detalhe: "Valide se há documentos faltantes ou inconsistências antes de concluir." },
    ],
    leituraDocumento: {
      documentoNecessario: "PPP (Perfil Profissiográfico Previdenciário) e documentos técnicos/laudos correlatos.",
      oQuePreenche: "Períodos de exposição, funções/atividades e agentes indicados no documento.",
      oQuePermiteConferir: "Alinhamento entre datas do PPP e vínculos do histórico, além de anexos ou registros pendentes.",
    },
    dicaMeio:
      "Revise os períodos e anexos do PPP junto ao histórico do caso para identificar o que já consta.",
    checklistFim: [
      "Conferir períodos e anexos do PPP",
      "Verificar documentos pendentes",
      "Confirmar a leitura final",
    ],
    travaApenasParecerCritico: false,
  },
  {
    slug: "regras-transicao-e-vantajosidade",
    nome: "Regras de Transição e Cenários",
    grupo: "regras_e_revisao",
    tipoLote: "ia_leitura",
    resumoDemanda:
      "Compara as regras aplicáveis ao histórico e destaca os cenários mais vantajosos.",
    perfisAtendidos: ["consumidor", "escritorio_advogado"],
    rotaApp: CAMINHOS_ROTAS.analise,
    rotaWeb: CAMINHOS_ROTAS.analise,
    caminho: ["APOSENTEI!", "Serviços", "Regras de Transição e Cenários"],
    origemBase: "mercado_e_incluso",
    camposInicio: [
      { key: "sexo", label: "Sexo", placeholder: "Selecione Masculino ou Feminino", tipo: "sexo_botoes" },
      { key: "data_nascimento", label: "Data de nascimento", placeholder: "Ex.: 15/03/1968", tipo: "data" },
      {
        key: "deficiencia_laudo",
        label: "Deficiência e data do primeiro laudo",
        placeholder: "Data do primeiro laudo emitido",
        tipo: "deficiencia_primeiro_laudo",
      },
      { key: "historico_resumo", label: "Tempo e base do histórico", placeholder: "CNIS ou tempo apurado", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Informar sexo, nascimento, laudo e histórico", detalhe: "Selecione Masculino ou Feminino, data de nascimento, eventual primeiro laudo de deficiência e base contributiva." },
      { ordem: 2, titulo: "Comparar cenários revelados", detalhe: "Analise as regras aplicáveis ao histórico para identificar a alternativa mais vantajosa." },
      { ordem: 3, titulo: "Revisar requisitos e documentos", detalhe: "Confira os pontos verificados no histórico antes de finalizar." },
    ],
    leituraDocumento: {
      documentoNecessario: "Extrato CNIS atualizado e comprovantes de tempo ou laudo inicial de deficiência, quando houver.",
      oQuePreenche: "Parâmetros temporais e de enquadramento extraídos do histórico e do documento.",
      oQuePermiteConferir: "Requisitos temporais verificados no histórico e comparação entre os cenários revelados.",
    },
    dicaMeio:
      "Veja os cenários revelados pelo histórico e compare os requisitos de cada regra.",
    checklistFim: [
      "Conferir tempo e requisitos avaliados",
      "Verificar documentos pendentes",
      "Confirmar o resumo dos cenários",
    ],
    travaApenasParecerCritico: false,
  },
  {
    slug: "revisao-e-valores-nao-recebidos",
    nome: "Revisão e Valores Documentais",
    grupo: "regras_e_revisao",
    tipoLote: "ia_leitura",
    resumoDemanda:
      "Aponta inconsistências ou diferenças no histórico a partir dos documentos enviados.",
    perfisAtendidos: ["consumidor", "escritorio_advogado", "contador"],
    rotaApp: CAMINHOS_ROTAS.conferencia,
    rotaWeb: CAMINHOS_ROTAS.web.conferencia,
    caminho: ["APOSENTEI!", "Serviços", "Revisão e Valores Documentais"],
    origemBase: "mercado_e_incluso",
    camposInicio: [
      { key: "carta_beneficio", label: "Benefício ou extrato", placeholder: "Ex.: número do benefício ou extrato", tipo: "texto" },
      { key: "ponto_revisao", label: "Motivo da conferência", placeholder: "Ex.: conferência ou diferença", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Informar benefício e ponto de conferência", detalhe: "Registre o benefício/extrato e o motivo da conferência ou diferença observada." },
      { ordem: 2, titulo: "Cruzar documentos e histórico", detalhe: "Compare cartas, extratos e vínculos para identificar inconsistências no histórico." },
      { ordem: 3, titulo: "Conferir pontos apontados", detalhe: "Revise os comprovantes anexados e conclua a etapa de conferência." },
    ],
    leituraDocumento: {
      documentoNecessario: "Carta de concessão, memória/extrato ou comprovantes vinculados ao benefício e ao período.",
      oQuePreenche: "Referências do benefício, datas e pontos destacados para conferência do histórico.",
      oQuePermiteConferir: "Divergências de vínculos, períodos ou registros entre o documento enviado e o histórico.",
    },
    dicaMeio:
      "Reúna cartas, extratos e vínculos para verificar os pontos do histórico com clareza.",
    checklistFim: [
      "Conferir documentos anexados",
      "Revisar os pontos apontados",
      "Confirmar a conclusão",
    ],
    travaApenasParecerCritico: false,
  },
  {
    slug: "conferencia-correcao-e-entrega",
    nome: "Conferência, Correção e Entrega",
    grupo: "regras_e_revisao",
    tipoLote: "ia_leitura",
    resumoDemanda:
      "Confere dados e vínculos, organiza ajustes de correção e prepara a entrega do caso.",
    perfisAtendidos: ["consumidor", "escritorio_advogado", "contador"],
    rotaApp: CAMINHOS_ROTAS.conferencia,
    rotaWeb: CAMINHOS_ROTAS.web.conferencia,
    caminho: ["APOSENTEI!", "Serviços", "Conferência, Correção e Entrega"],
    origemBase: "incluso",
    camposInicio: [
      { key: "item_conferencia", label: "Item para conferência ou ajuste", placeholder: "Ex.: vínculo, data ou pendência", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Selecionar o ponto a conferir", detalhe: "Indique o vínculo, data ou pendência que precisa de conferência ou ajuste." },
      { ordem: 2, titulo: "Aplicar correções e registrar origem", detalhe: "Revise os ajustes e mantenha a rastreabilidade das alterações no histórico." },
      { ordem: 3, titulo: "Preparar entrega final", detalhe: "Verifique os anexos de apoio e confirme que a conferência está pronta." },
    ],
    leituraDocumento: {
      documentoNecessario: "Documentos comprobatórios e extratos ligados ao vínculo ou pendência a corrigir.",
      oQuePreenche: "Campos de conferência e registro de ajustes realizados sobre os dados do caso.",
      oQuePermiteConferir: "Correções aplicadas, origem documental dos dados e completude para entrega.",
    },
    dicaMeio:
      "Revise os pontos que precisam de correção ou complemento antes de preparar a entrega.",
    checklistFim: [
      "Conferir itens corrigidos ou ajustados",
      "Verificar documentos de apoio anexados",
      "Confirmar a preparação para entrega",
    ],
    travaApenasParecerCritico: false,
  },
  {
    slug: "recurso-pericia-e-parecer",
    nome: "Recurso, Perícia e Parecer Jurídico",
    grupo: "defesa_e_parecer",
    tipoLote: "ia_leitura",
    resumoDemanda:
      "Organiza provas, laudos, declarações e a emissão do parecer do caso.",
    perfisAtendidos: ["consumidor", "escritorio_advogado"],
    rotaApp: `${CAMINHOS_ROTAS.documentos}?kind=laudo` as Href,
    rotaWeb: `${CAMINHOS_ROTAS.web.documentos}?kind=laudo` as Href,
    caminho: ["APOSENTEI!", "Serviços", "Recurso, Perícia e Parecer"],
    origemBase: "mercado_e_incluso",
    camposInicio: [
      { key: "assunto_caso", label: "Assunto do caso", placeholder: "Ex.: recurso, perícia ou parecer", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Definir o assunto do caso", detalhe: "Informe se o foco envolve recurso, perícia ou parecer técnico-jurídico." },
      { ordem: 2, titulo: "Reunir provas, laudos e minutas", detalhe: "Organize laudos, decisões e declarações que fundamentam a análise." },
      { ordem: 3, titulo: "Verificar pendências críticas para o parecer", detalhe: "Confira os pontos finais; se houver pendência crítica, resolva antes da emissão final do parecer." },
    ],
    leituraDocumento: {
      documentoNecessario: "Laudos médicos ou técnicos, decisões, PPP e documentos probatórios do caso.",
      oQuePreenche: "Base probatória, datas de referência e pontos de análise para a minuta do parecer.",
      oQuePermiteConferir: "Coerência entre provas e histórico e ausência de pendências críticas para emissão final do parecer.",
    },
    dicaMeio:
      "Organize os laudos, decisões e comprovantes antes da revisão final do parecer.",
    checklistFim: [
      "Conferir laudos e documentos do caso",
      "Verificar se há pendências críticas no parecer",
      "Confirmar a revisão final",
    ],
    travaApenasParecerCritico: true,
  },
  {
    slug: "declaracoes-e-documentos-caso",
    nome: "Declarações e Pasta de Documentos",
    grupo: "defesa_e_parecer",
    tipoLote: "ia_leitura",
    resumoDemanda:
      "Prepara declarações e reúne documentos pessoais, médicos e comprobatórios.",
    perfisAtendidos: ["consumidor", "escritorio_advogado", "contador", "empresa"],
    rotaApp: CAMINHOS_ROTAS.declaracoes,
    rotaWeb: CAMINHOS_ROTAS.web.documentos,
    caminho: ["APOSENTEI!", "Serviços", "Declarações e Documentos"],
    origemBase: "incluso",
    camposInicio: [
      { key: "tipo_solicitacao", label: "Documento ou declaração", placeholder: "Ex.: declaração ou comprovante", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Escolher declaração ou documento", detalhe: "Informe o tipo de declaração ou comprovante que será organizado na pasta." },
      { ordem: 2, titulo: "Enviar e aguardar leitura detalhada", detalhe: "Anexe os arquivos legíveis; a leitura detalhada leva de 2 a 5 minutos." },
      { ordem: 3, titulo: "Conferir legibilidade e dados", detalhe: "Verifique se as informações estão completas e legíveis antes de concluir." },
    ],
    leituraDocumento: {
      documentoNecessario: "Documentos pessoais, comprovantes, laudos ou declarações referentes ao pedido.",
      oQuePreenche: "Dados extraídos do documento na pasta do caso para apoiar declarações e conferências.",
      oQuePermiteConferir: "Legibilidade das páginas, datas e informações essenciais antes do envio ou conclusão.",
    },
    dicaMeio:
      "Envie os arquivos com boa leitura e confira os dados antes de avançar.",
    checklistFim: [
      "Conferir dados preenchidos",
      "Verificar se os arquivos estão legíveis",
      "Confirmar a entrega",
    ],
    travaApenasParecerCritico: false,
  },
  {
    slug: "acompanhamento-andamento-e-pedidos",
    nome: "Acompanhamento de Andamento e Pedidos",
    grupo: "defesa_e_parecer",
    tipoLote: "operacional_fiscal",
    resumoDemanda:
      "Acompanha o andamento das solicitações, atualizações do caso e histórico de pedidos.",
    perfisAtendidos: ["consumidor", "escritorio_advogado", "contador", "empresa"],
    rotaApp: CAMINHOS_ROTAS.consultas,
    rotaWeb: CAMINHOS_ROTAS.consultas,
    caminho: ["APOSENTEI!", "Serviços", "Acompanhamento e Pedidos"],
    origemBase: "incluso",
    camposInicio: [
      { key: "referencia_pedido", label: "Caso, protocolo ou pedido", placeholder: "Ex.: número ou referência", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Informar referência do pedido ou caso", detalhe: "Digite o número, protocolo ou identificação para localizar o acompanhamento." },
      { ordem: 2, titulo: "Consultar atualizações do andamento", detalhe: "Verifique os registros mais recentes e confira se há alguma etapa em aberto." },
      { ordem: 3, titulo: "Confirmar leitura do status", detalhe: "Registre a conferência do andamento atual do pedido ou caso." },
    ],
    leituraDocumento: {
      documentoNecessario: "Comprovante de protocolo, notificação ou extrato de andamento do pedido.",
      oQuePreenche: "Número de referência, datas de registro e atualizações identificadas no documento.",
      oQuePermiteConferir: "Status atual do andamento, prazos ou exigências informadas e pendências abertas.",
    },
    dicaMeio:
      "Verifique as atualizações mais recentes e confira se há novo documento ou etapa pendente.",
    checklistFim: [
      "Conferir o status atual do acompanhamento",
      "Verificar se há nova pendência informada",
      "Confirmar a conferência do andamento",
    ],
    travaApenasParecerCritico: false,
  },
  {
    slug: "consulta-situacao-fiscal",
    nome: "Consulta de Situação Fiscal",
    grupo: "rotina_e_escritorio",
    tipoLote: "operacional_fiscal",
    resumoDemanda:
      "Consulta situação fiscal e regularidade do contribuinte em lote de até 3 atos por crédito.",
    perfisAtendidos: ["escritorio_advogado", "contador", "empresa"],
    rotaApp: CAMINHOS_ROTAS.consultas,
    rotaWeb: CAMINHOS_ROTAS.consultas,
    caminho: ["APOSENTEI!", "Serviços Fiscais", "Situação Fiscal"],
    origemBase: "mercado_e_incluso",
    camposInicio: [
      { key: "identificador_fiscal", label: "Contribuinte (CPF/CNPJ)", placeholder: "Ex.: documento ou inscrição", tipo: "texto" },
      { key: "competencia", label: "Competência ou período", placeholder: "Ex.: mês/ano", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Informar contribuinte e período", detalhe: "Preencha a identificação e a competência para consulta fiscal." },
      { ordem: 2, titulo: "Executar consulta e conferir retorno", detalhe: "Escolha Automatizado ou Manual + Leitura de Documentos (2 a 5 minutos se houver leitura)." },
      { ordem: 3, titulo: "Validar situação e concluir", detalhe: "Confira os pontos retornados e registre a conclusão." },
    ],
    leituraDocumento: {
      documentoNecessario: "Comprovantes fiscais ou extratos de referência do contribuinte.",
      oQuePreenche: "Dados de identificação, competência e pontos observados na consulta.",
      oQuePermiteConferir: "Situação fiscal apontada, regularidade do período e pendências registradas.",
    },
    dicaMeio: "Confira a situação retornada e os comprovantes antes de encerrar o lote.",
    checklistFim: ["Conferir contribuinte e período", "Revisar pendências ou alertas", "Confirmar conclusão da consulta"],
    travaApenasParecerCritico: false,
  },
  {
    slug: "consulta-debitos-e-parcelamentos",
    nome: "Consulta de Débitos e Parcelamentos",
    grupo: "rotina_e_escritorio",
    tipoLote: "operacional_fiscal",
    resumoDemanda:
      "Consulta débitos, parcelamentos e pendências em aberto em lote de até 3 atos por crédito.",
    perfisAtendidos: ["escritorio_advogado", "contador", "empresa"],
    rotaApp: CAMINHOS_ROTAS.consultas,
    rotaWeb: CAMINHOS_ROTAS.consultas,
    caminho: ["APOSENTEI!", "Serviços Fiscais", "Débitos e Parcelamentos"],
    origemBase: "mercado_e_incluso",
    camposInicio: [
      { key: "contribuinte_debitos", label: "Contribuinte ou referência", placeholder: "Ex.: inscrição ou caso", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Indicar a referência da consulta", detalhe: "Informe o contribuinte ou caso para verificar débitos e parcelamentos." },
      { ordem: 2, titulo: "Conferir pendências e parcelas", detalhe: "Analise os itens retornados no modo escolhido." },
      { ordem: 3, titulo: "Registrar conferência", detalhe: "Verifique se há pendência para o período e conclua." },
    ],
    leituraDocumento: {
      documentoNecessario: "Demonstrativos de débitos, parcelamentos ou comprovantes de pagamento.",
      oQuePreenche: "Referências de débitos, parcelas e períodos vinculados ao contribuinte.",
      oQuePermiteConferir: "Itens em aberto, parcelas quitadas ou pendentes e prazos de acompanhamento.",
    },
    dicaMeio: "Compare os débitos e parcelamentos retornados com o controle interno do período.",
    checklistFim: ["Conferir débitos e parcelamentos listados", "Verificar prazos e pendências", "Confirmar conclusão"],
    travaApenasParecerCritico: false,
  },
  {
    slug: "consulta-declaracoes-e-obrigacoes",
    nome: "Consulta de Declarações e Obrigações",
    grupo: "rotina_e_escritorio",
    tipoLote: "operacional_fiscal",
    resumoDemanda:
      "Verifica entregas, declarações e obrigações vinculadas ao período em lote de até 3 atos por crédito.",
    perfisAtendidos: ["contador", "empresa"],
    rotaApp: CAMINHOS_ROTAS.consultas,
    rotaWeb: CAMINHOS_ROTAS.consultas,
    caminho: ["APOSENTEI!", "Serviços Fiscais", "Declarações e Obrigações"],
    origemBase: "mercado_e_incluso",
    camposInicio: [
      { key: "obrigacao_periodo", label: "Obrigação ou período", placeholder: "Ex.: declaração ou competência", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Definir obrigação e competência", detalhe: "Informe a obrigação ou período a ser consultado." },
      { ordem: 2, titulo: "Conferir status de entrega", detalhe: "Verifique o retorno e eventuais pendências." },
      { ordem: 3, titulo: "Concluir conferência", detalhe: "Confirme os dados verificados antes de encerrar." },
    ],
    leituraDocumento: {
      documentoNecessario: "Recibos de entrega, declarações ou comprovantes do período.",
      oQuePreenche: "Identificação da obrigação, competência e status de entrega apurado.",
      oQuePermiteConferir: "Confirmação de entrega, competência correta e pendências pendentes.",
    },
    dicaMeio: "Revise os status de entrega e pendências antes de avançar.",
    checklistFim: ["Conferir obrigação e período", "Verificar pendências de entrega", "Confirmar conclusão"],
    travaApenasParecerCritico: false,
  },
  {
    slug: "emissao-consulta-comprovantes-guias",
    nome: "Comprovantes e Guias Operacionais",
    grupo: "rotina_e_escritorio",
    tipoLote: "operacional_fiscal",
    resumoDemanda:
      "Consulta e confere comprovantes e guias operacionais em lote de até 3 atos por crédito.",
    perfisAtendidos: ["escritorio_advogado", "contador", "empresa"],
    rotaApp: CAMINHOS_ROTAS.officeTools,
    rotaWeb: CAMINHOS_ROTAS.consultas,
    caminho: ["APOSENTEI!", "Serviços Fiscais", "Comprovantes e Guias"],
    origemBase: "mercado_e_incluso",
    camposInicio: [
      { key: "tipo_guia_comprovante", label: "Tipo de guia ou comprovante", placeholder: "Ex.: comprovante ou guia", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Selecionar o tipo de guia ou comprovante", detalhe: "Informe o documento operacional desejado." },
      { ordem: 2, titulo: "Consultar e conferir", detalhe: "Consulte e verifique os dados; leitura documental leva de 2 a 5 minutos." },
      { ordem: 3, titulo: "Conferir e concluir", detalhe: "Valide os dados do comprovante antes de finalizar." },
    ],
    leituraDocumento: {
      documentoNecessario: "Guias, comprovantes de pagamento ou documentos operacionais do período.",
      oQuePreenche: "Tipo de documento, datas e referências extraídas da guia ou comprovante.",
      oQuePermiteConferir: "Dados da guia/comprovante, legibilidade e correspondência com o período.",
    },
    dicaMeio: "Confira os dados consultados antes de arquivar ou concluir.",
    checklistFim: ["Conferir dados da guia ou comprovante", "Verificar legibilidade e referências", "Confirmar conclusão"],
    travaApenasParecerCritico: false,
  },
  {
    slug: "consulta-documentos-fiscais",
    nome: "Consulta de Documentos Fiscais",
    grupo: "rotina_e_escritorio",
    tipoLote: "operacional_fiscal",
    resumoDemanda:
      "Consulta e confere documentos fiscais e eventos vinculados em lote de até 3 atos por crédito.",
    perfisAtendidos: ["contador", "empresa"],
    rotaApp: CAMINHOS_ROTAS.consultas,
    rotaWeb: CAMINHOS_ROTAS.consultas,
    caminho: ["APOSENTEI!", "Serviços Fiscais", "Documentos Fiscais"],
    origemBase: "mercado_e_incluso",
    camposInicio: [
      { key: "chave_ou_periodo_doc", label: "Chave, número ou período", placeholder: "Ex.: identificação ou período", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Informar identificação ou período", detalhe: "Digite a referência do documento fiscal para consulta." },
      { ordem: 2, titulo: "Consultar e conferir situação", detalhe: "Verifique a situação do documento e possíveis eventos." },
      { ordem: 3, titulo: "Concluir consulta", detalhe: "Confirme a conferência do documento fiscal." },
    ],
    leituraDocumento: {
      documentoNecessario: "Documento fiscal, chave/número ou registro vinculado ao período.",
      oQuePreenche: "Identificação do documento, datas e eventos associados à consulta.",
      oQuePermiteConferir: "Status do documento, eventos registrados e eventuais pendências.",
    },
    dicaMeio: "Confira o status e os dados principais do documento fiscal consultado.",
    checklistFim: ["Conferir identificação e status", "Verificar eventos ou pendências", "Confirmar conclusão"],
    travaApenasParecerCritico: false,
  },
  {
    slug: "conferencia-lancamentos-movimentacoes",
    nome: "Conferência de Lançamentos e Movimentações",
    grupo: "rotina_e_escritorio",
    tipoLote: "operacional_fiscal",
    resumoDemanda:
      "Confere lançamentos e movimentações do período com modos Automatizado ou Manual + Leitura de Documentos.",
    perfisAtendidos: ["escritorio_advogado", "contador", "empresa"],
    rotaApp: CAMINHOS_ROTAS.officeTools,
    rotaWeb: CAMINHOS_ROTAS.web.escritorio,
    caminho: ["APOSENTEI!", "Serviços Fiscais", "Lançamentos e Movimentações"],
    origemBase: "incluso",
    camposInicio: [
      { key: "lote_lancamentos", label: "Período ou lote de lançamentos", placeholder: "Ex.: competência ou lote", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Selecionar período ou lote", detalhe: "Informe o período ou lote de lançamentos a conferir." },
      { ordem: 2, titulo: "Conferir lançamentos e documentos", detalhe: "Revise no modo escolhido; leitura documental leva de 2 a 5 minutos." },
      { ordem: 3, titulo: "Validar divergências e concluir", detalhe: "Confira se há diferenças pendentes e conclua." },
    ],
    leituraDocumento: {
      documentoNecessario: "Planilhas, extratos ou comprovantes de lançamentos e movimentações do período.",
      oQuePreenche: "Referências de lançamentos, períodos e itens conferidos do lote.",
      oQuePermiteConferir: "Divergências entre lançamentos e documentos e pendências de ajuste.",
    },
    dicaMeio: "Compare os lançamentos conferidos com os documentos de suporte do período.",
    checklistFim: ["Conferir lançamentos do período", "Revisar eventuais divergências", "Confirmar conclusão"],
    travaApenasParecerCritico: false,
  },
  {
    slug: "acompanhamento-protocolos-e-retornos",
    nome: "Protocolos e Retornos Operacionais",
    grupo: "rotina_e_escritorio",
    tipoLote: "operacional_fiscal",
    resumoDemanda:
      "Acompanha protocolos enviados e retornos operacionais em lote de até 3 atos por crédito.",
    perfisAtendidos: ["escritorio_advogado", "contador", "empresa"],
    rotaApp: CAMINHOS_ROTAS.consultas,
    rotaWeb: CAMINHOS_ROTAS.consultas,
    caminho: ["APOSENTEI!", "Serviços Fiscais", "Protocolos e Retornos"],
    origemBase: "incluso",
    camposInicio: [
      { key: "numero_protocolo", label: "Protocolo ou referência", placeholder: "Ex.: número do protocolo", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Informar protocolo ou referência", detalhe: "Digite o número ou identificação para acompanhar o retorno." },
      { ordem: 2, titulo: "Consultar retorno e status", detalhe: "Verifique se o protocolo foi processado ou se há retorno pendente." },
      { ordem: 3, titulo: "Registrar conferência do retorno", detalhe: "Confirme o status atualizado e conclua." },
    ],
    leituraDocumento: {
      documentoNecessario: "Comprovante de protocolo ou arquivo de retorno operacional.",
      oQuePreenche: "Número do protocolo, data de referência e status do retorno.",
      oQuePermiteConferir: "Processamento da solicitação, mensagens de retorno e pendências apontadas.",
    },
    dicaMeio: "Acompanhe o retorno até a confirmação do processamento ou apontamento de pendência.",
    checklistFim: ["Conferir protocolo e data do retorno", "Verificar pendências apontadas", "Confirmar conclusão"],
    travaApenasParecerCritico: false,
  },
  {
    slug: "atualizacao-periodica-dados-bases",
    nome: "Atualização de Dados e Bases Operacionais",
    grupo: "rotina_e_escritorio",
    tipoLote: "operacional_fiscal",
    resumoDemanda:
      "Atualiza e confere bases de dados e registros da rotina de forma independente.",
    perfisAtendidos: ["escritorio_advogado", "contador", "empresa"],
    rotaApp: CAMINHOS_ROTAS.officeTools,
    rotaWeb: CAMINHOS_ROTAS.web.escritorio,
    caminho: ["APOSENTEI!", "Serviços Administrativos", "Atualização de Dados e Bases"],
    origemBase: "incluso",
    camposInicio: [
      { key: "base_atualizacao", label: "Base ou registro a atualizar", placeholder: "Ex.: cadastros, casos ou rotina", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Escolher base ou registro", detalhe: "Informe qual base ou conjunto de registros será atualizado." },
      { ordem: 2, titulo: "Atualizar e conferir alterações", detalhe: "Acompanhe a atualização; leitura documental leva de 2 a 5 minutos." },
      { ordem: 3, titulo: "Confirmar consistência e concluir", detalhe: "Verifique se os dados estão atualizados antes de concluir." },
    ],
    leituraDocumento: {
      documentoNecessario: "Base de dados, relatório ou documento de atualização do período.",
      oQuePreenche: "Identificação da base e dados atualizados a partir do documento.",
      oQuePermiteConferir: "Consistência dos dados atualizados, alterações aplicadas e alertas.",
    },
    dicaMeio: "Confira se os dados atualizados refletem o período e o contexto esperado.",
    checklistFim: ["Conferir dados atualizados", "Verificar pendências ou alertas", "Confirmar conclusão"],
    travaApenasParecerCritico: false,
  },
  {
    slug: "crm-clientes-e-casos",
    nome: "CRM de Clientes e Casos",
    grupo: "rotina_e_escritorio",
    tipoLote: "operacional_fiscal",
    resumoDemanda:
      "Organiza atendimento, acompanhamento de clientes e andamento de casos (bônus nos planos Intermediário e Pró).",
    perfisAtendidos: ["escritorio_advogado", "contador"],
    rotaApp: CAMINHOS_ROTAS.escritorio,
    rotaWeb: CAMINHOS_ROTAS.web.escritorio,
    caminho: ["APOSENTEI!", "CRM", "Clientes e Casos"],
    origemBase: "incluso",
    camposInicio: [
      { key: "cliente_caso", label: "Cliente ou caso", placeholder: "Ex.: nome ou identificador do caso", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Localizar cliente ou caso", detalhe: "Informe o nome ou código do cliente/caso para abrir o histórico de atendimento." },
      { ordem: 2, titulo: "Atualizar notas e estágio do caso", detalhe: "Registre retornos, documentos recebidos e próximos passos do atendimento." },
      { ordem: 3, titulo: "Confirmar registro no CRM", detalhe: "Confira se o próximo passo ficou definido e conclua a atualização." },
    ],
    leituraDocumento: {
      documentoNecessario: "Documentos recebidos do cliente, comprovantes ou anotações do caso.",
      oQuePreenche: "Resumo do atendimento, documentos vinculados e próximo passo do caso.",
      oQuePermiteConferir: "Andamento do caso, documentos reunidos e prazos de acompanhamento.",
    },
    dicaMeio:
      "Centralize o acompanhamento do cliente e as etapas do caso com clareza.",
    checklistFim: [
      "Conferir registro do cliente ou caso",
      "Atualizar próximo passo de acompanhamento",
      "Confirmar o registro no CRM",
    ],
    travaApenasParecerCritico: false,
  },
  {
    slug: "rotina-administrativa-e-gestao",
    slugBackend: "rotina-fiscal-e-escritorio",
    nome: "Serviços Administrativos e Gestão",
    grupo: "rotina_e_escritorio",
    tipoLote: "operacional_fiscal",
    resumoDemanda:
      "Gerencia rotinas administrativas, organização de documentos/cadastros e operação do espaço.",
    perfisAtendidos: ["escritorio_advogado", "contador", "empresa"],
    rotaApp: CAMINHOS_ROTAS.officeTools,
    rotaWeb: CAMINHOS_ROTAS.web.escritorio,
    caminho: ["APOSENTEI!", "Serviços Administrativos", "Rotina e Gestão"],
    origemBase: "incluso",
    camposInicio: [
      { key: "rotina_adm", label: "Rotina ou solicitação administrativa", placeholder: "Ex.: cadastro, pasta ou rotina", tipo: "texto" },
    ],
    passosDetalhados: [
      { ordem: 1, titulo: "Identificar a rotina administrativa", detalhe: "Informe o cadastro, pasta ou solicitação administrativa a ser tratada." },
      { ordem: 2, titulo: "Organizar registros e documentos", detalhe: "Atualize cadastros e pastas; se houver leitura documental, o prazo é de 2 a 5 minutos." },
      { ordem: 3, titulo: "Conferir pendências e concluir", detalhe: "Verifique se todos os dados e documentos estão conferidos antes de encerrar." },
    ],
    leituraDocumento: {
      documentoNecessario: "Documentos, cadastros ou comprovantes vinculados à rotina administrativa.",
      oQuePreenche: "Registros administrativos, referências de pasta e itens conferidos.",
      oQuePermiteConferir: "Organização documental, pendências administrativas e conclusão da rotina.",
    },
    dicaMeio:
      "Organize cadastros, pastas e rotinas administrativas com clareza; a leitura documental leva de 2 a 5 minutos.",
    checklistFim: [
      "Conferir dados administrativos informados",
      "Verificar documentos e pendências da rotina",
      "Confirmar a conclusão administrativa",
    ],
    travaApenasParecerCritico: false,
  },
];

// ============================================================================
// 2. FUNÇÕES DE APOIO, APURAÇÃO DE TETO, PROTOCOLO E API
// ============================================================================

const BRL_FORMATTER = new Intl.NumberFormat("pt-BR", {
  style: "currency",
  currency: "BRL",
});

const round2 = (valor: number): number => Math.round(valor * 100) / 100;

export function formatarMoedaBrl(valor: number): string {
  return BRL_FORMATTER.format(Number.isFinite(valor) ? valor : 0);
}

export function parseNumeroDecimal(raw?: string): number {
  if (!raw) return 0;
  const limpo = raw
    .replace(/[^\d.,-]/g, "")
    .replace(/\.(?=\d{3}(?:\D|$))/g, "")
    .replace(",", ".");
  const n = Number(limpo);
  return Number.isFinite(n) ? n : 0;
}

export function obterTetoRgpsPorCompetencia(competencia: string): number {
  const limpa = String(competencia || "").trim();
  // Só MM/AAAA com mês de 01 a 12 (ex.: "13/2021" é inválida); nunca cai em teto de outro ano, zero ou último valor conhecido.
  const match = limpa.match(/^(0[1-9]|1[0-2])\/(\d{4})$/);
  if (!match) {
    throw new CompetenciaForaDaTabelaError(limpa, null);
  }
  const ano = Number(match[2]);
  const teto = TETOS_RGPS_ANUAIS[ano];
  if (typeof teto !== "number" || !Number.isFinite(teto) || teto <= 0) {
    throw new CompetenciaForaDaTabelaError(limpa, ano);
  }
  return teto;
}

export function apurarRestituicaoTetoPorDocumentos(
  item: ItemDocumentalTeto,
  opcoes: OpcoesApuracaoTeto
): ApuracaoRestituicaoTetoResultado {
  const competencia = String(item.competencia || "").trim();
  if (!/^(0[1-9]|1[0-2])\/\d{4}$/.test(competencia)) {
    throw new CompetenciaForaDaTabelaError(competencia, null);
  }

  // A competência precisa estar na tabela oficial mesmo quando o documento traz o teto (ex.: "03/2019" lança erro).
  const tetoTabelaBrl = obterTetoRgpsPorCompetencia(competencia);
  const tetoDocumento = Number(item.tetoVigenciaBrl ?? 0);
  const usaTetoDocumento =
    Number.isFinite(tetoDocumento) && tetoDocumento > 0;
  const tetoAplicadoBrl = usaTetoDocumento ? tetoDocumento : tetoTabelaBrl;

  const somaBasesBrl = Number(item.somaBasesBrl ?? 0);
  const excedenteBrl = Math.max(0, round2(somaBasesBrl - tetoAplicadoBrl));
  const aliquotaAplicadaPct = Number(item.aliquotaPct ?? 0);
  const selicAplicadaPct = Number(item.selicAcumuladaPct ?? 0);
  const valorPrincipalBrl = round2(excedenteBrl * (aliquotaAplicadaPct / 100));
  const valorAtualizadoSelicBrl = round2(
    valorPrincipalBrl * (1 + selicAplicadaPct / 100)
  );

  const [mes, ano] = competencia.split("/").map(Number);
  const dataReferencia = new Date(opcoes.dataReferenciaIso);
  const limiteCincoAnos = new Date(dataReferencia);
  limiteCincoAnos.setFullYear(limiteCincoAnos.getFullYear() - 5);
  const dataCompetencia = new Date(ano, mes - 1, 1);
  const foraPrazoCincoAnos = dataCompetencia < limiteCincoAnos;

  const itemMemoria: ItemMemoriaCalculo = {
    competencia,
    tetoBrl: tetoAplicadoBrl,
    somaBasesBrl,
    excedenteBrl,
    valorBrl: valorAtualizadoSelicBrl,
  };

  return {
    competencia,
    tetoAplicadoBrl,
    baseExcedenteBrl: excedenteBrl,
    valorPrincipalBrl,
    valorAtualizadoSelicBrl,
    foraPrazoCincoAnos,
    origemTeto: usaTetoDocumento ? "documento" : "tabela_oficial",
    memoriaCalculo: {
      versaoTabelaTeto: `Tabela oficial do RGPS da competência ${competencia} (tetos anuais; ${TABELA_TETO_VERSAO} para 2026)`,
      apuradoEm: new Date().toISOString(),
      documentoOrigem: opcoes.documentoOrigem,
      paginaOrigem: opcoes.paginaOrigem,
      aliquotaAplicadaPct,
      selicAplicadaPct,
      itens: [itemMemoria],
    },
  };
}

export function gerarChaveIdempotencia(): string {
  if (typeof globalThis.crypto?.randomUUID === "function") {
    return globalThis.crypto.randomUUID();
  }
  return `idem_${Date.now()}_${Math.random().toString(36).slice(2, 12)}`;
}

export function resolverPerfilInicial(
  perfilSalvo?: PerfilAposentei | null
): PerfilAposentei {
  if (
    perfilSalvo === "consumidor" ||
    perfilSalvo === "escritorio_advogado" ||
    perfilSalvo === "contador" ||
    perfilSalvo === "empresa"
  ) {
    return perfilSalvo;
  }
  const alias: Record<string, PerfilAposentei> = { escritorio: "escritorio_advogado", membro: "escritorio_advogado", contabil: "contador" };  // nomes do espaço
  return alias[String(perfilSalvo || "")] || "escritorio_advogado";  // dez/2026: consumidor saiu da apresentação
}

export async function carregarHistoricoUso(): Promise<
  Partial<HistoricoUsoServicos>
> {
  try {
    const raw = await AsyncStorage.getItem(CHAVE_HISTORICO_USO_STORAGE);
    if (!raw) return {};
    const parsed = JSON.parse(raw);
    return parsed && typeof parsed === "object"
      ? (parsed as Partial<HistoricoUsoServicos>)
      : {};
  } catch {
    return {};
  }
}

export async function salvarHistoricoUso(
  historico: Partial<HistoricoUsoServicos>
): Promise<void> {
  try {
    await AsyncStorage.setItem(
      CHAVE_HISTORICO_USO_STORAGE,
      JSON.stringify(historico)
    );
  } catch {
    // Ignora indisponibilidade de storage
  }
}

export function obterCamposEfetivosServico(
  servico: ServicoAposenteiItem,
  finalidade: FinalidadeAcaoServico,
  acaoFiscal: AcaoEmissaoFiscal = "emissao"
): CampoInicioServico[] {
  if (servico.suportaEmissaoFiscal) {
    if (acaoFiscal === "emissao") return servico.camposInicio;
    return [
      ...servico.camposInicio,
      {
        key: "documento_referencia_fiscal",
        label:
          acaoFiscal === "retificacao"
            ? "Número ou chave do documento a retificar"
            : "Número ou chave do documento a cancelar",
        placeholder: "Ex.: número da NF, guia ou comprovante",
        tipo: "texto",
      },
      {
        key: "motivo_acao_fiscal",
        label:
          acaoFiscal === "retificacao"
            ? "Ajuste a retificar"
            : "Motivo do cancelamento",
        placeholder:
          acaoFiscal === "retificacao"
            ? "Ex.: competência, valor ou dado"
            : "Ex.: cancelamento ou substituição",
        tipo: "texto",
      },
    ];
  }

  if (!servico.suportaFinalidadesAcao) return servico.camposInicio;
  const cfg = obterConfigFinalidadeAcao(finalidade);
  return [...servico.camposInicio, ...cfg.camposExtras];
}

export function obterChecklistEfetivoServico(
  servico: ServicoAposenteiItem,
  finalidade: FinalidadeAcaoServico
): string[] {
  if (!servico.suportaFinalidadesAcao) return servico.checklistFim;
  return obterConfigFinalidadeAcao(finalidade).checklistFinal;
}

const ORDEM_ETAPA: Record<EtapaTrilha, number> = {
  inicio: 1,
  meio: 2,
  fim: 3,
};

export function maiorEtapaTrilha(a: EtapaTrilha, b: EtapaTrilha): EtapaTrilha {
  return ORDEM_ETAPA[a] >= ORDEM_ETAPA[b] ? a : b;
}

export function ehPerfilEscritorio(perfil: PerfilAposentei): boolean {
  return perfil !== "consumidor";
}

export function caminhoParaSuperficie(
  rotaApp: Href,
  rotaWeb: Href,
  isWeb: boolean
): Href {
  return isWeb ? rotaWeb : rotaApp;
}

export function resolverCodigoBackendServico(
  item: ServicoAposenteiItem
): string {
  return item.slugBackend || item.slug;
}

export function buscarServicoPorSlug(
  slug?: string
): ServicoAposenteiItem | undefined {
  if (!slug) return undefined;
  return CATALOGO_SERVICOS_APOSENTEI.find(
    (item) => item.slug === slug || item.slugBackend === slug
  );
}

export function listarServicosParaPerfil(
  perfil: PerfilAposentei,
  busca = "",
  apenasDoPerfil = true
): ServicoAposenteiItem[] {
  const termo = busca.trim().toLowerCase();
  const compat = (x: ServicoAposenteiItem) => x.perfisAtendidos.includes(perfil);
  // todos os serviços, sem repetir o mesmo nome; os compatíveis com o perfil vêm primeiro em cada área
  const unicos = new Map<string, ServicoAposenteiItem>();
  for (const x of CATALOGO_SERVICOS_APOSENTEI) {
    const k = x.nome.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().trim();
    const ja = unicos.get(k);
    if (!ja || (!compat(ja) && compat(x))) unicos.set(k, x);
  }
  const base = apenasDoPerfil
    ? CATALOGO_SERVICOS_APOSENTEI.filter(compat)
    : [...unicos.values()].sort((a, b) => Number(compat(b)) - Number(compat(a)));
  if (!termo) return base;
  return base.filter(
    (s) =>
      s.nome.toLowerCase().includes(termo) ||
      s.resumoDemanda.toLowerCase().includes(termo) ||
      s.caminho.some((c) => c.toLowerCase().includes(termo))
  );
}

export function montarAtalhosFrequentes(
  perfil: PerfilAposentei,
  historicoUso: Partial<HistoricoUsoServicos> = {},
  isWeb = Platform.OS === "web",
  limite = 4
): { slug: string; nome: string; rota: Href; usos: number }[] {
  const mapaPerfil = historicoUso[perfil] || {};
  const basePerfil = listarServicosParaPerfil(perfil, "", true);
  const ordenados = [...basePerfil].sort((a, b) => {
    const infoA = mapaPerfil[a.slug];
    const infoB = mapaPerfil[b.slug];
    const usosA = infoA?.usos || 0;
    const usosB = infoB?.usos || 0;
    if (usosB !== usosA) return usosB - usosA;
    const tempoA = infoA?.ultimoAcesso ? Date.parse(infoA.ultimoAcesso) : 0;
    const tempoB = infoB?.ultimoAcesso ? Date.parse(infoB.ultimoAcesso) : 0;
    return tempoB - tempoA;
  });
  return ordenados.slice(0, limite).map((s) => ({
    slug: s.slug,
    nome: s.nome,
    rota: caminhoParaSuperficie(s.rotaApp, s.rotaWeb, isWeb),
    usos: mapaPerfil[s.slug]?.usos || 0,
  }));
}

export function agruparServicosPorFinalidade(servicos: ServicoAposenteiItem[]) {
  return GRUPOS_FINALIDADE.map((grupo) => ({
    grupo,
    itens: servicos.filter((s) => s.grupo === grupo.id),
  })).filter((bloco) => bloco.itens.length > 0);
}

export function avaliarEstadoTrilha(params: {
  servico: ServicoAposenteiItem;
  finalidadeAcao?: FinalidadeAcaoServico;
  acaoFiscal?: AcaoEmissaoFiscal;
  etapaAtiva: EtapaTrilha;
  etapaMaxima: EtapaTrilha;
  valores: Record<string, string>;
  checklistMarcado: Record<string, boolean>;
  pendenciaCriticaParecer?: boolean;
  erroApuracaoBloqueante?: boolean;
}) {
  const {
    servico,
    finalidadeAcao = "pedido",
    acaoFiscal = "emissao",
    etapaAtiva,
    etapaMaxima,
    valores,
    checklistMarcado,
    pendenciaCriticaParecer,
    erroApuracaoBloqueante = false,
  } = params;

  const camposObrigatoriosLista = obterCamposEfetivosServico(
    servico,
    finalidadeAcao,
    acaoFiscal
  );
  const checklistLista = obterChecklistEfetivoServico(servico, finalidadeAcao);

  const totalObrigatorios = camposObrigatoriosLista.length;
  const obrigatoriosPreenchidos = camposObrigatoriosLista.filter(
    (c) => !campoPendente(String(valores[c.key] || ""))
  ).length;
  const camposPendentes = camposObrigatoriosLista.filter(
    (c) => campoPendente(String(valores[c.key] || ""))
  );

  const totalFim = checklistLista.length;
  const itensFimConferidos = checklistLista.filter((textoItem) =>
    Boolean(checklistMarcado[textoItem])
  ).length;

  const alcancouMeioOuFim =
    ORDEM_ETAPA[maiorEtapaTrilha(etapaAtiva, etapaMaxima)] >= ORDEM_ETAPA.meio
      ? 1
      : 0;

  const totalPassos = totalObrigatorios + 1 + totalFim;
  const passosConcluidos =
    obrigatoriosPreenchidos + alcancouMeioOuFim + itensFimConferidos;
  const percentual =
    totalPassos > 0 ? Math.round((passosConcluidos / totalPassos) * 100) : 0;

  const bloqueadoParecer = Boolean(
    servico.travaApenasParecerCritico && pendenciaCriticaParecer
  );

  const consentimentoPendente =
    Boolean(servico.exigeConsentimentoDadosSensiveis) &&
    String(valores.consentimento_dados_sensiveis || "").trim().length === 0;

  const podeConcluir =
    camposPendentes.length === 0 &&
    itensFimConferidos === totalFim &&
    !bloqueadoParecer &&
    !consentimentoPendente &&
    !erroApuracaoBloqueante;

  return {
    percentual,
    obrigatoriosPreenchidos,
    totalObrigatorios,
    camposPendentes,
    itensFimConferidos,
    totalFim,
    bloqueadoParecer,
    consentimentoPendente,
    podeConcluir,
    servicoAtual: servico,
  };
}

function validarConsumoLote(raw: unknown): ConsumoLoteResposta {
  if (!raw || typeof raw !== "object") {
    throw new Error("resposta_lote_invalida");
  }
  const r = raw as Record<string, unknown>;
  return {
    ok: r.ok !== false,
    slug: String(r.slug || ""),
    tipo: r.tipo === "operacional_fiscal" ? "operacional_fiscal" : "ia_leitura",
    credito_consumido: Number(r.credito_consumido || 0),
    saldo_creditos: Number(r.saldo_creditos || 0),
    lote_restante: Number(r.lote_restante || 0),
    idempotente: Boolean(r.idempotente),
  };
}

function validarTrilhaEstado(raw: unknown): TrilhaEstadoResposta {
  if (!raw || typeof raw !== "object") {
    throw new Error("resposta_trilha_invalida");
  }
  const r = raw as Record<string, unknown>;
  const etapa: EtapaTrilha =
    r.etapa_atual === "meio" || r.etapa_atual === "fim"
      ? r.etapa_atual
      : "inicio";
  const modo: ModoConducao =
    r.modo_conducao === "manual_com_documentos"
      ? "manual_com_documentos"
      : "automatizado";
  return {
    caso_id: String(r.caso_id || ""),
    codigo_servico: String(r.codigo_servico || ""),
    etapa_atual: etapa,
    modo_conducao: modo,
    dados_informados:
      r.dados_informados && typeof r.dados_informados === "object"
        ? (r.dados_informados as Record<string, unknown>)
        : {},
    checklist_conferidos: Array.isArray(r.checklist_conferidos)
      ? r.checklist_conferidos.filter((x): x is string => typeof x === "string")
      : undefined,
    rascunho_pronto: Boolean(r.rascunho_pronto),
    conferencia_concluida: Boolean(r.conferencia_concluida),
    concluido: Boolean(r.concluido),
  };
}

function validarResultadoProtocoloServidor(
  raw: unknown,
  finalidade: FinalidadeAcaoServico
): ResultadoProtocoloAcao {
  if (!raw || typeof raw !== "object") {
    throw new Error("resposta_protocolo_invalida");
  }
  const r = raw as Record<string, unknown>;
  const protocolo = String(r.protocolo_recibo || r.protocolo || "").trim();
  if (!protocolo) {
    throw new Error("protocolo_ausente_no_servidor");
  }
  const statusAtual =
    String(r.status_atual || r.status || "").trim() || "Registrado";
  const historicoBruto = Array.isArray(r.historico_atualizacoes)
    ? r.historico_atualizacoes
    : [];

  const historico: AtualizacaoProtocoloItem[] = historicoBruto.map((item) => {
    const obj =
      item && typeof item === "object" ? (item as Record<string, unknown>) : {};
    return {
      dataHora: String(obj.dataHora || obj.data_hora || ""),
      status: String(obj.status || statusAtual),
      descricao: String(obj.descricao || ""),
    };
  });

  return {
    ok: r.ok !== false,
    finalidade,
    protocolo_recibo: protocolo,
    status_atual: statusAtual,
    historico_atualizacoes: historico,
  };
}

export async function lerDocumentoFundo(
  caminho: string,
  timeoutMs: number = TIMEOUT_LEITURA_DOCUMENTO_MS
): Promise<DocumentoLido> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    return await api<DocumentoLido>(caminho, { signal: controller.signal });
  } catch (erro) {
    if (controller.signal.aborted) {
      throw new Error(
        "Tempo esgotado ao ler o documento. Verifique a conexão e reenvie o arquivo."
      );
    }
    throw erro;
  } finally {
    clearTimeout(timer);
  }
}

export const aposenteiApiUnificada = {
  painelCreditos: () => api<PainelCreditosResposta>("/creditos/painel"),

  protocolarAcaoServico: async (
    caso_id: string,
    codigo_servico: string,
    payload: {
      finalidade: FinalidadeAcaoServico;
      dados_informados: Record<string, string>;
      modo_conducao: ModoConducao;
      idempotency_key: string;
    }
  ): Promise<ResultadoProtocoloAcao> => {
    const res = await api<unknown>(
      `/casos/${encodeURIComponent(caso_id)}/servicos/${encodeURIComponent(
        codigo_servico
      )}/acoes`,
      {
        method: "POST",
        headers: { "X-Idempotency-Key": payload.idempotency_key },
        body: JSON.stringify(payload),
      }
    );
    return validarResultadoProtocoloServidor(res, payload.finalidade);
  },

  consultarStatusAcaoServico: async (
    caso_id: string,
    codigo_servico: string,
    protocolo_recibo: string,
    finalidade: FinalidadeAcaoServico
  ): Promise<ResultadoProtocoloAcao> => {
    const res = await api<unknown>(
      `/casos/${encodeURIComponent(caso_id)}/servicos/${encodeURIComponent(
        codigo_servico
      )}/acoes/status?protocolo=${encodeURIComponent(protocolo_recibo)}`
    );
    return validarResultadoProtocoloServidor(res, finalidade);
  },

  lerDocumentoFundo: (
    doc_id: string,
    idempotency_key: string,
    timeoutMs: number = TIMEOUT_LEITURA_DOCUMENTO_MS
  ) => {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), timeoutMs);
    return api<{ status: string }>(
      `/documents/${encodeURIComponent(doc_id)}/analyze-fundo`,
      {
        method: "POST",
        signal: controller.signal,
        headers: { "X-Idempotency-Key": idempotency_key },
        body: JSON.stringify({ idempotency_key }),
      }
    ).catch((erro) => {
      if (controller.signal.aborted) {
        throw new Error(
          "Tempo esgotado ao ler o documento. Verifique a conexão e reenvie o arquivo."
        );
      }
      throw erro;
    }).finally(() => {
      clearTimeout(timer);
    });
  },

  consumirLote: async (
    slug: string,
    tipo: TipoLoteConsumo,
    idempotency_key: string
  ): Promise<ConsumoLoteResposta> => {
    const res = await api<unknown>(
      `/operacoes/${encodeURIComponent(slug)}/consumir-lote`,
      {
        method: "POST",
        headers: { "X-Idempotency-Key": idempotency_key },
        body: JSON.stringify({ tipo, idempotency_key }),
      }
    );
    return validarConsumoLote(res);
  },

  obterTrilha: async (
    caso_id: string,
    codigo_servico: string
  ): Promise<TrilhaEstadoResposta> => {
    const res = await api<unknown>(
      `/casos/${encodeURIComponent(caso_id)}/servicos/${encodeURIComponent(
        codigo_servico
      )}/trilha`
    );
    return validarTrilhaEstado(res);
  },

  avancarTrilha: async (
    caso_id: string,
    codigo_servico: string,
    payload: {
      dados_informados?: Record<string, unknown>;
      checklist_conferidos?: string[];
      modo_conducao?: ModoConducao;
      rascunho_pronto?: boolean;
      conferencia_concluida?: boolean;
      concluir?: boolean;
      idempotency_key: string;
    }
  ): Promise<TrilhaEstadoResposta> => {
    const res = await api<unknown>(
      `/casos/${encodeURIComponent(caso_id)}/servicos/${encodeURIComponent(
        codigo_servico
      )}/avancar`,
      {
        method: "POST",
        headers: { "X-Idempotency-Key": payload.idempotency_key },
        body: JSON.stringify(payload),
      }
    );
    return validarTrilhaEstado(res);
  },

  obterParecerHibrido: (caso_id: string) =>
    api<ParecerHibridoResposta>(
      `/casos/${encodeURIComponent(caso_id)}/parecer-hibrido`
    ),

  requisitarDownloadAutenticado: async (
    doc_id: string,
    bearerToken: string
  ): Promise<{
    ok: boolean;
    status: number;
    unauthorized: boolean;
    blob: Blob | null;
    url: string;
  }> => {
    const url = `${API_URL}/api/files/${encodeURIComponent(doc_id)}`;
    const res = await fetch(url, {
      method: "GET",
      headers: {
        Authorization: `Bearer ${bearerToken}`,
      },
    });
    if (res.status === 401) {
      return { ok: false, status: 401, unauthorized: true, blob: null, url };
    }
    if (!res.ok) {
      return {
        ok: false,
        status: res.status,
        unauthorized: false,
        blob: null,
        url,
      };
    }
    const blob = await res.blob();
    return { ok: true, status: res.status, unauthorized: false, blob, url };
  },
};

// ============================================================================
// 3. SUBCOMPONENTES REUTILIZÁVEIS
// ============================================================================

function MarcaAposenteiCompacta({ onIrSistema, rotulo }: { onIrSistema: () => void; rotulo: string }) {
  return (
    <View style={styles.faixaTopoWeb} testID="marca-aposentei-faixa">
      <View style={styles.marcaLinha}>
        <View style={styles.seloAmarelo}>
          <Text style={styles.seloTexto}>A</Text>
        </View>
        <Text style={styles.marcaNome}>
          APOSENT<Text style={styles.marcaEiAmarelo}>EI!</Text>
        </Text>
      </View>
      <Pressable
        testID="btn-entrar-sistema-amarelo"
        onPress={onIrSistema}
        style={styles.btnEntrarAmarelo}
        accessibilityRole="button"
        accessibilityLabel={rotulo}
      >
        <Text style={styles.btnEntrarAmareloTxt}>{rotulo}</Text>
      </Pressable>
    </View>
  );
}

/** Lâmpada do balão: toque para ver a orientação de como preencher. */
function Lampada({ id, texto, aberta, setAberta }: { id: string; texto?: string; aberta: boolean; setAberta: (v: boolean) => void }) {
  if (!texto) return null;
  return (
    <>
      <Pressable onPress={() => setAberta(!aberta)} hitSlop={8} accessibilityRole="button" accessibilityLabel="Ver orientação" accessibilityState={{ expanded: aberta }} testID={`trilha-ajuda-${id}`}
        style={{ minWidth: 44, minHeight: 44, alignItems: "center", justifyContent: "center" }}>
        <MaterialCommunityIcons name={aberta ? "lightbulb-on" : "lightbulb-on-outline"} size={22} color={colors.warning} />
      </Pressable>
    </>
  );
}

/** Balão de um campo: título, lâmpada e situação numa linha; a orientação abre logo abaixo. */
function BalaoCampo({ id, titulo, ajuda, pendente, children }: { id: string; titulo: string; ajuda?: string; pendente: boolean; children: React.ReactNode }) {
  const [aberta, setAberta] = useState(false);
  return (
    <View style={styles.balaoCampo} testID={`trilha-balao-${id}`}>
      <View style={styles.topoFlex}>
        <Text style={[styles.campoLabel, { flex: 1 }]}>{titulo}</Text>
        <Lampada id={id} texto={ajuda} aberta={aberta} setAberta={setAberta} />
        <Text style={[styles.statusCampo, !pendente && styles.statusCampoOk]}>{pendente ? "Pendente" : "Preenchido"}</Text>
      </View>
      {aberta && ajuda ? <Text style={[styles.leituraLinha, { backgroundColor: colors.warningContainer, padding: spacing.sm, borderRadius: radius.md, overflow: "hidden" }]} testID={`trilha-ajuda-${id}-texto`}>💡 {ajuda}</Text> : null}
      {children}
    </View>
  );
}

/** Documentos que o app lê para preencher sozinho (cada um com seu anexo). */
const DOCS_AUTO: { kind: string; nome: string; desc: string }[] = [
  { kind: "cnis", nome: "CNIS (extrato do Meu INSS)", desc: "Vínculos, períodos e salários de contribuição" },
  { kind: "ctps", nome: "Carteira de trabalho (CTPS)", desc: "Vínculos que não aparecem no CNIS" },
  { kind: "ppp", nome: "PPP", desc: "Agentes nocivos e períodos de atividade especial" },
  { kind: "carta_inss", nome: "Carta de concessão ou extrato do benefício", desc: "Número e valor do benefício" },
  { kind: "rg", nome: "Documento pessoal (RG ou CNH)", desc: "Nome, data de nascimento e sexo" },
];

/** Autopreenchimento recolhido: ao abrir, lista os documentos que podem ser lidos, um anexo por documento. */
function AutoPreenchimento({ casoId, principal, documento, onLido, preenchidos, erro }: { casoId: string; principal: string; documento: string; onLido: () => void; preenchidos: string[]; erro?: string }) {
  const [aberto, setAberto] = useState(false);
  const [enviados, setEnviados] = useState<Record<string, boolean>>({});
  const docs = [...DOCS_AUTO].sort((a, b) => Number(b.kind === principal) - Number(a.kind === principal));
  return (
    <View style={styles.leituraCaixa} testID="trilha-autopreenchimento">
      <Pressable onPress={() => setAberto(!aberto)} style={[styles.topoFlex, { minHeight: 44 }]} accessibilityRole="button" accessibilityState={{ expanded: aberto }} aria-expanded={aberto} testID="trilha-autopreenchimento-abrir">
        <MaterialCommunityIcons name="file-document-multiple-outline" size={22} color={colors.brandPrimary} />
        <View style={{ flex: 1 }}>
          <Text style={styles.leituraTitulo}>Autopreenchimento por documentos</Text>
          <Text style={styles.leituraLinha}>{aberto ? "Anexe um documento por vez; o app lê e preenche os balões para você conferir." : "Toque para anexar documentos e preencher os balões sozinho."}</Text>
        </View>
        <MaterialCommunityIcons name={aberto ? "chevron-up" : "chevron-down"} size={24} color={colors.onSurface} />
      </Pressable>
      {aberto ? docs.map((d) => (
        <View key={d.kind} style={styles.autoDoc} testID={`trilha-auto-${d.kind}`}>
          <View style={[styles.topoFlex, { gap: spacing.xs }]}>
            <MaterialCommunityIcons name={enviados[d.kind] ? "check-circle" : "circle-outline"} size={20} color={enviados[d.kind] ? colors.success : colors.muted} />
            <View style={{ flex: 1 }}>
              <Text style={styles.campoLabel}>{d.nome}{d.kind === principal ? " · essencial" : ""}</Text>
              <Text style={styles.leituraLinha}>{d.desc}</Text>
              <DocLampada kind={d.kind} nome={d.nome} testID={`trilha-lampada-${d.kind}`} />
            </View>
          </View>
          <EnviarDoc kind={d.kind} caso={casoId} onSent={() => { setEnviados((x) => ({ ...x, [d.kind]: true })); onLido(); }} testID={`trilha-anexar-${d.kind}`} />
        </View>
      )) : null}
      {aberto ? (
        <Pressable onPress={onLido} style={styles.toggleCritico} testID="trilha-preencher-docs" accessibilityRole="button">
          <Text style={styles.toggleCriticoTxt}>Preencher com os documentos já enviados</Text>
        </Pressable>
      ) : null}
      {preenchidos.length ? <Text style={styles.leituraLinha} testID="trilha-preenchidos">Preenchido pelo documento, confira: {preenchidos.join("; ")}.</Text> : null}
      {erro ? <Text style={styles.leituraLinha}>{erro}</Text> : null}
    </View>
  );
}

export type VistaExtra = "periodos" | "salarios" | "painel" | "planejamento";
type EtapaDef = { id: EtapaTrilha | VistaExtra; rotulo: string };
const nomeCurto = (n: string) => { const t = n.split(/ — | - |: |\(/)[0].trim(); return t.length > 34 ? `${t.slice(0, 32).trim()}…` : t; };
/** Etapas com nome do que se faz em cada uma: Início, os passos do caso (Tempo, Salários, Dados complementares ou Dados da empresa, Resumo) e, por último, o serviço contratado. */
function etapasDoServico(servico: ServicoAposenteiItem, perfil: PerfilAposentei): EtapaDef[] {
  const prev = perfil === "consumidor" || perfil === "escritorio_advogado";
  return [
    { id: "inicio", rotulo: "Início" },
    ...(prev ? [{ id: "periodos", rotulo: "Tempo" }, { id: "salarios", rotulo: "Salários" }] as EtapaDef[] : []),
    { id: "meio", rotulo: prev ? "Dados complementares" : "Dados da empresa" },
    ...(prev ? [{ id: "painel", rotulo: "Resumo do caso" }] as EtapaDef[] : []),
    { id: "fim", rotulo: nomeCurto(servico.nome) },
  ];
}
const ORDEM_BASE: Record<string, number> = { inicio: 0, meio: 1, fim: 2 };

/** Etapas da trilha (nomes do que se faz em cada uma), tocáveis. Antes: Painel do caso e Planejamento. Toque em qualquer uma para ir até ela. */
function AbasEtapa({ etapas, etapaAtiva, vista, onIr }: { etapas: EtapaDef[]; etapaAtiva: EtapaTrilha; vista: VistaExtra | null; onIr: (id: EtapaTrilha | VistaExtra) => void }) {
  const ETAPAS_TODAS = etapas;
  const atualId = vista || etapaAtiva;
  const atual = Math.max(ETAPAS_TODAS.findIndex((e) => e.id === atualId), 0);
  return (
    <View style={styles.etapasBloco} testID="etapas-indicador" accessibilityLabel={`Etapa ${atual + 1} de ${ETAPAS_TODAS.length}: ${ETAPAS_TODAS[atual].rotulo}`}>
      <Text style={styles.etapasRotulo}>Sequência do serviço · toque para ir</Text>
      <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={styles.etapasLinha}>
        {ETAPAS_TODAS.map((et, k) => {
          const ativa = k === atual;
          const feita = et.id in ORDEM_BASE && ORDEM_BASE[et.id] < ORDEM_BASE[etapaAtiva];  // ✓ só nas etapas do serviço já passadas
          return (
            <React.Fragment key={et.id}>
              {k > 0 ? <View style={[styles.etapaTraco, k <= atual && styles.etapaTracoOn]} /> : null}
              <Pressable onPress={() => onIr(et.id)} style={styles.etapaItem} accessibilityRole="tab" accessibilityState={{ selected: ativa }} aria-selected={ativa}
                accessibilityLabel={`${k + 1}. ${et.rotulo}`} testID={`etapa-${et.id}${ativa ? "-atual" : feita ? "-feita" : ""}`}>
                <View style={[styles.etapaBola, (feita || ativa) && styles.etapaBolaOn, ativa && styles.etapaBolaAtual]}>
                  <Text style={[styles.etapaBolaTxt, (feita || ativa) && styles.etapaBolaTxtOn]}>{feita ? "✓" : k + 1}</Text>
                </View>
                <Text style={[styles.etapaNome, ativa && styles.etapaNomeOn]} numberOfLines={2}>{et.rotulo}</Text>
              </Pressable>
            </React.Fragment>
          );
        })}
      </ScrollView>
    </View>
  );
}

/** Conteúdo das etapas 4 a 7 dentro da própria trilha, com Voltar e Avançar. */
function VistaEtapa({ etapas, casoId, vista, onIr }: { etapas: EtapaDef[]; casoId: string; vista: VistaExtra; onIr: (id: EtapaTrilha | VistaExtra) => void }) {
  const ETAPAS_TODAS = etapas;
  const router = useRouter();
  const k = ETAPAS_TODAS.findIndex((e) => e.id === vista);
  const ant = ETAPAS_TODAS[k - 1];
  const prox = ETAPAS_TODAS[k + 1];
  const rotaParaVista: Record<string, VistaExtra> = { "/periodos": "periodos", "/salarios": "salarios", "/planejamento": "planejamento", "/painel-caso": "painel" };
  return (
    <View style={{ gap: spacing.md }} testID={`trilha-vista-${vista}`}>
      <Text style={styles.tituloSecao}>{k + 1}. {ETAPAS_TODAS[k].rotulo}</Text>
      {vista === "periodos" ? <PeriodosContribuicao casoId={casoId} /> : null}
      {vista === "salarios" ? <SalariosContribuicao casoId={casoId} /> : null}
      {vista === "painel" ? <PainelCasoConteudo casoId={casoId} aoIr={(r) => (rotaParaVista[r] && etapas.some((e) => e.id === rotaParaVista[r]) ? onIr(rotaParaVista[r]) : router.push({ pathname: r, params: { caso: casoId } } as never))} /> : null}
      {vista === "planejamento" ? <PlanejamentoPrevidenciario casoId={casoId} aoIrTempo={() => onIr("periodos")} /> : null}
      <View style={{ flexDirection: "row", gap: spacing.sm }}>
        <Pressable testID="etapa-vista-voltar" onPress={() => onIr(ant.id)} style={[styles.etapaVoltar, { flex: 1 }]} accessibilityRole="button" accessibilityLabel="Voltar">
          <Text style={styles.etapaVoltarTxt}>← Voltar para {ant.rotulo}</Text>
        </Pressable>
        {prox ? (
          <Pressable testID="etapa-vista-avancar" onPress={() => onIr(prox.id)} style={[styles.btnPrimario, { flex: 1 }]} accessibilityRole="button" accessibilityLabel="Avançar">
            <Text style={styles.btnPrimarioTxt}>Avançar</Text>
          </Pressable>
        ) : null}
      </View>
    </View>
  );
}

function SeletorModoConducao({
  modoConducao,
  onSelecionarModo,
}: {
  modoConducao: ModoConducao;
  onSelecionarModo: (modo: ModoConducao) => void;
}) {
  return (
    <View style={styles.modoBox}>
      <Text style={styles.labelSecundario}>Como conduzir este serviço?</Text>
      <View style={styles.ritmoLinha}>
        <Pressable
          testID="modo-automatizado"
          onPress={() => onSelecionarModo("automatizado")}
          style={[
            styles.ritmoBtn,
            modoConducao === "automatizado" && styles.ritmoBtnOn,
          ]}
          accessibilityRole="button"
          accessibilityLabel="Automatizado"
          accessibilityState={{ selected: modoConducao === "automatizado" }}
        >
          <Text
            style={[
              styles.ritmoTxt,
              modoConducao === "automatizado" && styles.ritmoTxtOn,
            ]}
          >
            Automatizado
          </Text>
        </Pressable>
        <Pressable
          testID="modo-manual-docs"
          onPress={() => onSelecionarModo("manual_com_documentos")}
          style={[
            styles.ritmoBtn,
            modoConducao === "manual_com_documentos" && styles.ritmoBtnOn,
          ]}
          accessibilityRole="button"
          accessibilityLabel="Manual mais leitura de documentos"
          accessibilityState={{
            selected: modoConducao === "manual_com_documentos",
          }}
        >
          <Text
            style={[
              styles.ritmoTxt,
              modoConducao === "manual_com_documentos" && styles.ritmoTxtOn,
            ]}
          >
            Manual + Leitura de Documentos
          </Text>
        </Pressable>
      </View>
    </View>
  );
}

function SeletorAcaoFiscal({
  acaoAtiva,
  onSelecionarAcao,
}: {
  acaoAtiva: AcaoEmissaoFiscal;
  onSelecionarAcao: (acao: AcaoEmissaoFiscal) => void;
}) {
  const atual =
    ACOES_EMISSAO_FISCAL_OPCOES.find((a) => a.id === acaoAtiva) ||
    ACOES_EMISSAO_FISCAL_OPCOES[0];

  return (
    <View style={styles.finalidadeBox} testID="seletor-acao-fiscal">
      <Text style={styles.labelSecundario}>Operação fiscal do documento:</Text>
      <View style={styles.finalidadeGrid}>
        {ACOES_EMISSAO_FISCAL_OPCOES.map((item) => {
          const ativa = item.id === acaoAtiva;
          return (
            <Pressable
              key={item.id}
              onPress={() => onSelecionarAcao(item.id)}
              style={[styles.finalidadeChip, ativa && styles.finalidadeChipOn]}
              accessibilityRole="button"
              accessibilityLabel={item.rotulo}
              accessibilityState={{ selected: ativa }}
            >
              <Text
                style={[styles.finalidadeTxt, ativa && styles.finalidadeTxtOn]}
              >
                {item.rotulo}
              </Text>
            </Pressable>
          );
        })}
      </View>
      <Text style={styles.finalidadeResumo}>{atual.resumo}</Text>
    </View>
  );
}

function SeletorFinalidadeAcao({
  finalidadeAtiva,
  onSelecionarFinalidade,
}: {
  finalidadeAtiva: FinalidadeAcaoServico;
  onSelecionarFinalidade: (fin: FinalidadeAcaoServico) => void;
}) {
  const cfg = obterConfigFinalidadeAcao(finalidadeAtiva);
  return (
    <View style={styles.finalidadeBox} testID="seletor-finalidade-acao">
      <Text style={styles.labelSecundario}>Qual é a ação deste caso?</Text>
      <View style={styles.finalidadeGrid}>
        {FINALIDADES_ACAO_OPCOES.map((item) => {
          const ativa = item.id === finalidadeAtiva;
          return (
            <Pressable
              key={item.id}
              testID={`finalidade-btn-${item.id}`}
              onPress={() => onSelecionarFinalidade(item.id)}
              style={[styles.finalidadeChip, ativa && styles.finalidadeChipOn]}
              accessibilityRole="button"
              accessibilityLabel={item.rotulo}
              accessibilityState={{ selected: ativa }}
            >
              <Text
                style={[styles.finalidadeTxt, ativa && styles.finalidadeTxtOn]}
              >
                {item.rotulo}
              </Text>
            </Pressable>
          );
        })}
      </View>
      <Text style={styles.finalidadeResumo}>{cfg.resumo}</Text>
    </View>
  );
}

/** Mesmo critério no balão, no contador e no Avançar: vazio, "Sim" sem a data do laudo ou "Outro" sem texto ainda é pendente. */
export const campoPendente = (v: string) => { const t = v.trim(); return !t || t === "Sim" || /^Outro:?$/.test(t); };

/** Orientação de apoio de cada balão (lâmpada). Sem texto próprio, usa o exemplo do campo. */
const AJUDA_CAMPO: Record<string, string> = {
  sexo: "Toque na opção que consta nos documentos pessoais. Ela define a idade mínima e o tempo exigido em cada regra.",
  data_nascimento: "Digite a data como está no RG ou na certidão (dia/mês/ano). Ela define quando a idade mínima é atingida.",
  deficiencia_laudo: "Responda se há deficiência reconhecida. Se sim, informe a data do primeiro laudo médico, que marca o início do tempo com deficiência.",
  base_cnis: "Anexe o CNIS no autopreenchimento ou escreva o vínculo principal (empresa e período).",
  agente_risco: "Escreva o agente nocivo que aparece no PPP, como ruído, calor ou produto químico.",
  periodos_ppp: "Informe o início e o fim do período trabalhado com o agente nocivo, como no PPP.",
  competencia_teto: "Informe o mês e o ano da contribuição a conferir (MM/AAAA). Só vale dos últimos 5 anos.",
  soma_bases_teto: "Some os salários de todos os vínculos do mesmo mês, como aparecem nos holerites ou no CNIS.",
  carta_beneficio: "Informe o número do benefício (NB) que está na carta de concessão ou no extrato.",
  contribuinte_emissao: "Digite o CPF ou CNPJ de quem vai pagar ou emitir.",
  identificador_fiscal: "Digite o CPF ou CNPJ de quem vai pagar ou emitir.",
  competencia_emissao: "Informe o mês e o ano de referência (MM/AAAA).",
  competencia: "Informe o mês e o ano de referência (MM/AAAA).",
  numero_protocolo: "Copie o número do protocolo do Meu INSS ou do órgão.",
};
/** Balões que se preenchem só tocando numa opção. */
const OPCOES_CAMPO: Record<string, string[]> = {
  tipo_emissao_fiscal: ["Nota fiscal", "Guia de recolhimento", "Comprovante fiscal"],
  tipo_guia_comprovante: ["Guia (GPS/DARF)", "Comprovante de pagamento", "Recibo"],
  tipo_solicitacao: ["Declaração", "Comprovante", "Certidão"],
  motivo_retificacao: ["Data do laudo", "Vínculo", "Salário", "Dado pessoal", "Outro"],
  motivo_cancelamento: ["Pedido em duplicidade", "Erro no registro", "Desistência", "Outro"],
  ponto_revisao: ["Valor do benefício", "Tempo de contribuição", "Data de início", "Outro"],
  assunto_caso: ["Recurso", "Perícia", "Parecer", "Revisão", "Outro"],
};

function CampoInicioDinamico({
  campo,
  valor,
  onChangeValor,
}: {
  campo: CampoInicioServico;
  valor: string;
  onChangeValor: (val: string) => void;
}) {
  const [temDeficiencia, setTemDeficiencia] = useState<RespostaSimNao | "">("");  // nada marcado até a pessoa tocar
  const [dataLaudo, setDataLaudo] = useState<string>("");

  useEffect(() => {
    if (campo.tipo !== "deficiencia_primeiro_laudo") return;
    if (!valor) return;
    if (valor.startsWith("Não")) {
      setTemDeficiencia("Não");
    } else if (valor.startsWith("Sim")) {
      setTemDeficiencia("Sim");
      const partes = valor.split("—");
      if (partes[1]) setDataLaudo(partes[1].trim());
    }
  }, [campo.tipo, valor]);

  if (campo.tipo === "sexo_botoes") {
    const opcoes: SexoOpcao[] = ["Masculino", "Feminino"];
    return (
      <View style={styles.ritmoLinha}>
        {opcoes.map((op) => {
          const selecionado = valor === op;
          return (
            <Pressable
              key={op}
              onPress={() => onChangeValor(op)}
              style={[styles.ritmoBtn, selecionado && styles.ritmoBtnOn]}
              accessibilityRole="button"
              accessibilityLabel={op}
              accessibilityState={{ selected: selecionado }}
              testID={`trilha-campo-${campo.key}-${op}`}
            >
              <Text style={[styles.ritmoTxt, selecionado && styles.ritmoTxtOn]}>
                {op}
              </Text>
            </Pressable>
          );
        })}
      </View>
    );
  }

  if (campo.tipo === "deficiencia_primeiro_laudo") {
    const escolherSimNao = (resp: RespostaSimNao) => {
      setTemDeficiencia(resp);
      if (resp === "Não") {
        setDataLaudo("");
        onChangeValor("Não");
      } else {
        onChangeValor(dataLaudo.trim() ? `Sim — ${dataLaudo.trim()}` : "Sim");
      }
    };

    const alterarDataLaudo = (txt: string) => {
      setDataLaudo(txt);
      onChangeValor(txt.trim() ? `Sim — ${txt.trim()}` : "Sim");
    };

    return (
      <View style={{ gap: 8 }}>
        <View style={styles.ritmoLinha}>
          {(["Sim", "Não"] as RespostaSimNao[]).map((resp) => {
            const ativo = temDeficiencia === resp;
            return (
              <Pressable
                key={resp}
                onPress={() => escolherSimNao(resp)}
                style={[styles.ritmoBtn, ativo && styles.ritmoBtnOn]}
                accessibilityRole="button"
                accessibilityLabel={`Deficiência ${resp}`}
                accessibilityState={{ selected: ativo }}
                testID={`trilha-campo-${campo.key}-${resp}`}
              >
                <Text style={[styles.ritmoTxt, ativo && styles.ritmoTxtOn]}>
                  {resp}
                </Text>
              </Pressable>
            );
          })}
        </View>
        {temDeficiencia === "Sim" && <Text style={styles.campoLabel}>Data do primeiro laudo</Text>}
        {temDeficiencia === "Sim" && (
          <TextInput
            value={dataLaudo}
            onChangeText={alterarDataLaudo}
            placeholder={campo.placeholder}
            placeholderTextColor={colors.muted}
            style={[
              styles.input,
              dataLaudo.trim().length === 0 && styles.inputPendente,
            ]}
            accessibilityLabel="Data do primeiro laudo da deficiência"
            testID={`trilha-campo-${campo.key}-data`}
          />
        )}
      </View>
    );
  }

  const opcoes = OPCOES_CAMPO[campo.key];
  if (opcoes) {
    const outro = opcoes.includes("Outro") && !!valor && !opcoes.slice(0, -1).includes(valor);
    return (
      <View style={{ gap: 8 }}>
        <View style={[styles.ritmoLinha, { flexWrap: "wrap" }]}>
          {opcoes.map((op) => {
            const on = op === "Outro" ? outro : valor === op;
            return (
              <Pressable key={op} onPress={() => onChangeValor(op === "Outro" ? "Outro: " : op)} style={[styles.ritmoBtn, { flexGrow: 1, flexBasis: 130 }, on && styles.ritmoBtnOn]}
                accessibilityRole="button" accessibilityState={{ selected: on }} accessibilityLabel={op} testID={`trilha-campo-${campo.key}-${op}`}>
                <Text style={[styles.ritmoTxt, on && styles.ritmoTxtOn]}>{op}</Text>
              </Pressable>
            );
          })}
        </View>
        {outro ? <TextInput value={valor.replace(/^Outro: ?/, "")} onChangeText={(t) => onChangeValor(`Outro: ${t}`)} placeholder="Escreva qual" placeholderTextColor={colors.muted}
          style={styles.input} accessibilityLabel={`${campo.label}: outro`} testID={`trilha-campo-${campo.key}-outro`} /> : null}
      </View>
    );
  }
  const pendente = valor.trim().length === 0;
  return (
    <TextInput
      value={valor}
      onChangeText={onChangeValor}
      placeholder={campo.placeholder}
      placeholderTextColor={colors.muted}
      keyboardType={campo.tipo === "numero_brl" ? "decimal-pad" : "default"}
      style={[styles.input, pendente && styles.inputPendente]}
      accessibilityLabel={campo.label}
      testID={`trilha-campo-${campo.key}`}
    />
  );
}


const PERFIL_LABEL: Record<PerfilAposentei, string> = {
  consumidor: "Consumidor",
  escritorio_advogado: "Escritório / Advogado",
  contador: "Contador",
  empresa: "Empresa",
};

function CartaoProgresso({
  caminho,
  percentual,
  ritmo,
  atalhosFrequentes,
  slugSelecionado,
  onSelecionarRitmo,
  onSelecionarAtalhoFrequente,
}: {
  caminho: string[];
  percentual: number;
  ritmo: RitmoUsuario;
  atalhosFrequentes: {
    slug: string;
    nome: string;
    rota: Href;
    usos: number;
  }[];
  slugSelecionado: string;
  onSelecionarRitmo: (ritmo: RitmoUsuario) => void;
  onSelecionarAtalhoFrequente: (at: {
    slug: string;
    nome: string;
    rota: Href;
  }) => void;
}) {
  const router = useRouter();
  const temUsoRegistrado = atalhosFrequentes.some((a) => a.usos > 0);

  return (
    <View style={styles.cardSutil}>
      <View style={styles.topoFlex}>
        <Text style={styles.caminhoTexto} testID="caminho-atual">
          {caminho.join("  ›  ")}
        </Text>
        <Text style={styles.pctBadge}>{percentual}%</Text>
      </View>
      <View
        style={styles.barraFundo}
        accessibilityRole="progressbar"
        accessibilityValue={{ min: 0, max: 100, now: percentual }}
      >
        <View style={[styles.barraFill, { width: `${percentual}%` }]} />
      </View>
      <View style={styles.ritmoLinha}>
        <Pressable
          testID="ritmo-novo"
          onPress={() => onSelecionarRitmo("novo")}
          style={[styles.ritmoBtn, ritmo === "novo" && styles.ritmoBtnOn]}
          accessibilityRole="button"
          accessibilityLabel="Estou começando"
          accessibilityState={{ selected: ritmo === "novo" }}
        >
          <Text style={[styles.ritmoTxt, ritmo === "novo" && styles.ritmoTxtOn]}>
            Estou começando
          </Text>
        </Pressable>
        <Pressable
          testID="ritmo-escritorio"
          onPress={() => router.push("/escritorio" as Href)}
          style={[styles.ritmoBtn, ritmo === "ativo" && styles.ritmoBtnOn]}
          accessibilityRole="button"
          accessibilityLabel="Ir ao Escritório"
          accessibilityState={{ selected: ritmo === "ativo" }}
        >
          <Text
            style={[styles.ritmoTxt, ritmo === "ativo" && styles.ritmoTxtOn]}
          >
            Ir ao Escritório
          </Text>
        </Pressable>
      </View>
      {ritmo === "ativo" && atalhosFrequentes.length > 0 && (
        <View style={styles.atalhosBox} testID="atalhos-diretos-ativos">
          <Text style={styles.labelSecundario}>
            {temUsoRegistrado
              ? "Mais usados no seu perfil:"
              : "Atalhos do seu perfil:"}
          </Text>
          <ScrollView horizontal showsHorizontalScrollIndicator={false}>
            <View style={styles.atalhosRow}>
              {atalhosFrequentes.map((at) => {
                const ativo = at.slug === slugSelecionado;
                return (
                  <Pressable
                    key={at.slug}
                    onPress={() => onSelecionarAtalhoFrequente(at)}
                    style={[styles.atalhoChip, ativo && styles.atalhoChipOn]}
                    accessibilityRole="button"
                    accessibilityLabel={at.nome}
                    accessibilityState={{ selected: ativo }}
                  >
                    <Text
                      style={[styles.atalhoTxt, ativo && styles.atalhoTxtOn]}
                    >
                      {at.nome}
                      {at.usos > 0 ? ` (${at.usos}x)` : ""}
                    </Text>
                  </Pressable>
                );
              })}
            </View>
          </ScrollView>
        </View>
      )}
    </View>
  );
}

function BlocosServicosPorFinalidade({
  perfil,
  busca,
  apenasDoPerfil,
  blocosAgrupados,
  slugSelecionado,
  isLayoutWeb,
  onSelecionarPerfil,
  onChangeBusca,
  onAlternarEscopo,
  onSelecionarServico,
  onAbrirRotaServico,
}: {
  perfil: PerfilAposentei;
  busca: string;
  apenasDoPerfil: boolean;
  blocosAgrupados: {
    grupo: GrupoFinalidadeConfig;
    itens: ServicoAposenteiItem[];
  }[];
  slugSelecionado: string;
  isLayoutWeb: boolean;
  onSelecionarPerfil: (p: PerfilAposentei) => void;
  onChangeBusca: (texto: string) => void;
  onAlternarEscopo: () => void;
  onSelecionarServico: (item: ServicoAposenteiItem) => void;
  onAbrirRotaServico: (item: ServicoAposenteiItem) => void;
}) {
  // famílias começam recolhidas (o título mostra o que há dentro)
  const [grupoAberto, setGrupoAberto] = useState<Record<string, boolean>>({});
  const routerCat = useRouter();
  const libCat = useLiberados(perfil !== "consumidor");
  const atalhos = atalhosDoPerfil(PERFIL_ESPACO[perfil], busca).filter((a) => !servicoOculto(libCat, a.slug));
  const extras = FAMILIAS_EXTRAS.map((f) => ({ f, itens: atalhos.filter((a) => a.familia === f.id) })).filter((x) => x.itens.length);
  const abrirAtalho = (a: Atalho) => {
    if (a.rota) routerCat.push({ pathname: a.rota, params: { caso: "meu-caso" } } as never);
    else if (perfil === "consumidor") routerCat.push({ pathname: "/servico/[slug]", params: { slug: a.slug } } as never);
    else routerCat.push({ pathname: "/previa/[slug]", params: { slug: a.slug, perfil: PERFIL_ESPACO[perfil] } } as never);  // fora do espaço: prévia com o próximo passo
  };

  const perfilAnteriorRef = useRef<PerfilAposentei>(perfil);
  useEffect(() => {
    if (perfilAnteriorRef.current === perfil) return;
    perfilAnteriorRef.current = perfil;
    setGrupoAberto({});
  }, [perfil]);

  const alternarGrupo = (id: GrupoFinalidadeId) => {
    setGrupoAberto((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <View style={styles.cardSutil} testID="blocos-servicos-finalidade">
      <View style={styles.topoFlex}>
        <Text style={styles.tituloSecao}>Serviços por área</Text>
        <Text style={styles.perfilAtivoBadge}>
          Perfil: {PERFIL_LABEL[perfil]}
        </Text>
      </View>

      <View style={styles.filtroLinha}>
        <TextInput
          testID="servicos-busca"
          value={busca}
          onChangeText={onChangeBusca}
          placeholder="Buscar assunto"
          placeholderTextColor={colors.muted}
          style={styles.buscaInput}
          accessibilityLabel="Buscar por assunto"
        />
      </View>

      <View style={styles.gruposStack}>
        {blocosAgrupados.map(({ grupo, itens }) => {
          const expandido =
            busca.trim().length > 0 ? true : Boolean(grupoAberto[grupo.id]);
          return (
            <View key={grupo.id} style={styles.grupoCaixa}>
              <Pressable
                onPress={() => alternarGrupo(grupo.id)}
                testID={`familia-${grupo.id}`}
                style={styles.grupoCabecalho}
                accessibilityRole="button"
                accessibilityLabel={grupo.titulo}
                accessibilityState={{ expanded: expandido }}
                aria-expanded={expandido}
              >
                <View style={{ flex: 1, gap: 2 }}>
                  <Text style={styles.grupoTitulo}>{grupo.titulo}</Text>
                  <Text style={styles.grupoSub}>{grupo.subtitulo}</Text>
                </View>
                <View style={styles.grupoDireita}>
                  <Text style={styles.grupoQtd}>{itens.length}</Text>
                  <MaterialCommunityIcons
                    name={expandido ? "chevron-up" : "chevron-down"}
                    size={20}
                    color={colors.onSurface}
                  />
                </View>
              </Pressable>

              {expandido && (
                <View
                  style={[
                    styles.gradeServicos,
                    isLayoutWeb && styles.gradeServicosWeb,
                  ]}
                >
                  {itens.map((item) => {
                    const selecionado = item.slug === slugSelecionado;
                    return (
                      <View
                        key={item.slug}
                        testID={`servico-card-${item.slug}`}
                        style={[
                          styles.blocoServicoCard,
                          isLayoutWeb && styles.blocoServicoCardWeb,
                          selecionado && styles.blocoServicoCardAtivo,
                        ]}
                      >
                        <View style={styles.topoFlex}>
                          <Text style={styles.servicoTitulo}>{item.nome}</Text>
                          {item.perfisAtendidos.includes(perfil) ? <Text style={styles.perfilAtivoBadge} testID={`servico-indicado-${item.slug}`}>Para o seu perfil</Text> : null}
                          <Text style={styles.tagBaseSutil}>
                            {item.origemBase === "incluso"
                              ? "Disponível"
                              : "Completo"}
                          </Text>
                        </View>
                        <Text style={styles.servicoResumo}>
                          {item.resumoDemanda}
                        </Text>
                        <Text style={styles.servicoPerfis}>
                          {item.perfisAtendidos
                            .map((pk) => PERFIL_LABEL[pk])
                            .join(" · ")}
                        </Text>
                        <View style={styles.rodapeBlocoCard}>
                          <Pressable
                            onPress={() => onSelecionarServico(item)}
                            style={styles.btnMiniNeutro}
                            accessibilityRole="button"
                            accessibilityLabel={`Selecionar ${item.nome}`}
                            testID={`servico-selecionar-${item.slug}`}
                          >
                            <Text style={styles.btnMiniNeutroTxt}>
                              Selecionar
                            </Text>
                          </Pressable>
                          <Pressable
                            onPress={() => onAbrirRotaServico(item)}
                            style={styles.btnMiniEscuro}
                            accessibilityRole="button"
                            accessibilityLabel={`Abrir ${item.nome}`}
                            testID={`servico-abrir-${item.slug}`}
                          >
                            <Text style={styles.btnMiniEscuroTxt}>Abrir</Text>
                            <MaterialCommunityIcons
                              name="arrow-right"
                              size={15}
                              color={colors.onBrandPrimary}
                            />
                          </Pressable>
                        </View>
                      </View>
                    );
                  })}
                </View>
              )}
            </View>
          );
        })}
        {extras.map(({ f, itens }) => {
          const expandido = busca.trim().length > 0 || Boolean(grupoAberto[f.id]);
          return (
            <View key={f.id} style={styles.grupoCaixa}>
              <Pressable onPress={() => setGrupoAberto((x) => ({ ...x, [f.id]: !x[f.id] }))} testID={`familia-${f.id}`} style={styles.grupoCabecalho}
                accessibilityRole="button" accessibilityLabel={f.titulo} accessibilityState={{ expanded: expandido }} aria-expanded={expandido}>
                <View style={{ flex: 1, gap: 2 }}>
                  <Text style={styles.grupoTitulo}>{f.titulo}</Text>
                  <Text style={styles.grupoSub} numberOfLines={2}>{itens.map((a) => a.nome).join(" · ")}</Text>
                </View>
                <View style={styles.grupoDireita}>
                  <Text style={styles.grupoQtd}>{itens.length}</Text>
                  <MaterialCommunityIcons name={expandido ? "chevron-up" : "chevron-down"} size={24} color={colors.onSurface} />
                </View>
              </Pressable>
              {expandido ? (
                <View style={[styles.gradeServicos, isLayoutWeb && styles.gradeServicosWeb]}>
                  {itens.map((a) => (
                    <View key={a.slug} testID={`servico-card-${a.slug}`} style={[styles.blocoServicoCard, isLayoutWeb && styles.blocoServicoCardWeb]}>
                      <Text style={styles.servicoTitulo}>{a.nome}</Text>
                      <Text style={styles.servicoResumo}>{a.resumo}</Text>
                      <View style={styles.rodapeBlocoCard}>
                        <Pressable onPress={() => abrirAtalho(a)} style={styles.btnMiniEscuro} accessibilityRole="button" accessibilityLabel={`Abrir ${a.nome}`} testID={`servico-abrir-${a.slug}`}>
                          <Text style={styles.btnMiniEscuroTxt}>Abrir</Text>
                          <MaterialCommunityIcons name="arrow-right" size={15} color={colors.onBrandPrimary} />
                        </Pressable>
                      </View>
                    </View>
                  ))}
                </View>
              ) : null}
            </View>
          );
        })}
      </View>
    </View>
  );
}

const PERFIL_ESPACO: Record<PerfilAposentei, PerfilEspaco> = { consumidor: "consumidor", escritorio_advogado: "escritorio", contador: "contabil", empresa: "empresa" };

function CartaoTrilha({
  casoId,
  servicoAtual,
  perfil,
  finalidadeAcao,
  acaoFiscal,
  etapaAtiva,
  modoConducao,
  valoresServico,
  checklistServico,
  pendenciaCritica,
  motivosParecer,
  confirmacaoProtocolo,
  resultadoProtocolo,
  planos,
  regrasLote,
  saldoCreditos,
  salvando,
  processandoLote,
  processandoProtocolo,
  erroEnvio,
  statusAcao,
  estadoTrilha,
  onSelecionarFinalidade,
  onSelecionarAcaoFiscal,
  onNavegarEtapa,
  onAvancarEtapa,
  onChangeModo,
  onChangeCampo,
  onToggleChecklist,
  onTogglePendenciaCritica,
  onExecutarLeituraOuAto,
  onSolicitarProtocolo,
  onCancelarConfirmacaoProtocolo,
  onConfirmarEnvioProtocolo,
  onConcluirServico,
  vista,
  onIrEtapa,
}: {
  vista: VistaExtra | null;
  onIrEtapa: (id: EtapaTrilha | VistaExtra) => void;
  casoId: string;
  servicoAtual: ServicoAposenteiItem;
  perfil: PerfilAposentei;
  finalidadeAcao: FinalidadeAcaoServico;
  acaoFiscal: AcaoEmissaoFiscal;
  etapaAtiva: EtapaTrilha;
  modoConducao: ModoConducao;
  valoresServico: Record<string, string>;
  checklistServico: Record<string, boolean>;
  pendenciaCritica: boolean;
  motivosParecer: string[];
  confirmacaoProtocolo: boolean;
  resultadoProtocolo: ResultadoProtocoloAcao | null;
  planos: PlanoAssinaturaConfig[];
  regrasLote: RegrasLoteConfig;
  saldoCreditos: number | null;
  salvando: boolean;
  processandoLote: boolean;
  processandoProtocolo: boolean;
  erroEnvio: string | null;
  statusAcao: string | null;
  estadoTrilha: ReturnType<typeof avaliarEstadoTrilha>;
  onSelecionarFinalidade: (fin: FinalidadeAcaoServico) => void;
  onSelecionarAcaoFiscal: (acao: AcaoEmissaoFiscal) => void;
  onNavegarEtapa: (etapa: EtapaTrilha) => void;
  onAvancarEtapa: (proxima: EtapaTrilha) => void;
  onChangeModo: (modo: ModoConducao) => void;
  onChangeCampo: (key: string, val: string) => void;
  onToggleChecklist: (itemTexto: string) => void;
  onTogglePendenciaCritica: () => void;
  onExecutarLeituraOuAto: () => void;
  onSolicitarProtocolo: () => void;
  onCancelarConfirmacaoProtocolo: () => void;
  onConfirmarEnvioProtocolo: () => void;
  onConcluirServico: () => void;
}) {
  const isEscritorio = ehPerfilEscritorio(perfil);
  const temCamposPendentes = estadoTrilha.camposPendentes.length > 0;
  const camposEfetivos = obterCamposEfetivosServico(
    servicoAtual,
    finalidadeAcao,
    acaoFiscal
  );
  const checklistEfetivo = obterChecklistEfetivoServico(
    servicoAtual,
    finalidadeAcao
  );
  const [preenchidosDoc, setPreenchidosDoc] = useState<string[]>([]);
  const [erroDoc, setErroDoc] = useState("");
  const kindDoc = servicoAtual.slug === "tempo-especial-e-ppp" ? "ppp" : "cnis";
  const preencherComDocumentos = useCallback(async () => {
    setErroDoc("");
    try {
      const r = await api<{ campos: Record<string, string>; origem: Record<string, string> }>(
        `/casos/${encodeURIComponent(casoId)}/dados-documentos`
      );
      const feitos: string[] = [];
      for (const c of camposEfetivos) {
        const v = r.campos[c.key];
        if (v && !(valoresServico[c.key] || "").trim()) {
          onChangeCampo(c.key, v);
          feitos.push(`${c.label} (${r.origem[c.key] || "documento"})`);
        }
      }
      setPreenchidosDoc(feitos);
      if (!feitos.length) setErroDoc("Nenhum campo vazio pôde ser preenchido pelos documentos deste caso.");
    } catch {
      setErroDoc("Não foi possível ler os dados dos documentos agora.");
    }
  }, [casoId, camposEfetivos, valoresServico, onChangeCampo]);

  const avaliacaoTeto = useMemo(() => {
    if (!servicoAtual.apuracaoTetoDocumental) {
      return { resultado: null, erroMensagem: null };
    }
    const competenciaStr = (valoresServico.competencia_teto || "").trim();
    if (!competenciaStr) {
      return { resultado: null, erroMensagem: null };
    }
    try {
      const resultado = apurarRestituicaoTetoPorDocumentos(
        {
          competencia: competenciaStr,
          somaBasesBrl: parseNumeroDecimal(valoresServico.soma_bases_teto),
          aliquotaPct: parseNumeroDecimal(valoresServico.aliquota_teto),
          selicAcumuladaPct: parseNumeroDecimal(
            valoresServico.selic_estimada_pct
          ),
        },
        {
          dataReferenciaIso: isoDataEvento(valoresServico.data_evento_teto),
          documentoOrigem:
            valoresServico.base_cnis ||
            `Caso ${casoId} · ${servicoAtual.nome}`,
        }
      );
      return { resultado, erroMensagem: null };
    } catch (erro) {
      return {
        resultado: null,
        erroMensagem:
          erro instanceof Error
            ? erro.message
            : "Não foi possível apurar os valores documentais.",
      };
    }
  }, [servicoAtual, valoresServico, casoId]);

  const indicePasso =
    etapaAtiva === "inicio" ? 0 : etapaAtiva === "meio" ? 1 : 2;
  const passoAtual =
    servicoAtual.passosDetalhados[indicePasso] ||
    servicoAtual.passosDetalhados[0];

  const rotuloBotaoProtocolo =
    finalidadeAcao === "acompanhamento"
      ? "Consultar status e histórico"
      : finalidadeAcao === "retificacao"
      ? "Enviar retificação"
      : finalidadeAcao === "cancelamento"
      ? "Registrar cancelamento"
      : finalidadeAcao === "declaracao"
      ? "Registrar declaração"
      : "Enviar pedido";

  const consentimentoAceito =
    valoresServico.consentimento_dados_sensiveis ===
    TERMO_CONSENTIMENTO_SAUDE_VERSAO;

  const etapas = etapasDoServico(servicoAtual, perfil);
  const iEtapa = etapas.findIndex((e) => e.id === etapaAtiva);
  return (
    <View style={styles.cardSutil} testID="trilha-servico-selecionado">
      <View style={styles.topoFlex}>
        <Text style={styles.tituloSecao}>{servicoAtual.nome}</Text>
        <Text style={styles.metaProgresso}>
          Dados iniciais {estadoTrilha.obrigatoriosPreenchidos}/{estadoTrilha.totalObrigatorios} · Conferência {estadoTrilha.itensFimConferidos}/{estadoTrilha.totalFim}
        </Text>
      </View>

      <AbasEtapa etapas={etapas} etapaAtiva={etapaAtiva} vista={vista} onIr={onIrEtapa} />
      {vista ? <VistaEtapa etapas={etapas} casoId={casoId} vista={vista} onIr={onIrEtapa} /> : null}
      {vista ? null : (<>
      {etapaAtiva !== "inicio" ? (
        <Pressable
          testID="etapa-voltar"
          onPress={() => onIrEtapa(etapas[iEtapa - 1].id)}
          style={styles.etapaVoltar}
          accessibilityRole="button"
          accessibilityLabel="Voltar à etapa anterior"
        >
          <Text style={styles.etapaVoltarTxt}>← Voltar para {etapas[iEtapa - 1]?.rotulo}</Text>
        </Pressable>
      ) : null}

      {servicoAtual.suportaEmissaoFiscal && (
        <SeletorAcaoFiscal
          acaoAtiva={acaoFiscal}
          onSelecionarAcao={onSelecionarAcaoFiscal}
        />
      )}

      {servicoAtual.suportaFinalidadesAcao && (
        <SeletorFinalidadeAcao
          finalidadeAtiva={finalidadeAcao}
          onSelecionarFinalidade={onSelecionarFinalidade}
        />
      )}

      {isEscritorio && (
        <SeletorModoConducao
          modoConducao={modoConducao}
          onSelecionarModo={onChangeModo}
        />
      )}


      {passoAtual && (
        <View style={styles.passosCaixa}>
          <Text style={styles.passosTitulo}>
            {passoAtual.titulo}
          </Text>
          <Text style={styles.passoDetalhe}>{passoAtual.detalhe}</Text>
        </View>
      )}

      {etapaAtiva === "inicio" && (
        <View style={styles.etapaPainel}>
          <Text style={styles.etapaDesc}>
            Informe os dados iniciais para começar:
          </Text>
          {casoId.trim() ? (
            <AutoPreenchimento casoId={casoId} principal={kindDoc} documento={servicoAtual.leituraDocumento.documentoNecessario}
              onLido={preencherComDocumentos} preenchidos={preenchidosDoc} erro={erroDoc} />
          ) : null}
          {camposEfetivos.map((campo) => {
            const val = valoresServico[campo.key] || "";
            const pendente = campoPendente(val);
            return (
              <BalaoCampo key={campo.key} id={campo.key} titulo={campo.label} ajuda={AJUDA_CAMPO[campo.key] || campo.placeholder}
                pendente={campoPendente(val)}>
                <CampoInicioDinamico
                  campo={campo}
                  valor={val}
                  onChangeValor={(novoVal) => onChangeCampo(campo.key, novoVal)}
                />
              </BalaoCampo>
            );
          })}

          {avaliacaoTeto.erroMensagem && (
            <View style={styles.alertaErro} accessibilityLiveRegion="polite">
              <Text style={styles.alertaErroTxt}>{avaliacaoTeto.erroMensagem}</Text>
            </View>
          )}

          {avaliacaoTeto.resultado && (
            <View style={styles.motorCaixa} testID="memoria-apuracao-teto">
              <Text style={styles.motorTitulo}>
                Apuração Documental — {avaliacaoTeto.resultado.competencia}
              </Text>
              <Text style={styles.motorLinha}>
                Teto aplicado:{" "}
                {formatarMoedaBrl(avaliacaoTeto.resultado.tetoAplicadoBrl)} ·
                Excedente documental:{" "}
                {formatarMoedaBrl(avaliacaoTeto.resultado.baseExcedenteBrl)}
              </Text>
              <Text style={styles.motorLinha}>
                Valor principal:{" "}
                {formatarMoedaBrl(avaliacaoTeto.resultado.valorPrincipalBrl)} ·
                Com Selic:{" "}
                {formatarMoedaBrl(
                  avaliacaoTeto.resultado.valorAtualizadoSelicBrl
                )}
              </Text>
              <Text style={styles.motorLinha}>
                Origem: {avaliacaoTeto.resultado.memoriaCalculo.documentoOrigem}
                {typeof avaliacaoTeto.resultado.memoriaCalculo.paginaOrigem ===
                "number"
                  ? ` · Pág. ${avaliacaoTeto.resultado.memoriaCalculo.paginaOrigem}`
                  : ""}{" "}
                · Tabela:{" "}
                {avaliacaoTeto.resultado.memoriaCalculo.versaoTabelaTeto} ·
                Apurado em:{" "}
                {avaliacaoTeto.resultado.memoriaCalculo.apuradoEm.slice(0, 10)} ·
                Alíquota:{" "}
                {avaliacaoTeto.resultado.memoriaCalculo.aliquotaAplicadaPct}% ·
                Selic: {avaliacaoTeto.resultado.memoriaCalculo.selicAplicadaPct}%
              </Text>
              <Text
                style={[
                  styles.motorPrazo,
                  avaliacaoTeto.resultado.foraPrazoCincoAnos &&
                    styles.avisoCampoApoio,
                ]}
              >
                {avaliacaoTeto.resultado.foraPrazoCincoAnos
                  ? "Competência fora da janela de 5 anos a partir da data de referência."
                  : "Competência dentro da janela de 5 anos."}
              </Text>
            </View>
          )}

          {temCamposPendentes && (
            <Text style={styles.avisoCampoApoio}>
              Preencha:{" "}
              {estadoTrilha.camposPendentes.map((c) => c.label).join(", ")}.
            </Text>
          )}
          <Pressable
            disabled={salvando || temCamposPendentes}
            onPress={() => onAvancarEtapa("meio")}
            style={[
              styles.btnPrimario,
              (salvando || temCamposPendentes) && styles.btnDesabilitado,
            ]}
            accessibilityRole="button"
            testID="trilha-btn-continuar-meio"
                  accessibilityLabel="Avançar"
            accessibilityState={{ disabled: salvando || temCamposPendentes }}
          >
            <Text style={styles.btnPrimarioTxt}>
              {salvando ? "Salvando..." : "Avançar"}
            </Text>
          </Pressable>
        </View>
      )}

      {etapaAtiva === "meio" && (
        <View style={styles.etapaPainel}>
          <Text style={styles.etapaDesc}>{servicoAtual.dicaMeio}</Text>

          {avaliacaoTeto.erroMensagem && (
            <View style={styles.alertaErro} accessibilityLiveRegion="polite">
              <Text style={styles.alertaErroTxt}>{avaliacaoTeto.erroMensagem}</Text>
            </View>
          )}

          {avaliacaoTeto.resultado && (
            <View style={styles.motorCaixa}>
              <Text style={styles.motorTitulo}>
                Memória de Origem ({avaliacaoTeto.resultado.competencia})
              </Text>
              <Text style={styles.motorLinha}>
                Teto:{" "}
                {formatarMoedaBrl(avaliacaoTeto.resultado.tetoAplicadoBrl)} ·
                Excedente:{" "}
                {formatarMoedaBrl(avaliacaoTeto.resultado.baseExcedenteBrl)} ·
                Principal:{" "}
                {formatarMoedaBrl(avaliacaoTeto.resultado.valorPrincipalBrl)} ·
                Selic:{" "}
                {formatarMoedaBrl(
                  avaliacaoTeto.resultado.valorAtualizadoSelicBrl
                )}
              </Text>
              <Text style={styles.motorLinha}>
                Documento:{" "}
                {avaliacaoTeto.resultado.memoriaCalculo.documentoOrigem} ·
                Tabela:{" "}
                {avaliacaoTeto.resultado.memoriaCalculo.versaoTabelaTeto} ·
                Data:{" "}
                {avaliacaoTeto.resultado.memoriaCalculo.apuradoEm.slice(0, 10)}
              </Text>
            </View>
          )}

          <View style={styles.leituraCaixa}>
            <Text style={styles.leituraTitulo}>
              Leitura de documento neste serviço
            </Text>
            <Text style={styles.leituraLinha}>
              <Text style={styles.leituraDestaque}>Documento necessário: </Text>
              {servicoAtual.leituraDocumento.documentoNecessario}
            </Text>
            <Text style={styles.leituraLinha}>
              <Text style={styles.leituraDestaque}>O que preenche: </Text>
              {servicoAtual.leituraDocumento.oQuePreenche}
            </Text>
            <Text style={styles.leituraLinha}>
              <Text style={styles.leituraDestaque}>O que permite conferir: </Text>
              {servicoAtual.leituraDocumento.oQuePermiteConferir}
            </Text>
          </View>

          <View style={styles.avisoNeutroDestaque}>
            <Text style={styles.avisoNeutroTxt}>{AVISO_PRAZO_LEITURA}</Text>
          </View>

          <Text style={styles.infoPlanosUsuario}>
            {saldoCreditos !== null
              ? `Saldo: ${saldoCreditos} créditos · `
              : ""}
            Planos:{" "}
            {planos
              .map(
                (pl) =>
                  `${pl.nome} (${formatarMoedaBrl(pl.precoMensalBrl)}/mês · ${
                    pl.creditosMensais
                  } créditos${pl.bonusCrm ? " + CRM" : ""})`
              )
              .join(" · ")}{" "}
            · Lotes: {regrasLote.leiturasEnviosIaPorCredito} leituras/envios de
            IA ou {regrasLote.atosFiscaisConsultasPorCredito} atos
            fiscais/consultas por crédito.
          </Text>

          <Pressable
            disabled={processandoLote}
            onPress={onExecutarLeituraOuAto}
            style={[
              styles.btnSecundarioAcao,
              processandoLote && styles.btnDesabilitado,
            ]}
            accessibilityRole="button"
            testID="trilha-btn-lote"
                  accessibilityLabel="Registrar leitura ou ato"
            accessibilityState={{ disabled: processandoLote }}
          >
            <Text style={styles.btnSecundarioAcaoTxt}>
              {processandoLote ? "Processando..." : "Registrar leitura ou ato"}
            </Text>
          </Pressable>

          {servicoAtual.suportaFinalidadesAcao && (
            <Pressable
              disabled={processandoProtocolo}
              onPress={onSolicitarProtocolo}
              style={[
                styles.btnSecundarioAcao,
                processandoProtocolo && styles.btnDesabilitado,
              ]}
              accessibilityRole="button"
              testID="protocolo-btn-solicitar"
                  accessibilityLabel={rotuloBotaoProtocolo}
              accessibilityState={{ disabled: processandoProtocolo }}
            >
              <Text style={styles.btnSecundarioAcaoTxt}>
                {processandoProtocolo
                  ? "Processando..."
                  : rotuloBotaoProtocolo}
              </Text>
            </Pressable>
          )}

          {confirmacaoProtocolo && (
            <View
              style={styles.confirmacaoCaixa}
              testID="painel-confirmacao-protocolo"
            >
              <Text style={styles.confirmacaoTitulo}>
                Confirmar ação — {servicoAtual.nome}
              </Text>
              <Text style={styles.confirmacaoLinha}>
                Finalidade: {obterConfigFinalidadeAcao(finalidadeAcao).rotulo}
              </Text>
              <Text style={styles.confirmacaoRessalva}>
                A correção posterior depende de retificação ou cancelamento
                junto ao órgão.
              </Text>
              <View style={styles.ritmoLinha}>
                <Pressable
                  onPress={onCancelarConfirmacaoProtocolo}
                  style={styles.btnMiniNeutro}
                  accessibilityRole="button"
                  testID="protocolo-btn-cancelar"
                  accessibilityLabel="Cancelar"
                >
                  <Text style={styles.btnMiniNeutroTxt}>Cancelar</Text>
                </Pressable>
                <Pressable
                  onPress={onConfirmarEnvioProtocolo}
                  style={styles.btnMiniEscuro}
                  accessibilityRole="button"
                  testID="protocolo-btn-confirmar"
                  accessibilityLabel="Confirmar envio"
                >
                  <Text style={styles.btnMiniEscuroTxt}>Confirmar envio</Text>
                </Pressable>
              </View>
            </View>
          )}

          {resultadoProtocolo && (
            <View
              style={styles.protocoloCaixa}
              testID="resultado-protocolo-acao"
            >
              <Text style={styles.protocoloTitulo}>
                Recibo / Protocolo: {resultadoProtocolo.protocolo_recibo}
              </Text>
              <Text style={styles.protocoloStatus}>
                Status atual: {resultadoProtocolo.status_atual}
              </Text>
              {resultadoProtocolo.historico_atualizacoes.map((ev, idx) => (
                <Text
                  key={`${ev.dataHora}_${idx}`}
                  style={styles.protocoloLinha}
                >
                  {ev.dataHora} · {ev.status} — {ev.descricao}
                </Text>
              ))}
            </View>
          )}

          {temCamposPendentes && (
            <Text style={styles.avisoCampoApoio}>
              Preencha os campos iniciais antes de avançar.
            </Text>
          )}

          <Pressable
            disabled={salvando || temCamposPendentes}
            onPress={() => (etapas.some((e) => e.id === "painel") ? onIrEtapa("painel") : onAvancarEtapa("fim"))}  // previdenciário: passa pelo Resumo do caso
            style={[
              styles.btnPrimario,
              (salvando || temCamposPendentes) && styles.btnDesabilitado,
            ]}
            accessibilityRole="button"
            testID="trilha-btn-ir-fim"
                  accessibilityLabel="Avançar"
            accessibilityState={{ disabled: salvando || temCamposPendentes }}
          >
            <Text style={styles.btnPrimarioTxt}>
              {salvando ? "Salvando..." : "Avançar"}
            </Text>
          </Pressable>
        </View>
      )}

      {etapaAtiva === "fim" && (
        <View style={styles.etapaPainel}>
          <Text style={styles.etapaDesc}>
            Confira os pontos abaixo antes de concluir:
          </Text>
          {checklistEfetivo.map((chk) => {
            const ok = Boolean(checklistServico[chk]);
            return (
              <Pressable
                key={chk}
                onPress={() => onToggleChecklist(chk)}
                style={[styles.checkItem, ok && styles.checkItemOn]}
                accessibilityRole="checkbox"
                accessibilityLabel={chk}
                accessibilityState={{ checked: ok }}
              >
                <MaterialCommunityIcons
                  name={ok ? "checkbox-marked" : "checkbox-blank-outline"}
                  size={22}
                  color={ok ? colors.brandPrimary : colors.muted}
                />
                <Text style={styles.checkTxt}>{chk}</Text>
              </Pressable>
            );
          })}

          {servicoAtual.exigeConsentimentoDadosSensiveis && (
            <Pressable
              onPress={() =>
                onChangeCampo(
                  "consentimento_dados_sensiveis",
                  consentimentoAceito ? "" : TERMO_CONSENTIMENTO_SAUDE_VERSAO
                )
              }
              style={[
                styles.checkItem,
                consentimentoAceito && styles.checkItemOn,
              ]}
              accessibilityRole="checkbox"
              testID="trilha-consentimento-saude"
                  accessibilityLabel="Consentimento específico para tratamento de dado sensível de saúde (laudo e diagnóstico)"
              accessibilityState={{ checked: consentimentoAceito }}
            >
              <MaterialCommunityIcons
                name={
                  consentimentoAceito
                    ? "checkbox-marked"
                    : "checkbox-blank-outline"
                }
                size={22}
                color={consentimentoAceito ? colors.brandPrimary : colors.muted}
              />
              <Text style={styles.checkTxt}>
                Consinto especificamente com o tratamento de dado sensível de
                saúde (laudo e diagnóstico) neste caso.
              </Text>
            </Pressable>
          )}

          {servicoAtual.travaApenasParecerCritico ? <RelatorioTrilha casoId={casoId} slug={servicoAtual.slug} /> : null}

          {servicoAtual.travaApenasParecerCritico && (
            <Pressable
              testID="toggle-pendencia-critica"
              onPress={onTogglePendenciaCritica}
              disabled={motivosParecer.length > 0}
              style={[styles.toggleCritico, motivosParecer.length > 0 && { opacity: 0.55 }]}
              accessibilityRole="checkbox"
              accessibilityLabel="Existe pendência crítica no parecer"
              accessibilityState={{ checked: pendenciaCritica }}
            >
              <Text style={styles.toggleCriticoTxt}>
                Pendência crítica no parecer:{" "}
                {pendenciaCritica ? "Sim" : "Não"}
              </Text>
            </Pressable>
          )}

          {estadoTrilha.bloqueadoParecer && (
            <View style={styles.alertaErro} accessibilityLiveRegion="polite">
              <Text style={styles.alertaErroTxt}>
                Resolva a pendência crítica para concluir a emissão do parecer.
              </Text>
              {motivosParecer.map((m, i) => (
                <Text key={`${i}-${m}`} style={styles.alertaErroTxt}>• {m}</Text>
              ))}
            </View>
          )}

          {estadoTrilha.consentimentoPendente && (
            <View style={styles.alertaErro} accessibilityLiveRegion="polite">
              <Text style={styles.alertaErroTxt}>
                Registre o consentimento específico para dado sensível de
                saúde antes de concluir.
              </Text>
            </View>
          )}

          {avaliacaoTeto.erroMensagem && (
            <View style={styles.alertaErro} accessibilityLiveRegion="polite">
              <Text style={styles.alertaErroTxt}>{avaliacaoTeto.erroMensagem}</Text>
            </View>
          )}

          <Pressable
            disabled={!estadoTrilha.podeConcluir || salvando}
            onPress={onConcluirServico}
            style={[
              styles.btnPrimario,
              (!estadoTrilha.podeConcluir || salvando) &&
                styles.btnDesabilitado,
            ]}
            accessibilityRole="button"
            testID="trilha-btn-concluir"
                  accessibilityLabel="Concluir"
            accessibilityState={{
              disabled: !estadoTrilha.podeConcluir || salvando,
            }}
          >
            <Text style={styles.btnPrimarioTxt}>
              {salvando ? "Concluindo..." : "Concluir"}
            </Text>
          </Pressable>
        </View>
      )}

      {erroEnvio && (
        <View style={styles.alertaErro} accessibilityLiveRegion="polite" testID="trilha-erro-envio">
          <Text style={styles.alertaErroTxt}>{erroEnvio}</Text>
        </View>
      )}

      {statusAcao && (
        <View style={styles.statusFeedback} testID="servicos-status-feedback">
          <Text style={styles.statusFeedbackTxt}>{statusAcao}</Text>
        </View>
      )}

      <View style={styles.escopoCaixa}>
        <Text style={styles.escopoTxt}>{AVISO_ESCOPO_APOSENTEI}</Text>
      </View>
      </>)}
    </View>
  );
}

// ============================================================================
// 4. TELA PRINCIPAL
// ============================================================================

export function AposenteiTelaServicosTrilha({
  casoId,
  perfilInicial,
  servicoInicial,
  jaPossuiContaCadastrada = false,
}: {
  casoId: string;
  perfilInicial?: PerfilAposentei;
  servicoInicial?: string;
  jaPossuiContaCadastrada?: boolean;
}) {
  const insets = useSafeAreaInsets();
  const router = useRouter();
  const { width } = useWindowDimensions();
  const isWeb = Platform.OS === "web";
  const isLayoutWeb = isWeb && width >= 960;

  const [perfil, setPerfil] = useState<PerfilAposentei>(() =>
    resolverPerfilInicial(perfilInicial)
  );
  const [ritmo, setRitmo] = useState<RitmoUsuario>(
    jaPossuiContaCadastrada ? "ativo" : "novo"
  );
  const [apenasDoPerfil, setApenasDoPerfil] = useState<boolean>(false);  // tabela única por área; compatíveis com o perfil no topo
  const [busca, setBusca] = useState<string>("");
  const [slugSelecionado, setSlugSelecionado] = useState<string>(
    CATALOGO_SERVICOS_APOSENTEI.some((x) => x.slug === servicoInicial) ? String(servicoInicial) : CATALOGO_SERVICOS_APOSENTEI[0].slug
  );
  const [finalidadeAcao, setFinalidadeAcao] =
    useState<FinalidadeAcaoServico>("pedido");
  const [acaoFiscal, setAcaoFiscal] = useState<AcaoEmissaoFiscal>("emissao");
  const [confirmacaoProtocolo, setConfirmacaoProtocolo] =
    useState<boolean>(false);
  const [protocoloPorSlug, setProtocoloPorSlug] = useState<
    Record<string, ResultadoProtocoloAcao>
  >({});

  const [historicoUso, setHistoricoUso] = useState<
    Partial<HistoricoUsoServicos>
  >({});
  const historicoUsoRef = useRef<Partial<HistoricoUsoServicos>>({});

  const [planos, setPlanos] = useState<PlanoAssinaturaConfig[]>(
    PLANOS_APOSENTEI_FALLBACK
  );
  const [regrasLote, setRegrasLote] = useState<RegrasLoteConfig>(
    REGRAS_LOTE_FALLBACK
  );
  const [saldoCreditos, setSaldoCreditos] = useState<number | null>(null);

  const [vista, setVista] = useState<VistaExtra | null>(null);  // etapas 4 a 7 (Tempo, Salários, Painel, Planejamento) dentro da trilha
  const [etapaAtiva, setEtapaAtiva] = useState<EtapaTrilha>(
    jaPossuiContaCadastrada ? "meio" : "inicio"
  );
  const [etapaMaximaPorSlug, setEtapaMaximaPorSlug] = useState<
    Record<string, EtapaTrilha>
  >({});
  const [modoEscritorio, setModoEscritorio] =
    useState<ModoConducao>("automatizado");

  const [valoresPorSlug, setValoresPorSlug] = useState<
    Record<string, Record<string, string>>
  >({});
  const [checklistPorSlug, setChecklistPorSlug] = useState<
    Record<string, Record<string, boolean>>
  >({});
  const [pendenciaCriticaPorSlug, setPendenciaCriticaPorSlug] = useState<
    Record<string, boolean>
  >({});
  const [motivosParecer, setMotivosParecer] = useState<string[]>([]);

  const [salvando, setSalvando] = useState<boolean>(false);
  const [processandoLote, setProcessandoLote] = useState<boolean>(false);
  const [processandoProtocolo, setProcessandoProtocolo] =
    useState<boolean>(false);
  const [erroEnvio, setErroEnvio] = useState<string | null>(null);
  const [statusAcao, setStatusAcao] = useState<string | null>(null);

  const salvandoRef = useRef<boolean>(false);
  const processandoLoteRef = useRef<boolean>(false);
  const processandoProtocoloRef = useRef<boolean>(false);

  const isEscritorio = ehPerfilEscritorio(perfil);
  const modoEfetivo: ModoConducao = isEscritorio
    ? modoEscritorio
    : "automatizado";

  const registrarUso = useCallback(
    (perfilAlvo: PerfilAposentei, slugAlvo: string) => {
      const prev = historicoUsoRef.current;
      const atualPerfil = prev[perfilAlvo] || {};
      const anterior = atualPerfil[slugAlvo] || { usos: 0 };

      const proximo: Partial<HistoricoUsoServicos> = {
        ...prev,
        [perfilAlvo]: {
          ...atualPerfil,
          [slugAlvo]: {
            usos: anterior.usos + 1,
            ultimoAcesso: new Date().toISOString(),
          },
        },
      };

      historicoUsoRef.current = proximo;
      setHistoricoUso(proximo);
      void salvarHistoricoUso(proximo);
    },
    []
  );

  useEffect(() => {
    let ativo = true;
    void carregarHistoricoUso().then((carregado) => {
      if (!ativo) return;
      setHistoricoUso((prev) => {
        const mesclado: Partial<HistoricoUsoServicos> = { ...carregado };
        for (const [perfilChave, mapa] of Object.entries(prev)) {
          const chave = perfilChave as PerfilAposentei;
          mesclado[chave] = { ...(mesclado[chave] || {}), ...(mapa || {}) };
        }
        historicoUsoRef.current = mesclado;
        return mesclado;
      });
    });
    return () => {
      ativo = false;
    };
  }, []);

  useEffect(() => {
    let ativo = true;
    aposenteiApiUnificada
      .painelCreditos()
      .then((res) => {
        if (!ativo || !res) return;
        if (typeof res.saldo_creditos === "number") {
          setSaldoCreditos(res.saldo_creditos);
        }
        if (Array.isArray(res.planos) && res.planos.length > 0) {
          setPlanos(res.planos);
        }
        if (res.regras_lote) {
          setRegrasLote({
            leiturasEnviosIaPorCredito:
              res.regras_lote.leiturasEnviosIaPorCredito ??
              res.regras_lote.ia_leitura_por_credito ??
              REGRAS_LOTE_FALLBACK.leiturasEnviosIaPorCredito,
            atosFiscaisConsultasPorCredito:
              res.regras_lote.atosFiscaisConsultasPorCredito ??
              REGRAS_LOTE_FALLBACK.atosFiscaisConsultasPorCredito,
            tetoCustosVariaveisPct:
              res.regras_lote.tetoCustosVariaveisPct ??
              REGRAS_LOTE_FALLBACK.tetoCustosVariaveisPct,
          });
        }
      })
      .catch(() => {
        if (!ativo) return;
        setStatusAcao("Exibindo condições padrão de planos e lotes.");
      });
    return () => {
      ativo = false;
    };
  }, []);

  const libPerfil = useLiberados(perfil !== "consumidor");  // dez/2026: só os serviços liberados para o perfil aparecem
  const listaServicos = useMemo(
    () => listarServicosParaPerfil(perfil, busca, apenasDoPerfil).filter((x) => !servicoOculto(libPerfil, x.slug)),
    [perfil, busca, apenasDoPerfil, libPerfil]
  );

  const blocosAgrupados = useMemo(
    () => agruparServicosPorFinalidade(listaServicos),
    [listaServicos]
  );

  useEffect(() => {
    const existeNaLista = listaServicos.some(
      (s) => s.slug === slugSelecionado
    );
    if (!existeNaLista && listaServicos.length > 0) {
      setSlugSelecionado(listaServicos[0].slug);
      setEtapaAtiva("inicio");
    }
  }, [listaServicos, slugSelecionado]);

  const servicoAtual: ServicoAposenteiItem = useMemo(
    () =>
      buscarServicoPorSlug(slugSelecionado) ||
      listaServicos[0] ||
      CATALOGO_SERVICOS_APOSENTEI[0],
    [slugSelecionado, listaServicos]
  );

  useEffect(() => {
    let ativo = true;
    if (!casoId.trim()) return;

    const codigoServico = resolverCodigoBackendServico(servicoAtual);

    aposenteiApiUnificada
      .obterTrilha(casoId, codigoServico)
      .then((res) => {
        if (!ativo || !res) return;

        setEtapaAtiva(res.etapa_atual);
        setEtapaMaximaPorSlug((prev) => ({
          ...prev,
          [servicoAtual.slug]: maiorEtapaTrilha(
            prev[servicoAtual.slug] || "inicio",
            res.etapa_atual
          ),
        }));

        if (isEscritorio && res.modo_conducao) {
          setModoEscritorio(res.modo_conducao);
        }

        const dadosServidor = res.dados_informados || {};
        if (
          typeof dadosServidor.finalidade_acao === "string" &&
          (dadosServidor.finalidade_acao === "pedido" ||
            dadosServidor.finalidade_acao === "declaracao" ||
            dadosServidor.finalidade_acao === "retificacao" ||
            dadosServidor.finalidade_acao === "cancelamento" ||
            dadosServidor.finalidade_acao === "acompanhamento")
        ) {
          setFinalidadeAcao(dadosServidor.finalidade_acao);
        }
        if (
          typeof dadosServidor.acao_fiscal === "string" &&
          (dadosServidor.acao_fiscal === "emissao" ||
            dadosServidor.acao_fiscal === "retificacao" ||
            dadosServidor.acao_fiscal === "cancelamento")
        ) {
          setAcaoFiscal(dadosServidor.acao_fiscal);
        }

        const mapaDados: Record<string, string> = {};
        for (const [k, v] of Object.entries(dadosServidor)) {
          if (typeof v === "string") {
            mapaDados[k] = v;
          }
        }
        if (Object.keys(mapaDados).length > 0) {
          setValoresPorSlug((prev) => ({
            ...prev,
            [servicoAtual.slug]: {
              ...mapaDados,
              ...(prev[servicoAtual.slug] || {}),
            },
          }));
        }

        if (
          Array.isArray(res.checklist_conferidos) &&
          res.checklist_conferidos.length > 0
        ) {
          const mapaChk: Record<string, boolean> = {};
          for (const itemTexto of res.checklist_conferidos) {
            mapaChk[itemTexto] = true;
          }
          setChecklistPorSlug((prev) => ({
            ...prev,
            [servicoAtual.slug]: {
              ...mapaChk,
              ...(prev[servicoAtual.slug] || {}),
            },
          }));
        }
      })
      .catch(() => {
        if (!ativo) return;
        setErroEnvio("Não foi possível carregar o estado salvo deste serviço.");
      });

    if (servicoAtual.travaApenasParecerCritico) {
      aposenteiApiUnificada
        .obterParecerHibrido(casoId)
        .then((par) => {
          if (!ativo || !par) return;
          setPendenciaCriticaPorSlug((prev) => ({
            ...prev,
            [servicoAtual.slug]: Boolean(par.bloqueado_para_emissao_parecer),
          }));
          setMotivosParecer(
            (par.pendencias_criticas as { vinculo?: string; texto?: string }[])
              .map((x) => [x.vinculo, x.texto].filter(Boolean).join(": "))
          );
        })
        .catch(() => {
          if (!ativo) return;
          setPendenciaCriticaPorSlug((prev) => ({
            ...prev,
            [servicoAtual.slug]: true,
          }));
          setErroEnvio(
            "Não foi possível verificar as pendências críticas do parecer. Revise antes de concluir."
          );
        });
    }

    return () => {
      ativo = false;
    };
  }, [casoId, servicoAtual, isEscritorio]);

  const atalhosFrequentes = useMemo(
    () => montarAtalhosFrequentes(perfil, historicoUso, isWeb, 4),
    [perfil, historicoUso, isWeb]
  );

  const valoresServico = useMemo<Record<string, string>>(
    () => valoresPorSlug[servicoAtual.slug] || {},
    [valoresPorSlug, servicoAtual.slug]
  );
  const autoIndices = useRef<Record<string, string>>({});
  const [fonteIndices, setFonteIndices] = useState("");
  const compTeto = (valoresServico.competencia_teto || "").trim();
  const eventoTeto = valoresServico.data_evento_teto || "";
  const valoresRef = useRef(valoresServico);
  valoresRef.current = valoresServico;
  useEffect(() => {
    // Alíquota e Selic vêm sozinhas pela competência e pela data do evento; valor digitado pela pessoa não é sobrescrito.
    if (!servicoAtual.apuracaoTetoDocumental || !/^(0[1-9]|1[0-2])\/\d{4}$/.test(compTeto)) return;
    const ev = isoDataEvento(eventoTeto).slice(0, 10);
    let vivo = true;
    const t = setTimeout(() => {
      api<{ aliquota_pct: number | null; selic_pct: number | null; fontes: { aliquota: string; selic: string } }>(`/indices/sugestao?competencia=${encodeURIComponent(compTeto)}&evento=${ev}`)
        .then((x) => {
          if (!vivo) return;
          const v = valoresRef.current;
          const novos: Record<string, string> = {};
          const pode = (k: string) => !(v[k] || "").trim() || v[k] === autoIndices.current[k];
          for (const [k, val] of [["aliquota_teto", x.aliquota_pct], ["selic_estimada_pct", x.selic_pct]] as [string, number | null][]) {
            if (!pode(k)) continue;
            const alvo = val == null ? "" : String(val).replace(".", ",");  // sem dado para a nova data: limpa o que era automático
            if ((v[k] || "") !== alvo) novos[k] = alvo;
            autoIndices.current[k] = alvo;
          }
          setFonteIndices(`Preenchido automaticamente: alíquota (${x.fontes.aliquota}); Selic (${x.fontes.selic}).`);
          if (Object.keys(novos).length) setValoresPorSlug((prev) => ({ ...prev, [servicoAtual.slug]: { ...(prev[servicoAtual.slug] || {}), ...novos } }));
        })
        .catch(() => {});
    }, 400);
    return () => { vivo = false; clearTimeout(t); };
  }, [servicoAtual.apuracaoTetoDocumental, servicoAtual.slug, compTeto, eventoTeto]);
  const checklistServico = useMemo(
    () => checklistPorSlug[servicoAtual.slug] || {},
    [checklistPorSlug, servicoAtual.slug]
  );
  const pendenciaCritica =
    motivosParecer.length > 0 || Boolean(pendenciaCriticaPorSlug[servicoAtual.slug]);
  const etapaMaxima = etapaMaximaPorSlug[servicoAtual.slug] || etapaAtiva;
  const resultadoProtocolo = protocoloPorSlug[servicoAtual.slug] || null;

  const erroApuracaoBloqueante = useMemo(() => {
    if (!servicoAtual.apuracaoTetoDocumental) return false;
    const competenciaStr = (valoresServico.competencia_teto || "").trim();
    if (!competenciaStr) return false;
    try {
      apurarRestituicaoTetoPorDocumentos(
        {
          competencia: competenciaStr,
          somaBasesBrl: parseNumeroDecimal(valoresServico.soma_bases_teto),
          aliquotaPct: parseNumeroDecimal(valoresServico.aliquota_teto),
          selicAcumuladaPct: parseNumeroDecimal(
            valoresServico.selic_estimada_pct
          ),
        },
        {
          dataReferenciaIso: isoDataEvento(valoresServico.data_evento_teto),
          documentoOrigem:
            valoresServico.base_cnis ||
            `Caso ${casoId} · ${servicoAtual.nome}`,
        }
      );
      return false;
    } catch {
      return true;
    }
  }, [servicoAtual, valoresServico, casoId]);

  const estadoTrilha = useMemo(
    () =>
      avaliarEstadoTrilha({
        servico: servicoAtual,
        finalidadeAcao,
        acaoFiscal,
        etapaAtiva,
        etapaMaxima,
        valores: valoresServico,
        checklistMarcado: checklistServico,
        pendenciaCriticaParecer: pendenciaCritica,
        erroApuracaoBloqueante,
      }),
    [
      servicoAtual,
      finalidadeAcao,
      acaoFiscal,
      etapaAtiva,
      etapaMaxima,
      valoresServico,
      checklistServico,
      pendenciaCritica,
      erroApuracaoBloqueante,
    ]
  );

  const persistirTrilha = useCallback(
    async (
      proximaEtapa: EtapaTrilha,
      concluir: boolean,
      dados: Record<string, string>,
      checklistMapa: Record<string, boolean>,
      modo: ModoConducao
    ) => {
      if (salvandoRef.current) {
        setStatusAcao("Aguarde, salvando...");
        return;
      }
      if (!casoId.trim()) {
        setErroEnvio("Caso não identificado para salvar o progresso.");
        return;
      }

      salvandoRef.current = true;
      setSalvando(true);
      setErroEnvio(null);

      const marcados = Object.entries(checklistMapa)
        .filter(([, ok]) => Boolean(ok))
        .map(([texto]) => texto);
      const dadosEnriquecidos: Record<string, unknown> = {
        ...dados,
        ...(servicoAtual.suportaFinalidadesAcao
          ? { finalidade_acao: finalidadeAcao }
          : {}),
        ...(servicoAtual.suportaEmissaoFiscal
          ? { acao_fiscal: acaoFiscal }
          : {}),
      };
      const temDados = Object.values(dados).some(
        (v) => String(v || "").trim().length > 0
      );
      const codigoServico = resolverCodigoBackendServico(servicoAtual);

      try {
        const resp = await aposenteiApiUnificada.avancarTrilha(
          casoId,
          codigoServico,
          {
            dados_informados: dadosEnriquecidos,
            checklist_conferidos: marcados,
            modo_conducao: modo,
            rascunho_pronto: temDados || proximaEtapa === "fim",
            conferencia_concluida: concluir && estadoTrilha.podeConcluir,
            concluir: concluir && estadoTrilha.podeConcluir,
            idempotency_key: gerarChaveIdempotencia(),
          }
        );

        setEtapaAtiva(concluir ? resp.etapa_atual : proximaEtapa);
        setEtapaMaximaPorSlug((prev) => ({
          ...prev,
          [servicoAtual.slug]: maiorEtapaTrilha(
            prev[servicoAtual.slug] || "inicio",
            resp.etapa_atual
          ),
        }));

        setStatusAcao(
          concluir
            ? `${servicoAtual.nome} concluído e salvo.`
            : "Progresso atualizado."
        );
      } catch {
        setErroEnvio("Não foi possível salvar agora. Tente novamente.");
      } finally {
        salvandoRef.current = false;
        setSalvando(false);
      }
    },
    [
      casoId,
      servicoAtual,
      finalidadeAcao,
      acaoFiscal,
      estadoTrilha.podeConcluir,
    ]
  );

  const executarLeituraOuAto = useCallback(async () => {
    if (processandoLoteRef.current) {
      setStatusAcao("Aguarde, processando...");
      return;
    }

    processandoLoteRef.current = true;
    setProcessandoLote(true);
    setErroEnvio(null);

    const codigoServico = resolverCodigoBackendServico(servicoAtual);

    try {
      const resp = await aposenteiApiUnificada.consumirLote(
        codigoServico,
        servicoAtual.tipoLote,
        gerarChaveIdempotencia()
      );

      if (typeof resp.saldo_creditos === "number") {
        setSaldoCreditos(resp.saldo_creditos);
      }
      registrarUso(perfil, servicoAtual.slug);

      setStatusAcao(
        `Registro confirmado. Saldo restante no lote: ${resp.lote_restante}. ${AVISO_PRAZO_LEITURA}`
      );
    } catch {
      setErroEnvio(
        "Não foi possível registrar agora. Verifique seu saldo e tente novamente."
      );
    } finally {
      processandoLoteRef.current = false;
      setProcessandoLote(false);
    }
  }, [servicoAtual, registrarUso, perfil]);

  const solicitarProtocolo = useCallback(() => {
    if (processandoProtocoloRef.current) return;
    if (estadoTrilha.camposPendentes.length > 0) {
      const nomes = estadoTrilha.camposPendentes.map((c) => c.label).join(", ");
      setErroEnvio(`Preencha os campos obrigatórios antes da ação: ${nomes}.`);
      return;
    }
    setErroEnvio(null);
    setConfirmacaoProtocolo(true);
  }, [estadoTrilha.camposPendentes]);

  const cancelarConfirmacaoProtocolo = useCallback(() => {
    setConfirmacaoProtocolo(false);
    setErroEnvio(null);
  }, []);

  const protocolarOuConsultar = useCallback(async () => {
    if (processandoProtocoloRef.current) return;

    processandoProtocoloRef.current = true;
    setProcessandoProtocolo(true);
    setConfirmacaoProtocolo(false);
    setErroEnvio(null);

    const codigoServico = resolverCodigoBackendServico(servicoAtual);
    const protocoloRef = (valoresServico.protocolo_anterior || "").trim();

    try {
      const res =
        finalidadeAcao === "acompanhamento" && protocoloRef
          ? await aposenteiApiUnificada.consultarStatusAcaoServico(
              casoId,
              codigoServico,
              protocoloRef,
              finalidadeAcao
            )
          : await aposenteiApiUnificada.protocolarAcaoServico(
              casoId,
              codigoServico,
              {
                finalidade: finalidadeAcao,
                dados_informados: valoresServico,
                modo_conducao: modoEfetivo,
                idempotency_key: gerarChaveIdempotencia(),
              }
            );

      setProtocoloPorSlug((prev) => ({
        ...prev,
        [servicoAtual.slug]: res,
      }));
      registrarUso(perfil, servicoAtual.slug);
      setStatusAcao(
        `Protocolo ${res.protocolo_recibo} · Status: ${res.status_atual}.`
      );
    } catch (erro) {
      let motivo = "";
      if (erro instanceof Error && erro.message) {
        try {
          const d = JSON.parse(erro.message) as { texto?: string };
          motivo = String(d?.texto || "");
        } catch {
          motivo = /^[A-Za-z_]+$/.test(erro.message) ? "" : erro.message;
        }
      }
      setProtocoloPorSlug((prev) => {
        if (!(servicoAtual.slug in prev)) return prev;
        const proximo = { ...prev };
        delete proximo[servicoAtual.slug];
        return proximo;
      });
      setErroEnvio(
        motivo && /protocolo/i.test(motivo)
          ? motivo
          : `A ação não foi concluída no servidor. Nenhum protocolo foi gerado. ${motivo || "Verifique a conexão e tente novamente."}`
      );
    } finally {
      processandoProtocoloRef.current = false;
      setProcessandoProtocolo(false);
    }
  }, [
    servicoAtual,
    valoresServico,
    finalidadeAcao,
    casoId,
    modoEfetivo,
    registrarUso,
    perfil,
  ]);

  const selecionarServicoPorSlug = useCallback(
    (slugAlvo: string) => {
      const encontrado = buscarServicoPorSlug(slugAlvo);
      if (!encontrado) return;

      setErroEnvio(null);
      setConfirmacaoProtocolo(false);
      setSlugSelecionado(encontrado.slug);

      const temDadosSalvos = Object.values(
        valoresPorSlug[encontrado.slug] || {}
      ).some((v) => String(v || "").trim().length > 0);

      setEtapaAtiva(
        ritmo === "ativo" && temDadosSalvos ? "meio" : "inicio"
      );
      setChecklistPorSlug((prev) => ({ ...prev, [encontrado.slug]: {} }));
      setPendenciaCriticaPorSlug((prev) => ({
        ...prev,
        [encontrado.slug]: false,
      }));
      setStatusAcao(`${encontrado.nome} selecionado.`);
    },
    [ritmo, valoresPorSlug]
  );

  // ao tocar em Selecionar, a tela desce até a trilha do serviço escolhido (no celular a trilha fica abaixo da lista)
  const rolagemRef = useRef<{ scrollTo: (o: { y: number; animated: boolean }) => void } | null>(null);
  const trilhaYRef = useRef(0);
  const areaYRef = useRef(0);
  const colunaTrilhaRef = useRef<unknown>(null);
  const rolouInicialRef = useRef(false);
  const trilhaAoTopo = useCallback(() => {
    const no = colunaTrilhaRef.current as unknown as { scrollTo?: (o: { top: number }) => void } | null;
    no?.scrollTo?.({ top: 0 });
  }, []);
  const selecionarServico = useCallback(
    (item: ServicoAposenteiItem) => {
      selecionarServicoPorSlug(item.slug);
      setVista(null);
      if (isLayoutWeb) trilhaAoTopo();
      if (!isLayoutWeb) {
        requestAnimationFrame(() =>
          rolagemRef.current?.scrollTo({ y: Math.max(0, areaYRef.current + trilhaYRef.current - spacing.sm), animated: true })
        );
      }
    },
    [selecionarServicoPorSlug, isLayoutWeb, trilhaAoTopo]
  );

  const selecionarAtalhoFrequente = useCallback(
    (at: { slug: string; nome: string; rota: Href }) => {
      const encontrado = buscarServicoPorSlug(at.slug);
      if (!encontrado) return;

      setErroEnvio(null);
      setConfirmacaoProtocolo(false);
      setSlugSelecionado(encontrado.slug);
      setEtapaAtiva("inicio");
      registrarUso(perfil, encontrado.slug);
      router.push(at.rota);
    },
    [registrarUso, perfil, router]
  );

  // ao mudar de etapa no celular, volta ao topo da trilha para o indicador de etapas ficar à vista
  const etapaAnteriorRef = useRef(etapaAtiva);
  const montadoEmRef = useRef(0);
  useEffect(() => { montadoEmRef.current = Date.now(); }, []);
  useEffect(() => {
    if (etapaAnteriorRef.current === etapaAtiva) return;
    etapaAnteriorRef.current = etapaAtiva;
    if (Date.now() - montadoEmRef.current < 2500) return;  // etapa restaurada ao abrir: não rola a tela (o catálogo fica visível)
    if (isLayoutWeb) trilhaAoTopo();
    if (!isLayoutWeb) {
      requestAnimationFrame(() =>
        rolagemRef.current?.scrollTo({ y: Math.max(0, areaYRef.current + trilhaYRef.current - spacing.sm), animated: true })
      );
    }
  }, [etapaAtiva, isLayoutWeb, trilhaAoTopo]);

  const navegarEtapa = useCallback((alvo: EtapaTrilha) => {
    setErroEnvio(null);
    setConfirmacaoProtocolo(false);
    setEtapaAtiva(alvo);
  }, []);

  const avancarEtapa = useCallback(
    (proxima: EtapaTrilha) => {
      if (proxima !== "inicio" && estadoTrilha.camposPendentes.length > 0) {
        const nomesPendentes = estadoTrilha.camposPendentes
          .map((c) => c.label)
          .join(", ");
        setErroEnvio(
          `Preencha os campos obrigatórios antes de avançar: ${nomesPendentes}.`
        );
        return;
      }
      // sequência: depois do Início vêm Tempo e Salários (previdenciário) antes dos Dados complementares
      if (etapaAtiva === "inicio" && proxima === "meio" && (perfil === "consumidor" || perfil === "escritorio_advogado")) setVista("periodos");
      void persistirTrilha(
        proxima,
        false,
        valoresServico,
        checklistServico,
        modoEfetivo
      );
    },
    [
      estadoTrilha.camposPendentes,
      persistirTrilha,
      valoresServico,
      checklistServico,
      modoEfetivo,
      etapaAtiva,
      perfil,
    ]
  );

  const mudarRitmo = useCallback((novoRitmo: RitmoUsuario) => {
    setRitmo(novoRitmo);
  }, []);

  const alterarCampoInicio = useCallback(
    (key: string, val: string) => {
      setValoresPorSlug((prev) => ({
        ...prev,
        [servicoAtual.slug]: {
          ...(prev[servicoAtual.slug] || {}),
          [key]: val,
        },
      }));
    },
    [servicoAtual.slug]
  );

  const alternarChecklistItem = useCallback(
    (itemTexto: string) => {
      setChecklistPorSlug((prev) => {
        const atualMapa = prev[servicoAtual.slug] || {};
        return {
          ...prev,
          [servicoAtual.slug]: {
            ...atualMapa,
            [itemTexto]: !atualMapa[itemTexto],
          },
        };
      });
    },
    [servicoAtual.slug]
  );

  const alternarPendenciaCritica = useCallback(() => {
    // Bloqueio vindo do servidor (motivos listados) só sai corrigindo os vínculos, nunca pelo botão.
    if (motivosParecer.length) return;
    setPendenciaCriticaPorSlug((prev) => ({
      ...prev,
      [servicoAtual.slug]: !prev[servicoAtual.slug],
    }));
  }, [servicoAtual.slug, motivosParecer.length]);

  const abrirRotaServico = useCallback(
    (item: ServicoAposenteiItem) => {
      registrarUso(perfil, item.slug);
      const destino = caminhoParaSuperficie(
        item.rotaApp,
        item.rotaWeb,
        isWeb
      );
      router.push(destino);
    },
    [registrarUso, perfil, isWeb, router]
  );

  const concluirEtapaServico = useCallback(() => {
    if (!estadoTrilha.podeConcluir) return;
    void persistirTrilha(
      "fim",
      true,
      valoresServico,
      checklistServico,
      modoEfetivo
    );
  }, [
    estadoTrilha.podeConcluir,
    persistirTrilha,
    valoresServico,
    checklistServico,
    modoEfetivo,
  ]);

  return (
    <View style={styles.root} testID="aposentei-tela-servicos-trilha">
      <ScreenHeader
        title="Serviços"
        noBack={!router.canGoBack()}
        acao={{
          texto: "Escritório",
          icone: "briefcase-outline",
          testID: "modificado-ir-escritorio",
          onPress: () => router.push(CAMINHOS_ROTAS.escritorio),
        }}
      />
      <ScrollView
        ref={rolagemRef as never}
        contentContainerStyle={[
          styles.scroll,
          { paddingBottom: insets.bottom + spacing.xl },
        ]}
      >
        {!jaPossuiContaCadastrada ? (
          <MarcaAposenteiCompacta rotulo="Entrar no sistema" onIrSistema={() => router.push("/(auth)/pin" as Href)} />
        ) : null}

        <CartaoProgresso
          caminho={servicoAtual.caminho}
          percentual={estadoTrilha.percentual}
          ritmo={ritmo}
          atalhosFrequentes={atalhosFrequentes}
          slugSelecionado={servicoAtual.slug}
          onSelecionarRitmo={mudarRitmo}
          onSelecionarAtalhoFrequente={selecionarAtalhoFrequente}
        />

        <View
          style={[
            styles.areaPrincipal,
            isLayoutWeb && styles.areaPrincipalWeb,
          ]}
          onLayout={(e) => { areaYRef.current = e.nativeEvent.layout.y; }}
        >
          <View style={isLayoutWeb ? styles.colunaEsquerdaWeb : undefined}>
            <BlocosServicosPorFinalidade
              perfil={perfil}
              busca={busca}
              apenasDoPerfil={apenasDoPerfil}
              blocosAgrupados={blocosAgrupados}
              slugSelecionado={servicoAtual.slug}
              isLayoutWeb={isLayoutWeb}
              onSelecionarPerfil={setPerfil}
              onChangeBusca={setBusca}
              onAlternarEscopo={() => setApenasDoPerfil((v) => !v)}
              onSelecionarServico={selecionarServico}
              onAbrirRotaServico={abrirRotaServico}
            />
          </View>

          <View
            style={isLayoutWeb ? styles.colunaDireitaWeb : undefined}
            testID="trilha-coluna"
            ref={colunaTrilhaRef as never}
            onLayout={(e) => {
              trilhaYRef.current = e.nativeEvent.layout.y;
              // aberto a partir de um serviço tocado: desce direto ao preenchimento (uma vez)
              if (servicoInicial && !rolouInicialRef.current && !isLayoutWeb) {
                rolouInicialRef.current = true;
                setTimeout(() => rolagemRef.current?.scrollTo({ y: Math.max(0, areaYRef.current + trilhaYRef.current - spacing.sm), animated: true }), 350);
              }
            }}
          >
            <CartaoTrilha
              casoId={casoId}
              servicoAtual={servicoAtual}
              perfil={perfil}
              finalidadeAcao={finalidadeAcao}
              acaoFiscal={acaoFiscal}
              etapaAtiva={etapaAtiva}
              modoConducao={modoEfetivo}
              valoresServico={valoresServico}
              checklistServico={checklistServico}
              pendenciaCritica={pendenciaCritica}
              motivosParecer={motivosParecer}
              confirmacaoProtocolo={confirmacaoProtocolo}
              resultadoProtocolo={resultadoProtocolo}
              planos={planos}
              regrasLote={regrasLote}
              saldoCreditos={saldoCreditos}
              salvando={salvando}
              processandoLote={processandoLote}
              processandoProtocolo={processandoProtocolo}
              erroEnvio={erroEnvio}
              statusAcao={statusAcao}
              estadoTrilha={estadoTrilha}
              onSelecionarFinalidade={setFinalidadeAcao}
              onSelecionarAcaoFiscal={setAcaoFiscal}
              onNavegarEtapa={navegarEtapa}
              onAvancarEtapa={avancarEtapa}
              onChangeModo={setModoEscritorio}
              onChangeCampo={alterarCampoInicio}
              onToggleChecklist={alternarChecklistItem}
              onTogglePendenciaCritica={alternarPendenciaCritica}
              onExecutarLeituraOuAto={executarLeituraOuAto}
              onSolicitarProtocolo={solicitarProtocolo}
              onCancelarConfirmacaoProtocolo={cancelarConfirmacaoProtocolo}
              onConfirmarEnvioProtocolo={protocolarOuConsultar}
              onConcluirServico={concluirEtapaServico}
              vista={vista}
              onIrEtapa={(id) => {
                if (id === "fim" && vista === "painel") { setVista(null); avancarEtapa("fim"); }  // Resumo do caso → serviço: grava o avanço
                else if (id === "inicio" || id === "meio" || id === "fim") { setVista(null); navegarEtapa(id); }
                else setVista(id);
                trilhaAoTopo();
              }}
            />
            {servicoAtual.apuracaoTetoDocumental && fonteIndices ? (
              <Text testID="trilha-indices-auto" style={{ fontSize: fontSize.sm, color: colors.onSurface, backgroundColor: colors.warningContainer, padding: spacing.sm, borderRadius: radius.md, overflow: "hidden" }}>
                💡 {fonteIndices} Você pode corrigir os valores; o que digitar não é trocado.
              </Text>
            ) : null}
            {casoId !== "meu-caso" ? (
              <IntegraNaTrilha casoId={casoId} codigo={resolverCodigoBackendServico(servicoAtual)} />
            ) : null}
          </View>
        </View>
      </ScrollView>
    </View>
  );
}

export const AposenteiAppCompletoScreen = AposenteiTelaServicosTrilha;
export const AposenteiAppFinalCorrigidoScreen = AposenteiTelaServicosTrilha;
export const AposenteiAppPassoAPassoCompletoScreen = AposenteiTelaServicosTrilha;
export const AposenteiAppModificadoScreen = AposenteiTelaServicosTrilha;
export default AposenteiTelaServicosTrilha;

// ============================================================================
// 5. ESTILOS
// ============================================================================

const styles = StyleSheet.create({
  root: { flex: 1, backgroundColor: colors.surfaceSecondary },
  scroll: {
    padding: spacing.md,
    gap: spacing.md,
    width: "100%",
  },
  areaPrincipal: { gap: spacing.md },
  areaPrincipalWeb: {
    flexDirection: "row",
    alignItems: "flex-start",
    gap: spacing.md,
  },
  colunaEsquerdaWeb: { flex: 1, minWidth: 0 },  // computador: 50% escolha do serviço, 50% trilha
  // no computador a trilha acompanha a rolagem da lista (fica sempre à vista ao lado)
  colunaDireitaWeb: {
    flex: 1,
    minWidth: 0,
    // trilha mais alta que a tela rola dentro da própria coluna (título e botões sempre alcançáveis)
    ...(Platform.OS === "web"
      ? ({ position: "sticky", top: spacing.md, maxHeight: "calc(100vh - 96px)", overflowY: "auto" } as object)
      : null),
  },

  faixaTopoWeb: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 12,
    paddingVertical: 10,
    paddingHorizontal: 14,
    borderRadius: radius.md,
    backgroundColor: "#142238",
  },
  marcaLinha: { flexDirection: "row", alignItems: "center", gap: 10 },
  seloAmarelo: {
    width: 30,
    height: 30,
    borderRadius: 8,
    backgroundColor: "#FFC928",
    alignItems: "center",
    justifyContent: "center",
  },
  seloTexto: { color: "#142238", fontSize: 16, fontWeight: "900" },
  marcaNome: {
    color: "#FFFFFF",
    fontSize: 16,
    fontWeight: "800",
    letterSpacing: 0.3,
  },
  marcaEiAmarelo: { color: "#FFC928" },
  btnEntrarAmarelo: {
    minHeight: 44,
    justifyContent: "center",
    backgroundColor: "#FFC928",
    paddingHorizontal: 14,
    paddingVertical: 8,
    borderRadius: radius.sm,
  },
  btnEntrarAmareloTxt: {
    color: "#142238",
    fontSize: 13,
    fontWeight: "800",
  },

  cardSutil: {
    gap: spacing.sm,
    padding: spacing.md,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  topoFlex: {
    flexDirection: "row",
    justifyContent: "space-between",
    alignItems: "center",
    gap: 8,
    flexWrap: "wrap",
  },
  caminhoTexto: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.brandPrimary,
    flex: 1,
  },
  pctBadge: { fontSize: 13, fontWeight: "800", color: colors.brandPrimary },
  perfilAtivoBadge: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.onSurface,
    backgroundColor: colors.surfaceSecondary,
    paddingHorizontal: 10,
    paddingVertical: 3,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.border,
  },

  barraFundo: {
    height: 8,
    borderRadius: radius.pill,
    backgroundColor: colors.surfaceTertiary,
    overflow: "hidden",
  },
  barraFill: { height: "100%", backgroundColor: colors.brandPrimary },

  ritmoLinha: { flexDirection: "row", gap: spacing.xs },
  ritmoBtn: {
    flex: 1,
    minHeight: 48,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.border,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: 8,
    backgroundColor: colors.surfaceSecondary,
  },
  ritmoBtnOn: {
    backgroundColor: colors.brandPrimary,
    borderColor: colors.brandPrimary,
  },
  ritmoTxt: {
    textAlign: "center",
    fontSize: fontSize.sm,
    fontWeight: "700",
    color: colors.onSurface,
  },
  ritmoTxtOn: { color: colors.onBrandPrimary },

  finalidadeBox: {
    gap: 6,
    padding: spacing.sm,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceSecondary,
    borderWidth: 1,
    borderColor: colors.border,
  },
  finalidadeGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: 6,
  },
  finalidadeChip: {
    minHeight: 44,
    justifyContent: "center",
    paddingHorizontal: 10,
    paddingVertical: 7,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  finalidadeChipOn: {
    backgroundColor: colors.brandPrimary,
    borderColor: colors.brandPrimary,
  },
  finalidadeTxt: {
    fontSize: 12,
    fontWeight: "700",
    color: colors.onSurface,
  },
  finalidadeTxtOn: {
    color: colors.onBrandPrimary,
  },
  finalidadeResumo: {
    fontSize: 12,
    color: colors.muted,
    lineHeight: 17,
  },

  atalhosBox: {
    gap: 6,
    padding: spacing.sm,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceSecondary,
    borderWidth: 1,
    borderColor: colors.border,
  },
  labelSecundario: {
    fontSize: fontSize.sm,
    fontWeight: "700",
    color: colors.onSurface,
  },
  atalhosRow: { flexDirection: "row", gap: 8 },
  atalhoChip: {
    minHeight: 44,
    justifyContent: "center",
    paddingHorizontal: 12,
    paddingVertical: 7,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  atalhoChipOn: {
    backgroundColor: colors.brandPrimary,
    borderColor: colors.brandPrimary,
  },
  atalhoTxt: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.onSurface,
  },
  atalhoTxtOn: { color: colors.onBrandPrimary },

  tituloSecao: {
    fontSize: fontSize.lg,
    fontWeight: "800",
    color: colors.onSurface,
  },
  perfisGrid: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: spacing.xs,
  },
  perfilCard: {
    flex: 1,
    minWidth: 190,
    padding: spacing.sm,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surfaceSecondary,
    gap: 3,
  },
  perfilCardOn: {
    borderColor: colors.brandPrimary,
    backgroundColor: colors.brandTertiary,
  },
  perfilNome: {
    fontSize: fontSize.base,
    fontWeight: "800",
    color: colors.onSurface,
  },
  perfilNomeOn: { color: colors.brandPrimary },
  perfilFoco: { fontSize: 13, color: colors.muted, lineHeight: 18 },

  filtroLinha: {
    flexDirection: "row",
    gap: spacing.xs,
    alignItems: "center",
  },
  buscaInput: {
    flex: 1,
    minWidth: 0,
    minHeight: 44,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.sm,
    paddingHorizontal: spacing.sm,
    fontSize: fontSize.base,
    color: colors.onSurface,
    backgroundColor: colors.surface,
  },
  filtroBtn: {
    minHeight: 44,
    paddingHorizontal: spacing.md,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.brandPrimary,
    justifyContent: "center",
    alignItems: "center",
    backgroundColor: colors.surface,
  },
  filtroBtnTxt: {
    fontSize: fontSize.sm,
    fontWeight: "800",
    color: colors.brandPrimary,
  },

  gruposStack: { gap: spacing.sm },
  grupoCaixa: {
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    overflow: "hidden",
  },
  grupoCabecalho: {
    flexDirection: "row",
    alignItems: "center",
    justifyContent: "space-between",
    gap: 8,
    minHeight: 64,
    padding: spacing.md,
    backgroundColor: colors.surfaceSecondary,
  },
  grupoTitulo: {
    fontSize: fontSize.lg,
    fontWeight: "800",
    color: colors.onSurface,
  },
  grupoSub: { fontSize: fontSize.sm, color: colors.muted },
  grupoDireita: { flexDirection: "row", alignItems: "center", gap: 6 },
  grupoQtd: {
    fontSize: 13,
    fontWeight: "800",
    color: colors.brandPrimary,
    backgroundColor: colors.surface,
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: radius.pill,
    borderWidth: 1,
    borderColor: colors.border,
  },

  gradeServicos: { padding: spacing.sm, gap: spacing.xs },
  gradeServicosWeb: {
    flexDirection: "row",
    flexWrap: "wrap",
    gap: spacing.xs,
  },
  blocoServicoCard: {
    gap: 6,
    padding: spacing.sm,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  blocoServicoCardWeb: { width: "49%" },
  blocoServicoCardAtivo: {
    borderColor: colors.brandPrimary,
    backgroundColor: colors.surfaceSecondary,
  },
  servicoTitulo: {
    fontSize: fontSize.base,
    fontWeight: "800",
    color: colors.onSurface,
    flex: 1,
  },
  tagBaseSutil: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.onSurface,
    backgroundColor: colors.surfaceTertiary,
    paddingHorizontal: 8,
    paddingVertical: 2,
    borderRadius: radius.pill,
  },
  servicoResumo: {
    fontSize: fontSize.sm,
    color: colors.onSurface,
    lineHeight: 19,
  },
  servicoPerfis: {
    fontSize: 13,
    color: colors.muted,
    fontWeight: "600",
  },
  rodapeBlocoCard: {
    flexDirection: "row",
    justifyContent: "flex-end",
    gap: 8,
    marginTop: 4,
  },
  btnMiniNeutro: {
    minHeight: 44,
    justifyContent: "center",
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surface,
  },
  btnMiniNeutroTxt: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.onSurface,
  },
  btnMiniEscuro: {
    minHeight: 44,
    justifyContent: "center",
    flexDirection: "row",
    alignItems: "center",
    gap: 4,
    paddingHorizontal: 10,
    paddingVertical: 6,
    borderRadius: radius.sm,
    backgroundColor: colors.brandPrimary,
  },
  btnMiniEscuroTxt: {
    fontSize: 13,
    fontWeight: "800",
    color: colors.onBrandPrimary,
  },

  metaProgresso: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.muted,
  },
  modoBox: { gap: 6 },
  passosCaixa: {
    gap: 6,
    padding: spacing.sm,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceSecondary,
    borderWidth: 1,
    borderColor: colors.border,
  },
  passosTitulo: {
    fontSize: fontSize.sm,
    fontWeight: "800",
    color: colors.onSurface,
  },
  passoDetalhe: { fontSize: 13, color: colors.muted, lineHeight: 18 },

  motorCaixa: {
    gap: 4,
    padding: spacing.sm,
    borderRadius: radius.sm,
    backgroundColor: colors.brandTertiary,
    borderWidth: 1,
    borderColor: colors.brandPrimary,
  },
  motorTitulo: {
    fontSize: 13,
    fontWeight: "800",
    color: colors.brandPrimary,
  },
  motorLinha: {
    fontSize: 13,
    fontWeight: "600",
    color: colors.onSurface,
    lineHeight: 18,
  },
  motorPrazo: {
    fontSize: 12,
    fontWeight: "700",
    color: colors.success,
  },

  leituraCaixa: {
    gap: 4,
    padding: spacing.sm,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceSecondary,
    borderWidth: 1,
    borderColor: colors.border,
  },
  leituraTitulo: {
    fontSize: 13,
    fontWeight: "800",
    color: colors.onSurface,
  },
  leituraLinha: {
    fontSize: 13,
    color: colors.muted,
    lineHeight: 18,
  },
  leituraDestaque: {
    fontWeight: "700",
    color: colors.onSurface,
  },

  confirmacaoCaixa: {
    gap: 6,
    padding: spacing.sm,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceSecondary,
    borderWidth: 1,
    borderColor: colors.brandPrimary,
  },
  confirmacaoTitulo: {
    fontSize: 13,
    fontWeight: "800",
    color: colors.onSurface,
  },
  confirmacaoLinha: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.brandPrimary,
  },
  confirmacaoRessalva: {
    fontSize: 12,
    color: colors.onSurface,
    lineHeight: 17,
  },

  protocoloCaixa: {
    gap: 4,
    padding: spacing.sm,
    borderRadius: radius.sm,
    backgroundColor: colors.brandTertiary,
    borderWidth: 1,
    borderColor: colors.brandPrimary,
  },
  protocoloTitulo: {
    fontSize: 13,
    fontWeight: "800",
    color: colors.brandPrimary,
  },
  protocoloStatus: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.onSurface,
  },
  protocoloLinha: {
    fontSize: 12,
    color: colors.onSurface,
    lineHeight: 17,
  },

  etapasBloco: {
    gap: spacing.xs,
    paddingVertical: spacing.sm,
    paddingHorizontal: spacing.sm,
    borderRadius: radius.md,
    backgroundColor: colors.surfaceSecondary,
    marginVertical: spacing.xs,
  },
  etapasRotulo: { fontSize: 12, fontWeight: "800", color: colors.muted, textTransform: "uppercase", letterSpacing: 0.5 },
  etapasLinha: { flexDirection: "row", alignItems: "flex-start" },
  balaoCampo: { gap: 6, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface, alignSelf: "stretch" },
  autoDoc: { gap: spacing.xs, padding: spacing.sm, borderRadius: radius.md, borderWidth: 1, borderColor: colors.border, backgroundColor: colors.surface },
  etapaItem: { alignItems: "center", gap: 4, width: 116, minHeight: 44 },
  etapaTraco: { flex: 1, height: 2, marginTop: 15, backgroundColor: colors.border },
  etapaTracoOn: { backgroundColor: colors.brandPrimary },
  etapaBola: {
    width: 32,
    height: 32,
    borderRadius: 16,
    borderWidth: 2,
    borderColor: colors.border,
    backgroundColor: colors.surface,
    alignItems: "center",
    justifyContent: "center",
  },
  etapaBolaOn: { backgroundColor: colors.brandPrimary, borderColor: colors.brandPrimary },
  etapaBolaAtual: { borderColor: colors.brandTertiary, borderWidth: 3 },
  etapaBolaTxt: { fontSize: 13, fontWeight: "800", color: colors.muted },
  etapaBolaTxtOn: { color: colors.onBrandPrimary },
  etapaNome: { fontSize: 12, fontWeight: "700", color: colors.muted },
  etapaNomeOn: { color: colors.onSurface, fontWeight: "800" },
  btnPeriodos: {
    minHeight: 48,
    justifyContent: "center",
    paddingHorizontal: spacing.md,
    marginTop: spacing.sm,
    borderRadius: radius.md,
    borderWidth: 1,
    borderColor: colors.brandPrimary,
    backgroundColor: colors.surface,
  },
  btnPeriodosTxt: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },
  etapaVoltar: { minHeight: 44, justifyContent: "center", alignSelf: "flex-start" },
  etapaVoltarTxt: { fontSize: fontSize.sm, fontWeight: "800", color: colors.brandPrimary },

  etapaPainel: { gap: spacing.sm, paddingTop: 4 },
  etapaDesc: {
    fontSize: fontSize.sm,
    color: colors.onSurface,
    lineHeight: 20,
  },
  campoLabel: {
    fontSize: fontSize.sm,
    fontWeight: "700",
    color: colors.onSurface,
  },
  statusCampo: {
    fontSize: 13,
    fontWeight: "800",
    color: colors.warning,
  },
  statusCampoOk: { color: colors.success },
  input: {
    minHeight: 44,
    borderWidth: 1,
    borderColor: colors.border,
    borderRadius: radius.sm,
    paddingHorizontal: spacing.sm,
    fontSize: fontSize.base,
    color: colors.onSurface,
    backgroundColor: colors.surface,
  },
  inputPendente: { borderColor: colors.warning },
  avisoCampoApoio: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.warning,
    lineHeight: 18,
  },
  avisoNeutroDestaque: {
    padding: spacing.sm,
    borderRadius: radius.sm,
    backgroundColor: colors.brandTertiary,
    borderWidth: 1,
    borderColor: colors.border,
  },
  avisoNeutroTxt: {
    fontSize: fontSize.sm,
    fontWeight: "700",
    color: colors.onSurface,
  },

  infoPlanosUsuario: {
    fontSize: 13,
    color: colors.muted,
    lineHeight: 19,
  },
  btnSecundarioAcao: {
    minHeight: 42,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.brandPrimary,
    backgroundColor: colors.surfaceSecondary,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: spacing.md,
  },
  btnSecundarioAcaoTxt: {
    fontSize: fontSize.sm,
    fontWeight: "800",
    color: colors.brandPrimary,
  },

  checkItem: {
    flexDirection: "row",
    alignItems: "center",
    gap: 8,
    padding: spacing.sm,
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surfaceSecondary,
  },
  checkItemOn: {
    borderColor: colors.brandPrimary,
    backgroundColor: colors.brandTertiary,
  },
  checkTxt: {
    flex: 1,
    fontSize: fontSize.sm,
    fontWeight: "600",
    color: colors.onSurface,
  },
  toggleCritico: {
    padding: spacing.sm,
    minHeight: 48,
    justifyContent: "center",
    borderRadius: radius.sm,
    borderWidth: 1,
    borderColor: colors.border,
    backgroundColor: colors.surfaceSecondary,
  },
  toggleCriticoTxt: {
    fontSize: 13,
    fontWeight: "700",
    color: colors.onSurface,
  },

  alertaErro: {
    padding: spacing.sm,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceSecondary,
    borderWidth: 1,
    borderColor: colors.error,
  },
  alertaErroTxt: {
    fontSize: 13,
    fontWeight: "800",
    color: colors.error,
  },

  btnPrimario: {
    flexDirection: "row",
    gap: 6,
    minHeight: 46,
    borderRadius: radius.sm,
    backgroundColor: colors.brandPrimary,
    alignItems: "center",
    justifyContent: "center",
    paddingHorizontal: spacing.md,
  },
  btnDesabilitado: { backgroundColor: colors.muted },
  btnPrimarioTxt: {
    fontSize: fontSize.base,
    fontWeight: "800",
    color: colors.onBrandPrimary,
  },

  statusFeedback: {
    padding: spacing.sm,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceSecondary,
    borderWidth: 1,
    borderColor: colors.border,
  },
  statusFeedbackTxt: {
    fontSize: fontSize.sm,
    fontWeight: "700",
    color: colors.onSurface,
  },
  escopoCaixa: {
    padding: spacing.sm,
    borderRadius: radius.sm,
    backgroundColor: colors.surfaceSecondary,
    borderWidth: 1,
    borderColor: colors.border,
  },
  escopoTxt: {
    fontSize: 13,
    color: colors.onSurface,
    lineHeight: 19,
    fontWeight: "600",
  },
});