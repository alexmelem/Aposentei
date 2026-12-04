
## 01_catalogo
perfil | ordem | slug | nome | espaco_exigido | status_no_espaco | saida | etiqueta | componente_principal | compativel | observacao
consumidor | 1 | diagnostico-caso | Diagnóstico do meu caso | consumidor | liberado | completo | ET-03 | CartaoAcao | sim | gratuito, cria o espaço consumidor
consumidor | 2 | relatorio-caso | Relatório do meu caso | consumidor | liberado | completo | ET-03 | CartaoServico | sim | primeiro serviço pago
consumidor | 3 | relatorio-caso-especial | Relatório do meu caso mais atividade especial | consumidor | liberado | completo | ET-03 | CartaoServico | sim | inclui mapa de exposição
consumidor | 4 | revisao-beneficio | Análise guiada de revisão do benefício | consumidor | liberado | completo | ET-03 | CartaoServico | sim | usa as 13 hipóteses de revisão
consumidor | 5 | pagamento-nao-recebido | Análise guiada de pagamento não recebido | consumidor | liberado | completo | ET-03 | CartaoServico | sim | conferência por competência
consumidor | 6 | simulacao-beneficio | Simulação do meu benefício | consumidor | liberado | completo | ET-03 | CartaoServico | sim | sem promessa de resultado
consumidor | 7 | recurso-negativa | Recurso guiado contra a negativa do INSS | consumidor | liberado | completo | ET-03 | CartaoServico | sim | roteiro com faixa de modelo
consumidor | 8 | preparacao-pericia | Preparação para a perícia médica | consumidor | liberado | completo | ET-03 | CartaoServico | sim | guia com faixa de modelo
consumidor | 9 | acompanhamento-caso | Acompanhamento do meu caso | consumidor | liberado | nao_se_aplica | ET-03 | CartaoServico | sim | assinatura mensal sem crédito
escritorio | 1 | diagnostico-caso | Diagnóstico do caso | escritorio | liberado | completo | ET-04 | CartaoServico | sim | sem cobrança
escritorio | 2 | leitura-cnis | Leitura do CNIS | escritorio | liberado | completo | ET-04 | CartaoServico | sim | um crédito
escritorio | 3 | leitura-cnis-ppp | Leitura do CNIS e do PPP | escritorio | liberado | completo | ET-04 | CartaoServico | sim | cobre os 58 pontos do PPP
escritorio | 4 | correcao-vinculos | Correção guiada de vínculos | escritorio | liberado | completo | ET-04 | CartaoServico | sim | reaproveita leitura já paga
escritorio | 5 | simulacao-aposentadoria | Simulação de aposentadoria | escritorio | liberado | completo | ET-04 | CartaoServico | sim | 
escritorio | 6 | preparacao-pericia | Preparação para a perícia médica | escritorio | liberado | completo | ET-04 | CartaoServico | sim | 
escritorio | 7 | recurso-indeferimento | Recurso guiado de indeferimento | escritorio | liberado | completo | ET-04 | CartaoServico | sim | 
escritorio | 8 | peca-judicial-recurso | Peça judicial no recurso | escritorio | liberado | completo | ET-04 | CartaoServico | sim | exige registro da Ordem declarado
escritorio | 9 | acao-justica | Ação na Justiça | escritorio | liberado | completo | ET-04 | CartaoServico | sim | exige registro da Ordem declarado
escritorio | 10 | conferencia-carta | Conferência da carta de concessão | escritorio | liberado | completo | ET-04 | CartaoServico | sim | 
escritorio | 11 | conferencia-pagamento | Conferência de pagamento do benefício concedido | escritorio | liberado | completo | ET-04 | CartaoServico | sim | sete situações por competência
escritorio | 12 | requerimento-pagamento | Requerimento de pagamento não recebido | escritorio | liberado | completo | ET-04 | CartaoServico | sim | 
escritorio | 13 | analise-revisao | Análise de revisão do benefício concedido | escritorio | liberado | completo | ET-04 | CartaoServico | sim | reaproveita leitura já paga
escritorio | 14 | peticao-revisao | Petição de revisão | escritorio | liberado | completo | ET-04 | CartaoServico | sim | exige registro da Ordem declarado
escritorio | 15 | acompanhamento-caso | Acompanhamento do caso | escritorio | liberado | nao_se_aplica | ET-04 | CartaoServico | sim | sem cobrança
empresa | 1 | auditoria-exposicao | Auditoria de exposição ao risco por função | empresa | liberado | completo | ET-04 | CartaoServico | sim | exige CNPJ no espaço
empresa | 2 | mapa-auto-infracao | Mapa de auto de infração | empresa | liberado | completo | ET-04 | CartaoServico | sim | 
empresa | 3 | guia-orientacao-defesa | Guia de orientação para defesa administrativa | empresa | liberado | subsidio | ET-02 | CartaoServico | sim | decisão fechada, recebe etiqueta de subsídio
empresa | 4 | conferencia-evento-folha | Conferência entre evento declarado e folha | empresa | liberado | completo | ET-04 | CartaoServico | sim | 
empresa | 5 | mapa-envelhecimento | Mapa de envelhecimento do quadro | empresa | liberado | completo | ET-04 | CartaoServico | sim | 
empresa | 6 | diagnostico-passivo | Diagnóstico de passivo previdenciário | empresa | liberado | completo | ET-04 | CartaoServico | sim | 
contabil | 1 | conferencia-evento-folha | Conferência de evento e folha | contabil | liberado | completo | ET-01 | CartaoServico | sim | 
contabil | 2 | auditoria-exposicao | Risco por função | contabil | liberado | completo | ET-01 | CartaoServico | sim | quatro créditos acima de 50 funções
contabil | 3 | mapa-auto-infracao | Leitura do auto de infração | contabil | liberado | completo | ET-01 | CartaoServico | sim | dezoito pontos com prazo
contabil | 4 | conferencia-retencao | Conferência de retenção | contabil | liberado | completo | ET-01 | CartaoServico | sim | 
contabil | 5 | simulacao-desoneracao | Simulação de desoneração | contabil | liberado | completo | ET-01 | CartaoServico | sim | 
contabil | 6 | diagnostico-passivo | Passivo previdenciário | contabil | liberado | completo | ET-01 | CartaoServico | sim | 
contabil | 7 | mapa-envelhecimento | Idade do quadro | contabil | liberado | completo | ET-01 | CartaoServico | sim | 
contabil | 8 | conferencia-compensacao | Conferência de compensação | contabil | liberado | completo | ET-01 | CartaoServico | sim | 
contabil | 9 | tese-defensiva-auto | Tese para o auto de infração | contabil | liberado | subsidio | ET-02 | CartaoServico | sim | rótulo de defesa sem argumento redigido
contabil | 10 | guia-defesa-administrativa | Guia para a defesa | contabil | liberado | subsidio | ET-02 | CartaoServico | sim | 
contabil | 11 | mapa-tecnico-tempo-especial | Tempo especial por função | contabil | liberado | subsidio | ET-02 | CartaoServico | sim | não conclui enquadramento
contabil | 12 | revisao-beneficio-trabalhador | Revisão de benefício do trabalhador | escritorio | bloqueado | bloqueado |  | nenhum | sim | pertence ao espaço de casos de clientes
contabil | 13 | requerimento-beneficio-trabalhador | Requerimento de benefício do trabalhador | escritorio | bloqueado | bloqueado |  | nenhum | sim | ato do segurado
contabil | 14 | recurso-indeferimento-trabalhador | Recurso de negativa do trabalhador | escritorio | bloqueado | bloqueado |  | nenhum | sim | pertence ao espaço de casos de clientes
contabil | 15 | peca-judicial-recurso | Peça para a Justiça | escritorio | bloqueado | bloqueado |  | nenhum | sim | ato privativo de advogado
contabil | 16 | simulacao-aposentadoria-trabalhador | Simulação de aposentadoria do trabalhador | escritorio | bloqueado | bloqueado |  | nenhum | sim | direito do segurado
contabil | 17 | preparacao-pericia-trabalhador | Preparação para a perícia | escritorio | bloqueado | bloqueado |  | nenhum | sim | não é serviço da empresa

## 02_componentes
codigo | componente | o_que_recebe | onde_e_usado | limite_de_itens | regra_de_exibicao | status
C01 | CartaoAcao | caminho de decisão com título, linha de apoio e ação | início do consumidor | 3 | teto fixo | DEFINIDO
C02 | CartaoServico | serviço com nome, linha, preço ou crédito e etiqueta | vitrine, prateleira e catálogos |  | fixo por grupo | DEFINIDO
C03 | EtiquetaEstado | estado com palavra e cor | mapa de prova, conferência e listas |  | uma por item | DEFINIDO
C04 | EtiquetaEntrega | nível completo ou subsídio | catálogo contábil e lista de entregas |  | uma por cartão | DEFINIDO
C05 | LinhaCarteira | cliente, caso, etapa, prazo e crédito | carteira e painéis | 12 | teto fixo com paginação | DEFINIDO
C06 | FaixaPeriodo | período, função, agente, estado e rotas | mapa de prova | 8 | oito visíveis e oito por vez | DEFINIDO
C07 | FitaCompetencia | competência, situação, valor e documento | conferência de pagamento | 12 | doze visíveis e doze por vez | DEFINIDO
C08 | BlocoEntrega | resumo, cartão do documento e pendências | tela de entrega | 3 | teto fixo | DEFINIDO
C09 | BarraEtapa | etapa atual e total em texto | jornada e acompanhamento |  | uma por tela | DEFINIDO
C10 | CampoFormulario | uma pergunta com opções e estado | diagnóstico e formulários | 1 | uma pergunta por tela | DEFINIDO
C11 | AvisoEscopo | texto obrigatório antes da ação | entrega e documentos | 1 | obrigatório acima do botão | DEFINIDO
C12 | ListaExpansivel | itens visíveis com contagem do restante | todas as listas variáveis | 8 | oito visíveis e oito por vez | DEFINIDO

## 03_etiquetas
codigo | palavra | significado | cor | cor_hex | quando_exibe | quando_nao_exibe | rotulo_acessibilidade | status
ET-01 | completo | documento pronto para uso, sem faixa de modelo | segurado | #2E6F6A | serviço habilitado no catálogo contábil, confirmação e lista de entregas | consumidor, escritório e serviço bloqueado | entrega completa | DEFINIDO
ET-02 | subsídio | mapa ou documento de trabalho com faixa de modelo e apoio de advogado necessário | escritório | #B07D1A | serviço com restrição de saída, confirmação e lista de entregas | consumidor e serviço bloqueado | entrega como subsídio com faixa de modelo | DEFINIDO
ET-03 | preço | valor em real do serviço | destaque | #D0613A | cartão de serviço do consumidor e confirmação | escritório, contábil e empresa | preço do serviço | DEFINIDO
ET-04 | crédito | créditos consumidos pelo serviço | contabilidade | #4A3B6B | cartão de serviço do escritório, contábil e empresa | consumidor | créditos consumidos pelo serviço | DEFINIDO

## 04_rotas
ordem | metodo | rota | modulo | superficie | origem | severidade | cobertura | administrador | responsavel_tecnico | assistente | financeiro | leitor | regra_da_permissao
1 | POST | /acesso/solicitar-codigo | acesso | ambas | existente |  | especificado | permitido | permitido | permitido | permitido | permitido | sem espaço resolvido
2 | POST | /acesso/confirmar-codigo | acesso | ambas | existente |  | especificado | permitido | permitido | permitido | permitido | permitido | sem espaço resolvido
3 | POST | /acesso/encerrar-sessao | acesso | ambas | existente |  | especificado | permitido | permitido | permitido | permitido | permitido | sem espaço resolvido
4 | GET | /espacos | espaco | ambas | existente |  | especificado | permitido | permitido | permitido | permitido | permitido | apenas vínculos ativos
5 | POST | /espacos | espaco | ambas | existente |  | especificado | permitido | permitido | permitido | permitido | permitido | criador recebe administrador
6 | POST | /espacos/ativo | espaco | ambas | existente |  | especificado | permitido | permitido | permitido | permitido | permitido | exige vínculo ativo
7 | PATCH | /espacos/:id | espaco | site | existente |  | especificado | permitido | negado | negado | negado | negado | só administrador edita
8 | DELETE | /espacos/:id | espaco | site | existente |  | especificado | condicionado | negado | negado | negado | negado | sem caso aberto e confirmação por texto
9 | GET | /espacos/:id/vinculos | equipe | site | existente |  | especificado | permitido | permitido | negado | negado | negado | responsável técnico apenas lê
10 | POST | /espacos/:id/convites | equipe | site | existente |  | especificado | permitido | negado | negado | negado | negado | exige assento disponível
11 | POST | /convites/:token/aceite | equipe | site | existente |  | especificado | permitido | permitido | permitido | permitido | permitido | token de uso único por sete dias
12 | DELETE | /espacos/:id/vinculos/:id | equipe | site | existente |  | especificado | permitido | negado | negado | negado | negado | casos voltam ao administrador
13 | PATCH | /espacos/:id/vinculos/:id | equipe | site | existente |  | especificado | permitido | negado | negado | negado | negado | não remove o último administrador
14 | GET | /espacos/:id/plano | financeiro | site | existente |  | especificado | permitido | negado | negado | permitido | negado | financeiro lê sem alterar
15 | POST | /espacos/:id/plano | financeiro | site | existente |  | especificado | permitido | negado | negado | negado | negado | só administrador contrata
16 | GET | /espacos/:id/faturas | financeiro | site | existente |  | especificado | permitido | negado | negado | permitido | negado | financeiro não vê caso
17 | PATCH | /espacos/:id/marca | financeiro | site | existente |  | especificado | permitido | negado | negado | negado | negado | recurso de plano específico
18 | GET | /espacos/:id/auditoria | auditoria | site | existente |  | especificado | permitido | permitido | negado | negado | negado | responsável lê a própria equipe
19 | GET | /espacos/:id/clientes | clientes | site | existente |  | especificado | permitido | permitido | permitido | negado | permitido | financeiro nunca vê cliente
20 | POST | /espacos/:id/clientes | clientes | site | existente |  | especificado | permitido | permitido | permitido | negado | negado | leitor não cadastra
21 | PATCH | /espacos/:id/clientes/:id | clientes | site | existente |  | especificado | permitido | permitido | negado | negado | negado | assistente não altera cadastro
22 | GET | /espacos/:id/casos | casos | site | existente |  | especificado | permitido | permitido | permitido | negado | permitido | filtro de espaço na primeira cláusula
23 | POST | /espacos/:id/casos | casos | site | existente |  | especificado | permitido | permitido | permitido | negado | negado | associa responsável técnico
24 | GET | /casos/:id | casos | site | existente |  | especificado | permitido | permitido | permitido | negado | permitido | exige vínculo ativo no espaço do caso
25 | PATCH | /casos/:id | casos | site | existente |  | especificado | permitido | permitido | permitido | negado | negado | leitor não edita
26 | POST | /casos/:id/documentos | documentos | site | existente |  | especificado | permitido | permitido | permitido | negado | negado | registro com o espaço de origem
27 | GET | /casos/:id/documentos | documentos | site | existente |  | especificado | permitido | permitido | permitido | negado | permitido | leitor lê sem baixar
28 | POST | /casos/:id/servicos/:slug | servicos | site | existente |  | especificado | permitido | permitido | condicionado | negado | negado | assistente com revisão do responsável
29 | GET | /casos/:id/servicos | servicos | site | existente |  | especificado | permitido | permitido | permitido | negado | permitido | catálogo filtrado pelo tipo de espaço
30 | POST | /casos/:id/servicos/peca-judicial-recurso | servicos | site | existente |  | especificado | condicionado | condicionado | negado | negado | negado | exige registro da Ordem vigente
31 | POST | /casos/:id/servicos/acao-justica | servicos | site | existente |  | especificado | condicionado | condicionado | negado | negado | negado | exige registro da Ordem vigente
32 | POST | /casos/:id/servicos/peticao-revisao | servicos | site | existente |  | especificado | condicionado | condicionado | negado | negado | negado | exige registro da Ordem vigente
33 | GET | /casos/:id/entregas | entregas | site | existente |  | especificado | permitido | permitido | permitido | negado | permitido | entrega traz nível e faixa de modelo
34 | POST | /casos/:id/entregas/:id/baixar | entregas | site | existente |  | especificado | permitido | permitido | permitido | negado | condicionado | leitor só baixa com permissão expressa
35 | POST | /casos/:id/entregas/:id/assinar | entregas | site | existente |  | especificado | permitido | permitido | negado | negado | negado | assinatura exige registro declarado
36 | POST | /casos/:id/transferencia | transferencia | site | existente |  | especificado | permitido | permitido | negado | negado | negado | consentimento com escopo por documento
37 | GET | /base-normativa | base | site | existente |  | especificado | permitido | permitido | permitido | permitido | permitido | leitura para todos os papéis
38 | GET | /plataforma/carga | plataforma | site | existente |  | especificado | negado | negado | negado | negado | negado | papel de plataforma
39 | GET | /plataforma/operacao | plataforma | site | existente |  | especificado | negado | negado | negado | negado | negado | papel de plataforma
40 | POST | /app/diagnostico | diagnostico | app | ausente | Crítico | especificado | permitido | negado | negado | negado | negado | rota de aplicativo por sessão
41 | POST | /app/casos/:id/documentos | documentos | app | ausente | Crítico | especificado | permitido | negado | negado | negado | negado | cinco arquivos, vinte páginas, vinte megabytes
42 | POST | /app/casos/:id/leitura | leitura | app | ausente | Crítico | especificado | permitido | negado | negado | negado | negado | idempotente e exige serviço pago
43 | POST | /app/casos/:id/pagamento | pagamento | app | ausente | Crítico | especificado | permitido | negado | negado | negado | negado | valor do catálogo e idempotência
44 | GET | /app/casos/:id/entregas | entregas | app | ausente | Crítico | especificado | permitido | negado | negado | negado | negado | download por rota autenticada
45 | PATCH | /app/casos/:id/assinatura | assinatura | app | ausente | Alto | especificado | permitido | negado | negado | negado | negado | cancelamento em um toque
46 | POST | /app/transferencias/:token/aceite | transferencia | app | ausente | Alto | especificado | permitido | negado | negado | negado | negado | token de uso único por sete dias
47 | POST | /app/conta/exportacao | direitos | app | ausente | Alto | especificado | permitido | negado | negado | negado | negado | prazo de quinze dias
48 | GET | /painel | painel | site | ausente | Alto | especificado | permitido | permitido | permitido | negado | permitido | doze linhas na primeira dobra
49 | GET | /espacos/:id/entregas | entregas | site | ausente | Alto | especificado | permitido | permitido | permitido | negado | permitido | dez itens por vez com contagem
50 | GET | /espacos/:id/exposicao | painel | site | ausente | Alto | especificado | permitido | permitido | negado | negado | permitido | sem nome de trabalhador
51 | GET | /espacos/:id/funcoes | funcoes | site | ausente | Alto | especificado | permitido | permitido | permitido | negado | permitido | oito faixas antes de expandir
52 | GET | /espacos/:id/servicos | servicos | site | ausente | Alto | especificado | permitido | permitido | permitido | permitido | permitido | catálogo filtrado pelo tipo de espaço
53 | GET | /plataforma/escritorios | plataforma | site | ausente | Alto | especificado | negado | negado | negado | negado | negado | papel de plataforma
54 | GET | /plataforma/catalogo | plataforma | site | ausente | Alto | especificado | negado | negado | negado | negado | negado | papel de plataforma
55 | POST | /plataforma/base-normativa | plataforma | site | ausente | Alto | especificado | negado | negado | negado | negado | negado | papel de plataforma com confirmação por texto
56 | PATCH | /casos/:id/responsavel | casos | site | ausente | Médio | especificado | permitido | permitido | negado | negado | negado | exige registro declarado vigente
57 | POST | /casos/:id/fechamento | casos | site | ausente | Médio | especificado | permitido | permitido | negado | negado | negado | fechamento exige pendência zerada
58 | DELETE | /casos/:id/documentos/:id | documentos | site | ausente | Médio | especificado | permitido | permitido | condicionado | negado | negado | só antes da leitura ou com caso suspenso
59 | DELETE | /espacos/:id/clientes/:id | clientes | site | ausente | Baixo | especificado | permitido | negado | negado | negado | negado | recusa quando houver caso aberto
60 | POST | /estornos | estorno | ambas | ausente | Alto | especificado | permitido | negado | negado | permitido | negado | sete dias e comprovante obrigatório
61 | POST | /espacos/:id/creditos | financeiro | site | ausente | Médio | especificado | permitido | negado | negado | negado | negado | só administrador contrata
62 | GET | /app/casos/:id/pagamento/recibo | pagamento | app | ausente | Médio | especificado | permitido | negado | negado | negado | negado | emitido apenas para cobrança aprovada
63 | DELETE | /conta/dispositivos/:id | conta | ambas | ausente | Alto | especificado | permitido | permitido | permitido | permitido | permitido | rota de conta e não de espaço
64 | DELETE | /espacos/:id/convites/:id | equipe | site | ausente | Médio | especificado | permitido | negado | negado | negado | negado | cancelamento invalida o token
65 | POST | /conta/contato | conta | ambas | ausente | Médio | especificado | permitido | permitido | permitido | permitido | permitido | confirmação no contato atual e no novo
66 | POST | /app/casos/:id/transferencia | transferencia | app | ausente | Alto | especificado | permitido | negado | negado | negado | negado | consentimento com escopo e revogação
67 | POST | /casos/:id/convites | convites | site | ausente | Alto | especificado | permitido | permitido | negado | negado | negado | abre apenas o caso e nunca a carteira
68 | POST | /app/convites/:token/aceite | convites | app | ausente | Alto | especificado | permitido | negado | negado | negado | negado | acesso restrito ao caso e ao envio
69 | GET | /app/conta | conta | ambas | ausente | Médio | especificado | permitido | permitido | permitido | permitido | permitido | mesma identidade nas duas superfícies
70 | POST | /app/suporte/solicitacao | suporte | ambas | ausente | Médio | especificado | permitido | permitido | permitido | permitido | permitido | recebe o identificador de erro da tela
71 | PATCH | /app/avisos/preferencias | avisos | ambas | ausente | Médio | especificado | permitido | permitido | permitido | permitido | permitido | preferência por canal e por tipo
72 | GET | /app/planos | assinatura | app | nova | Crítico | especificado | permitido | negado | negado | negado | negado | preço obrigatório e crédito nunca aparece
73 | POST | /app/assinatura | assinatura | app | nova | Crítico | especificado | permitido | negado | negado | negado | negado | cria intenção, não cria caso
74 | POST | /app/assinatura/:id/pagamento | assinatura | app | nova | Crítico | especificado | permitido | negado | negado | negado | negado | valor do catálogo e idempotência
75 | GET | /app/assinatura/:id/pagamento | assinatura | app | nova | Crítico | especificado | permitido | negado | negado | negado | negado | seis estados de cobrança
76 | PATCH | /app/assinatura/:id | assinatura | app | nova | Crítico | especificado | permitido | negado | negado | negado | negado | cancelamento com efeito no ciclo
77 | GET | /espacos/:id/planos | assinatura | site | nova | Crítico | especificado | permitido | negado | negado | permitido | negado | leitura para administrador e financeiro
78 | POST | /espacos/:id/plano/pagamento | assinatura | site | nova | Crítico | especificado | permitido | negado | negado | negado | negado | só administrador contrata
79 | GET | /espacos/:id/plano/pagamento/:id | assinatura | site | nova | Crítico | especificado | permitido | negado | negado | permitido | negado | leitura para administrador e financeiro

## 05_papeis
papel | rotulo | escopo | pode_resumido | nao_pode_resumido | exige_registro | assina_entrega | ve_conteudo_de_caso | mexe_em_plano | status
administrador | Administrador | todo o espaço | Tudo no espaço, inclusive plano, equipe, fatura e encerramento | Não pode executar ato privativo sem registro declarado | condicional | sim | sim | sim | DEFINIDO
responsavel_tecnico | Responsável técnico | técnico e casos | Executar serviço, assinar entrega técnica e ver tudo do espaço | Não pode mexer em plano nem remover administrador | condicional | sim | sim | nao | DEFINIDO
assistente | Assistente | operação de casos | Executar serviço com revisão do responsável e ver tudo do espaço | Não pode assinar entrega, convidar nem alterar clientes | nao | nao | sim | nao | DEFINIDO
financeiro | Financeiro | plano e cobrança | Ver plano, faturas, consumo e pedir estorno | Não pode ver conteúdo de caso nem cliente | nao | nao | nao | nao | DEFINIDO
leitor | Leitor | leitura | Ver caso e entrega sem executar nada | Não pode executar, editar nem baixar sem permissão expressa | nao | nao | sim | nao | DEFINIDO

## 06_regras
ordem | regra | enunciado | efeito_na_autoridade | status
1 | Papel vem do vínculo | O papel nunca é aceito como entrada do cliente e é resolvido do vínculo ativo | A autoridade ignora parâmetro de papel e usa o vínculo | DEFINIDO
2 | Negado é recusa | Papel sem permissão recebe recusa genérica igual à de espaço inexistente | Corpo, status e texto idênticos nas duas recusas | DEFINIDO
3 | Condicionado é condição verificada | Permissão condicionada só passa com a condição verdadeira no servidor | A condição é conferida a cada requisição | DEFINIDO
4 | Ato privativo exige registro | As três rotas de ato privativo exigem registro declarado e vigente | Sem registro a resposta é recusa específica | DEFINIDO
5 | Financeiro não vê caso | Financeiro acessa plano, fatura, consumo e estorno e não acessa caso nem cliente | Rotas de caso e cliente recusam para financeiro | DEFINIDO
6 | Leitor não baixa por padrão | Leitor é interno, vê a entrega e baixa apenas com permissão expressa | A permissão é atributo do vínculo e não do papel | DEFINIDO
7 | Último administrador | O espaço não pode ficar sem administrador ativo | Remoção ou rebaixamento do último é recusado | DEFINIDO
8 | Plataforma é fora do espaço | Rotas de plataforma não pertencem a nenhum espaço | Os cinco papéis de espaço recebem recusa | DEFINIDO
9 | Aplicativo sem identificador de espaço | Toda rota /app resolve o espaço pela sessão | Varredura de contrato recusa rota /app com identificador de espaço | DEFINIDO
10 | Cobertura declarada | Toda rota tem cobertura especificado ou pendente declarada | Nenhuma rota fica sem classificação, e nesta versão todas são especificado | DEFINIDO
11 | Limite de espaços por conta | Uma conta pode ter até quatro espaços ativos, com qualquer combinação de tipo | A criação do quinto espaço é recusada com texto próprio | DEFINIDO
12 | Assinatura separada de serviço | Plano é assinatura e nunca passa pelo fluxo de caso | Nenhuma rota de assinatura cria caso ou usa rota de pagamento de caso | DEFINIDO

## 07_direitos
ordem | direito | canal | rota | prazo_em_dias | formato | o_que_nao_alcanca | status
1 | Confirmação de tratamento | ambas | /app/conta | 0 | texto em tela | Treinamento de modelo e dado agregado sem vínculo a titular | IMPLEMENTAR
2 | Acesso aos dados | ambas | /app/conta/exportacao | 15 | arquivo estruturado e PDF | Conteúdo de outros titulares e dado de outro espaço | IMPLEMENTAR
3 | Correção de dado incompleto | ambas | /app/conta | 5 | texto em tela | Campo que depende de conferência documental e dado de terceiro | IMPLEMENTAR
4 | Exportação e portabilidade | ambas | /app/conta/exportacao | 15 | arquivo compactado | Documento com prazo de guarda obrigatória e segredo de terceiro | IMPLEMENTAR
5 | Eliminação de dado desnecessário | ambas | /app/conta/exclusao | 15 | texto em tela e recibo | Registro fiscal de pagamento e documento de caso com prazo de guarda | IMPLEMENTAR
6 | Informação sobre compartilhamento | ambas | /app/conta/exportacao | 15 | texto em tela | Contrato comercial e dado sob sigilo de investigação | IMPLEMENTAR
7 | Revogação de consentimento | ambas | /app/conta | 5 | texto em tela | Tratamento com outra base legal como execução de contrato | IMPLEMENTAR
8 | Oposição a tratamento | ambas | /app/suporte/solicitacao | 15 | texto em tela | Tratamento obrigatório por lei e contrato em curso | IMPLEMENTAR
9 | Revisão de decisão automatizada | ambas | /app/suporte/solicitacao | 15 | texto em tela | Conclusão de mérito previdenciário que é ato de órgão público | IMPLEMENTAR
10 | Anonimização ou bloqueio | ambas | /app/suporte/solicitacao | 5 | texto em tela | Documento que instrui caso aberto e precisa permanecer para defesa | IMPLEMENTAR
11 | Informação sobre retenção | ambas | /app/conta | 0 | texto em tela | Alteração de prazo por ordem de autoridade | IMPLEMENTAR
12 | Reclamação e peticionamento | ambas | /app/suporte/solicitacao | 10 | texto em tela | Reclamação contra terceiro que não é operador do produto | IMPLEMENTAR

## 08_estados_pedido
ordem | estado | palavra_na_tela | quando_ocorre | prazo_em_dias | final | status
1 | recebido | Pedido recebido | Pedido de exportação e de exclusão |  | nao | IMPLEMENTAR
2 | em_verificacao | Confirmando sua identidade | Confirmação por código antes de qualquer entrega | 2 | nao | IMPLEMENTAR
3 | em_processamento | Preparando seus dados | Pacote em montagem |  | nao | IMPLEMENTAR
4 | pronto | Seus dados estão prontos | Pacote disponível para download | 15 | sim | IMPLEMENTAR
5 | entregue | Dados entregues | Download registrado |  | sim | IMPLEMENTAR
6 | recusado | Pedido não atendido | Motivo escrito com fundamento e caminho de reclamação |  | sim | IMPLEMENTAR
7 | cancelado | Pedido cancelado pelo titular | Cancelamento antes da execução |  | sim | IMPLEMENTAR
8 | expirado | Prazo encerrado | Prazo de quinze dias estourado |  | sim | IMPLEMENTAR

## 09_textos
grupo | codigo | situacao | texto | acao_primaria
acesso | ERR-ACESSO-01 | Código incorreto | Confira os seis dígitos e tente de novo. Restam 3 tentativas. | Tentar de novo
acesso | ERR-ACESSO-02 | Código expirado | Por segurança, cada código vale 10 minutos. Envie um novo. | Enviar novo código
acesso | ERR-ACESSO-03 | Tentativas excessivas | O código foi cancelado depois de 5 tentativas erradas. Sua conta não está bloqueada. Tente de novo em 15 minutos. | Usar outro contato
acesso | ERR-ACESSO-04 | Reenvio bloqueado | Você já pediu 3 códigos nesta hora. O próximo pode ser pedido em 12 minutos. | Voltar
acesso | ERR-ACESSO-05 | Falha no envio | O envio falhou do nosso lado. Nada foi cobrado e sua conta continua como estava. | Tentar de novo
acesso | ERR-ACESSO-06 | Contato inválido | Digite um e-mail completo, como nome@dominio.com, ou um celular com DDD. | Corrigir
recusa de espaco | TR-01 | Serviço de outro espaço | Este serviço roda no espaço de casos de clientes. Quer abrir esse espaço agora? | Abrir o espaço
recusa de espaco | TR-02 | Serviço do consumidor no site | Este serviço é do aplicativo. Abra o Aposentei no celular para continuar. | Abrir o aplicativo
recusa de espaco | TR-03 | Falta de CNPJ | Este serviço é da pessoa jurídica. Informe o CNPJ da empresa para continuar. | Informar CNPJ
recusa de espaco | TR-04 | Falta de registro declarado | Este serviço é ato privativo de advogado. Declare seu registro para continuar. | Declarar registro
recusa de espaco | TR-05 | Registro em contestação | Seu registro está em análise. Os serviços que dependem dele ficam suspensos até a conclusão. | Entendi
recusa de espaco | TR-06 | Convite de equipe expirado | Este convite expirou. Peça um novo convite ao administrador do escritório. | Entendi
recusa de espaco | TR-07 | Convite de outro contato | Este convite foi enviado para outro e-mail. Entre com o contato que recebeu o convite. | Entrar com outro contato
recusa de espaco | TR-08 | Transferência revogada | O acesso a este caso foi cancelado pelo titular. | Entendi
seletor | TS-01 | Ação de troca | Trocar de espaço. | Trocar
seletor | TS-02 | Título da lista | Seus espaços. | 
seletor | TS-03 | Ação de criação | Abrir outro espaço. | Abrir outro espaço
seletor | TS-04 | Marca do ativo | atual | 
seletor | TS-05 | Troca com formulário aberto | Você tem alterações não salvas. Trocar de espaço agora vai descartá-las. | Continuar aqui
seletor | TS-06 | Confirmação da troca | Trocar assim mesmo. | Trocar assim mesmo
seletor | TS-07 | Cancelamento da troca | Continuar aqui. | Continuar aqui
seletor | TS-08 | Espaço suspenso | Suspenso até regularizar a declaração de registro. | 
seletor | TS-09 | Vínculo encerrado | Seu acesso a este espaço foi encerrado pelo administrador. | Entendi
seletor | TS-10 | Convite pendente | Você foi convidado para o espaço Melem Advocacia. | Aceitar convite
seletor | TS-11 | Falha ao carregar | Não conseguimos carregar seus espaços. Tente de novo em alguns instantes. | Tentar de novo
seletor | TS-12 | Lista vazia | Você ainda não tem espaço de trabalho. Escolha um serviço para começar. | Escolher serviço
convite de cliente | TC-01 | Convite válido | Melem Advocacia pediu um documento para o caso 2026-014. | Enviar documento
convite de cliente | TC-02 | Convite expirado | Este convite expirou. Peça um novo ao escritório. | Entendi
convite de cliente | TC-03 | Convite revogado | O acesso a este envio foi cancelado pelo escritório. | Entendi
convite de cliente | TC-04 | Conflito de contato | Este convite foi enviado para outro e-mail. Entre com o contato que recebeu. | Entrar com outro contato
convite de cliente | TC-05 | Convite já usado | Este convite já foi usado. Um convite serve para um único envio. | Entendi
convite de cliente | TC-06 | Após o envio | Documento recebido. Você pode fechar esta tela. | Fechar
estorno | TE-01 | Falha técnica detectada | Não conseguimos concluir a leitura do seu documento. O valor será devolvido integralmente. | Acompanhar estorno
estorno | TE-02 | Documento não verificável | O documento enviado não permite leitura suficiente. Você pode enviar de novo, sem pagar outra vez, ou receber o valor de volta. | Enviar de novo
estorno | TE-03 | Consumo parcial | O serviço cobriu 90 dos 120 meses informados. A devolução é proporcional à parte não utilizada. | Ver memória de cálculo
estorno | TE-04 | Arrependimento | Você pode desistir em até 7 dias da compra e receber o valor integral. | Pedir estorno
estorno | TE-05 | Confirmação do estorno | Estorno solicitado. Você acompanha o andamento por aqui. | Acompanhar
estorno | TE-06 | Estorno aprovado | Estorno aprovado no valor de 197 reais. A devolução será feita para o mesmo meio de pagamento. | Acompanhar
estorno | TE-07 | Estorno concluído | Valor devolvido. O comprovante está disponível. | Ver comprovante
estorno | TE-08 | Estorno recusado | Não foi possível aprovar o estorno. Motivo: o serviço foi entregue dentro do período contratado. | Contestar
estorno | TE-09 | Contestação | Se você não concorda, pode contestar em até 30 dias. | Contestar
estorno | TE-10 | Estorno falhou | Não conseguimos devolver o valor. Confira o dado de pagamento ou fale com o suporte. | Atualizar dado
estorno | TE-11 | Prazo estourado | O prazo de devolução passou. Estamos escalando o caso e você será avisado da nova data. | Entendi
estorno | TE-12 | Recusa de nova cobrança | Existe um estorno em análise neste caso. Você poderá contratar de novo quando ele for concluído. | Entendi
avisos | TA-01 | Prazo em sete dias | O caso de {cliente} vence em 7 dias. | Abrir caso
avisos | TA-02 | Prazo em três dias | O caso de {cliente} vence em 3 dias. | Abrir caso
avisos | TA-03 | Prazo hoje | O prazo do caso de {cliente} é hoje. | Abrir caso
avisos | TA-04 | Prazo vencido | O prazo do caso de {cliente} venceu. | Abrir caso
avisos | TA-05 | Entrega pronta | A entrega do caso de {cliente} está pronta para baixar. | Baixar entrega
avisos | TA-06 | Leitura falhou | Não conseguimos ler o documento do caso {numero}. O valor será devolvido. | Acompanhar
avisos | TA-07 | Estorno concluído | Valor devolvido. O comprovante está disponível. | Ver comprovante
avisos | TA-08 | Convite expirado sem envio | Um convite de cliente expirou sem envio de documento. | Reenviar convite
leitura de documento | TL-01 | recebido | Documento recebido. | Enviar para leitura
leitura de documento | TL-02 | em_leitura | Lendo o documento. Você pode fechar e voltar depois. | Acompanhar
leitura de documento | TL-03 | lido | Leitura concluída. | Ver resultado
leitura de documento | TL-04 | interrompido | Documento interrompido. Envie uma página nova. | Enviar página
leitura de documento | TL-05 | nao_verificavel | Não deu para ler. Tire outra foto ou anexe o arquivo em PDF. | Enviar de novo
leitura de documento | TL-06 | falhou | A leitura não foi concluída. O valor será devolvido. | Acompanhar estorno

## 10_resumo
item | esperado | contagem | confere
Total de rotas | 79 |  | 
Rotas existentes | 39 |  | 
Rotas ausentes | 32 |  | 
Rotas novas de assinatura | 8 |  | 
Rotas de superfície site | 51 |  | 
Rotas de superfície app | 16 |  | 
Rotas de ambas as superfícies | 12 |  | 
Rotas com dado de negócio | 73 |  | 
Rotas sem dado de negócio | 6 |  | 
Rotas com cobertura especificada | 79 |  | 
Rotas com cobertura pendente | 0 |  | 
Rotas com severidade vazia | 39 |  | 
Rotas críticas | 13 |  | 
Rotas de severidade alta | 16 |  | 
Rotas de severidade média | 10 |  | 
Rotas de severidade baixa | 1 |  | 
Serviços no catálogo | 47 |  | 
Serviços do consumidor | 9 |  | 
Serviços do escritório | 15 |  | 
Serviços da empresa | 6 |  | 
Serviços do contábil | 17 |  | 
Serviços liberados | 41 |  | 
Serviços bloqueados | 6 |  | 
Serviços com etiqueta de subsídio | 4 |  | 
Serviços marcados como ajustar | 0 |  | 
Componentes de interface | 12 |  | 
Etiquetas | 4 |  | 
Papéis de espaço | 5 |  | 
Regras de permissão | 10 |  | 
Direitos do titular | 12 |  | 
Direitos com prazo de quinze dias | 6 |  | 
Estados de pedido | 8 |  | 
Estados finais de pedido | 5 |  | 
Textos de interface | 58 |  | 
Textos do grupo acesso | 6 |  | 
Textos do grupo recusa de espaço | 8 |  | 
Textos do grupo seletor | 12 |  | 
Textos do grupo convite de cliente | 6 |  | 
Textos do grupo estorno | 12 |  | 
Textos do grupo avisos | 8 |  | 
Textos do grupo leitura de documento | 6 |  | 

## 11_decisoes
ordem | decisao | recomendacao | motivo | efeito_no_sistema | status
1 | Etiqueta do Guia de orientação para defesa administrativa da empresa | Recebe etiqueta de subsídio ET-02 | Entrega documento com faixa de modelo e não argumento redigido, que é a definição de subsídio, e o equivalente contábil já tem a etiqueta | A contagem de serviços com etiqueta de subsídio passa de três para quatro | FECHADA
2 | Papel leitor, interno ou cliente do escritório | Interno, sempre. Cliente nunca é papel de espaço | Se leitor fosse cliente, o cliente veria a carteira, que é o vazamento que o isolamento existe para impedir | Nenhuma rota nova e os nove invariantes continuam válidos sem exceção | FECHADA
3 | Quantidade de espaços por conta | Até quatro espaços ativos por conta, com qualquer combinação de tipo, e um por CNPJ | O seletor de cabeçalho foi desenhado para lista curta e lista longa não tem solução boa em tela pequena | A criação do quinto espaço é recusada com texto próprio | FECHADA
4 | Escritório abrindo espaço para cliente pessoa jurídica | Não. Empresa é espaço da própria empresa, e o escritório atende pessoa jurídica como cliente dentro do próprio espaço | Permitir duplicaria plano, duplicaria fatura e criaria dúvida sobre de quem é o dado | Um único tipo de espaço por vínculo, e o caso carrega o tipo de cliente | FECHADA
5 | Alternância entre cobrança mensal e anual | Entra no escopo, com anual equivalente a onze mensalidades | As duas telas de plano já prometem desconto anual e não existe controle de periodicidade, e prometer sem executar é o mesmo defeito do estorno | As rotas de leitura de plano passam a aceitar parâmetro de periodicidade e o valor anual entra no catálogo com vigência própria | FECHADA