
## 01_rotas
ordem | metodo | rota | modulo | descricao | dado_de_negocio | superficie | origem | severidade | administrador | responsavel_tecnico | assistente | financeiro | leitor | regra_da_permissao | cobertura
1 | POST | /acesso/solicitar-codigo | acesso | Enviar código de acesso | nao | ambas | existente |  | permitido | permitido | permitido | permitido | permitido | sem espaço resolvido | especificado
2 | POST | /acesso/confirmar-codigo | acesso | Confirmar código e abrir sessão | nao | ambas | existente |  | permitido | permitido | permitido | permitido | permitido | sem espaço resolvido | especificado
3 | POST | /acesso/encerrar-sessao | acesso | Encerrar sessão atual | nao | ambas | existente |  | permitido | permitido | permitido | permitido | permitido | sem espaço resolvido | especificado
4 | GET | /espacos | espaco | Listar espaços da conta | nao | ambas | existente |  | permitido | permitido | permitido | permitido | permitido | apenas vínculos ativos da conta | especificado
5 | POST | /espacos | espaco | Criar espaço a partir do serviço escolhido | nao | ambas | existente |  | permitido | permitido | permitido | permitido | permitido | criador recebe papel de administrador | especificado
6 | POST | /espacos/ativo | espaco | Trocar o espaço ativo da sessão | nao | ambas | existente |  | permitido | permitido | permitido | permitido | permitido | exige vínculo ativo no espaço escolhido | especificado
7 | PATCH | /espacos/:id | espaco | Editar nome e dados do espaço | sim | site | existente |  | permitido | negado | negado | negado | negado | só administrador edita dados do espaço | especificado
8 | DELETE | /espacos/:id | espaco | Encerrar o espaço | sim | site | existente |  | condicionado | negado | negado | negado | negado | sem caso aberto e com confirmação por texto | especificado
9 | GET | /espacos/:id/vinculos | equipe | Listar vínculos e convites do espaço | sim | site | existente |  | permitido | permitido | negado | negado | negado | responsável técnico apenas lê | especificado
10 | POST | /espacos/:id/convites | equipe | Convidar pessoa para o espaço | sim | site | existente |  | permitido | negado | negado | negado | negado | exige assento disponível no plano | especificado
11 | POST | /convites/:token/aceite | equipe | Aceitar convite de equipe | sim | site | existente |  | permitido | permitido | permitido | permitido | permitido | token de uso único válido por sete dias | especificado
12 | DELETE | /espacos/:id/vinculos/:id | equipe | Remover vínculo do espaço | sim | site | existente |  | permitido | negado | negado | negado | negado | casos abertos voltam ao administrador | especificado
13 | PATCH | /espacos/:id/vinculos/:id | equipe | Alterar papel de um vínculo | sim | site | existente |  | permitido | negado | negado | negado | negado | não pode remover o último administrador | especificado
14 | GET | /espacos/:id/plano | financeiro | Ver plano e assentos do espaço | sim | site | existente |  | permitido | negado | negado | permitido | negado | financeiro lê sem alterar | especificado
15 | POST | /espacos/:id/plano | financeiro | Contratar ou mudar plano | sim | site | existente |  | permitido | negado | negado | negado | negado | só administrador contrata | especificado
16 | GET | /espacos/:id/faturas | financeiro | Listar faturas do espaço | sim | site | existente |  | permitido | negado | negado | permitido | negado | financeiro não vê conteúdo de caso | especificado
17 | PATCH | /espacos/:id/marca | financeiro | Configurar marca própria | sim | site | existente |  | permitido | negado | negado | negado | negado | recurso de plano específico | especificado
18 | GET | /espacos/:id/auditoria | auditoria | Ler eventos de acesso do espaço | sim | site | existente |  | permitido | permitido | negado | negado | negado | responsável técnico lê a própria equipe | especificado
19 | GET | /espacos/:id/clientes | clientes | Listar clientes do espaço | sim | site | existente |  | permitido | permitido | permitido | negado | permitido | financeiro nunca vê cliente | especificado
20 | POST | /espacos/:id/clientes | clientes | Cadastrar cliente | sim | site | existente |  | permitido | permitido | permitido | negado | negado | leitor não cadastra | especificado
21 | PATCH | /espacos/:id/clientes/:id | clientes | Editar cliente | sim | site | existente |  | permitido | permitido | negado | negado | negado | assistente não altera cadastro | especificado
22 | GET | /espacos/:id/casos | casos | Listar casos do espaço | sim | site | existente |  | permitido | permitido | permitido | negado | permitido | filtro de espaço na primeira cláusula | especificado
23 | POST | /espacos/:id/casos | casos | Abrir caso | sim | site | existente |  | permitido | permitido | permitido | negado | negado | associa o responsável técnico | especificado
24 | GET | /casos/:id | casos | Ler o caso | sim | site | existente |  | permitido | permitido | permitido | negado | permitido | exige vínculo ativo no espaço do caso | especificado
25 | PATCH | /casos/:id | casos | Editar etapa e dados do caso | sim | site | existente |  | permitido | permitido | permitido | negado | negado | leitor não edita | especificado
26 | POST | /casos/:id/documentos | documentos | Enviar documento do caso | sim | site | existente |  | permitido | permitido | permitido | negado | negado | registro com o espaço de origem | especificado
27 | GET | /casos/:id/documentos | documentos | Listar documentos do caso | sim | site | existente |  | permitido | permitido | permitido | negado | permitido | leitor lê sem baixar | especificado
28 | POST | /casos/:id/servicos/:slug | servicos | Executar serviço no caso | sim | site | existente |  | permitido | permitido | condicionado | negado | negado | assistente executa com revisão do responsável | especificado
29 | GET | /casos/:id/servicos | servicos | Listar serviços aplicáveis ao caso | sim | site | existente |  | permitido | permitido | permitido | negado | permitido | catálogo filtrado pelo tipo de espaço | especificado
30 | POST | /casos/:id/servicos/peca-judicial-recurso | servicos | Executar peça judicial no recurso | sim | site | existente |  | condicionado | condicionado | negado | negado | negado | exige registro da Ordem declarado e vigente | especificado
31 | POST | /casos/:id/servicos/acao-justica | servicos | Executar ação na Justiça | sim | site | existente |  | condicionado | condicionado | negado | negado | negado | exige registro da Ordem declarado e vigente | especificado
32 | POST | /casos/:id/servicos/peticao-revisao | servicos | Executar petição de revisão | sim | site | existente |  | condicionado | condicionado | negado | negado | negado | exige registro da Ordem declarado e vigente | especificado
33 | GET | /casos/:id/entregas | entregas | Listar entregas do caso | sim | site | existente |  | permitido | permitido | permitido | negado | permitido | entrega traz nível e faixa de modelo | especificado
34 | POST | /casos/:id/entregas/:id/baixar | entregas | Baixar arquivo da entrega | sim | site | existente |  | permitido | permitido | permitido | negado | condicionado | leitor só baixa com permissão expressa do administrador | especificado
35 | POST | /casos/:id/entregas/:id/assinar | entregas | Assinar entrega técnica | sim | site | existente |  | permitido | permitido | negado | negado | negado | assinatura exige registro declarado | especificado
36 | POST | /casos/:id/transferencia | transferencia | Gerar código de transferência do caso ao cliente | sim | site | existente |  | permitido | permitido | negado | negado | negado | consentimento registrado com escopo por documento | especificado
37 | GET | /base-normativa | base | Consultar base normativa vigente | sim | site | existente |  | permitido | permitido | permitido | permitido | permitido | leitura para todos os papéis do espaço | especificado
38 | GET | /plataforma/carga | plataforma | Conferir carga das bases | sim | site | existente |  | negado | negado | negado | negado | negado | papel de plataforma fora do espaço de trabalho | especificado
39 | GET | /plataforma/operacao | plataforma | Ver integridade e alertas | sim | site | existente |  | negado | negado | negado | negado | negado | papel de plataforma fora do espaço de trabalho | especificado
40 | POST | /app/diagnostico | diagnostico | Iniciar diagnóstico gratuito anônimo | sim | app | ausente | Crítico | permitido | negado | negado | negado | negado | rota de aplicativo resolvida pela sessão | especificado
41 | POST | /app/casos/:id/documentos | documentos | Enviar documento com captura por página | sim | app | ausente | Crítico | permitido | negado | negado | negado | negado | até cinco arquivos, vinte páginas e vinte megabytes por arquivo | especificado
42 | POST | /app/casos/:id/leitura | leitura | Disparar a leitura e devolver o estado do processamento | sim | app | ausente | Crítico | permitido | negado | negado | negado | negado | idempotente e exige serviço pago | especificado
43 | POST | /app/casos/:id/pagamento | pagamento | Contratar e pagar o serviço | sim | app | ausente | Crítico | permitido | negado | negado | negado | negado | valor vem do catálogo e chave de idempotência obrigatória | especificado
44 | GET | /app/casos/:id/entregas | entregas | Listar e baixar o relatório entregue | sim | app | ausente | Crítico | permitido | negado | negado | negado | negado | download por rota autenticada com URL de vida curta | especificado
45 | PATCH | /app/casos/:id/assinatura | assinatura | Ativar, pausar e cancelar o acompanhamento mensal | sim | app | ausente | Alto | permitido | negado | negado | negado | negado | cancelamento em um toque | especificado
46 | POST | /app/transferencias/:token/aceite | transferencia | Aceitar caso transferido por um escritório | sim | app | ausente | Alto | permitido | negado | negado | negado | negado | token de uso único válido por sete dias | especificado
47 | POST | /app/conta/exportacao | direitos | Exportar, corrigir e excluir dados do titular | sim | app | ausente | Alto | permitido | negado | negado | negado | negado | prazo de quinze dias | especificado
48 | GET | /painel | painel | Painel contábil com alertas de prazo e divergência | sim | site | ausente | Alto | permitido | permitido | permitido | negado | permitido | doze linhas na primeira dobra | pendente
49 | GET | /espacos/:id/entregas | entregas | Entregas no nível do espaço fora do caso | sim | site | ausente | Alto | permitido | permitido | permitido | negado | permitido | dez itens por vez com contagem do restante | pendente
50 | GET | /espacos/:id/exposicao | painel | Painel de exposição por função da empresa | sim | site | ausente | Alto | permitido | permitido | negado | negado | permitido | sem nome de trabalhador | pendente
51 | GET | /espacos/:id/funcoes | funcoes | Funções e auto de infração da empresa | sim | site | ausente | Alto | permitido | permitido | permitido | negado | permitido | oito faixas antes de expandir | pendente
52 | GET | /espacos/:id/servicos | servicos | Listar o catálogo do espaço com crédito | sim | site | ausente | Alto | permitido | permitido | permitido | permitido | permitido | catálogo filtrado pelo tipo de espaço | pendente
53 | GET | /plataforma/escritorios | plataforma | Listar escritórios e atender conta | sim | site | ausente | Alto | negado | negado | negado | negado | negado | papel de plataforma fora do espaço de trabalho | pendente
54 | GET | /plataforma/catalogo | plataforma | Conferir catálogo com preço, crédito e nível | sim | site | ausente | Alto | negado | negado | negado | negado | negado | papel de plataforma fora do espaço de trabalho | pendente
55 | POST | /plataforma/base-normativa | plataforma | Gravar base normativa com quarentena e versão vigente | sim | site | ausente | Alto | negado | negado | negado | negado | negado | papel de plataforma fora do espaço de trabalho | pendente
56 | PATCH | /casos/:id/responsavel | casos | Reatribuir responsável técnico do caso | sim | site | ausente | Médio | permitido | permitido | negado | negado | negado | precisa de registro declarado vigente | pendente
57 | POST | /casos/:id/fechamento | casos | Fechar e reabrir caso | sim | site | ausente | Médio | permitido | permitido | negado | negado | negado | fechamento exige pendência zerada | pendente
58 | DELETE | /casos/:id/documentos/:id | documentos | Remover documento enviado por engano | sim | site | ausente | Médio | permitido | permitido | condicionado | negado | negado | só antes da leitura ou com caso suspenso | especificado
59 | DELETE | /espacos/:id/clientes/:id | clientes | Remover cliente do espaço | sim | site | ausente | Baixo | permitido | negado | negado | negado | negado | recusa quando houver caso aberto | pendente
60 | POST | /estornos | estorno | Pedir e processar estorno e reembolso | sim | ambas | ausente | Alto | permitido | negado | negado | permitido | negado | prazo de sete dias e comprovante obrigatório | especificado
61 | POST | /espacos/:id/creditos | financeiro | Comprar pacote de crédito avulso | sim | site | ausente | Médio | permitido | negado | negado | negado | negado | só administrador contrata | pendente
62 | GET | /app/casos/:id/pagamento/recibo | pagamento | Recibo e nota fiscal do consumidor | sim | app | ausente | Médio | permitido | negado | negado | negado | negado | emitido apenas para cobrança aprovada | especificado
63 | DELETE | /conta/dispositivos/:id | conta | Listar dispositivos e encerrar sessão por dispositivo | sim | ambas | ausente | Alto | permitido | permitido | permitido | permitido | permitido | rota de conta e não de espaço | especificado
64 | DELETE | /espacos/:id/convites/:id | equipe | Reenviar e cancelar convite pendente | sim | site | ausente | Médio | permitido | negado | negado | negado | negado | cancelamento invalida o token | pendente
65 | POST | /conta/contato | conta | Trocar o contato de acesso da conta | sim | ambas | ausente | Médio | permitido | permitido | permitido | permitido | permitido | confirmação por código no contato atual e no novo | especificado
66 | POST | /app/casos/:id/transferencia | transferencia | Gerar código de transferência de caso pelo titular | sim | app | ausente | Alto | permitido | negado | negado | negado | negado | consentimento com escopo por documento e revogação | especificado
67 | POST | /casos/:id/convites | convites | Convidar cliente a enviar documento pelo site | sim | site | ausente | Alto | permitido | permitido | negado | negado | negado | abre apenas o caso e nunca a carteira | pendente
68 | POST | /app/convites/:token/aceite | convites | Aceitar convite de cliente no aplicativo | sim | app | ausente | Alto | permitido | negado | negado | negado | negado | acesso restrito ao caso e ao envio de documento | especificado
69 | GET | /app/conta | conta | Área pessoal do profissional dentro do aplicativo | sim | ambas | ausente | Médio | permitido | permitido | permitido | permitido | permitido | mesma identidade nas duas superfícies | pendente
70 | POST | /app/suporte/solicitacao | suporte | Falar com o suporte a partir da tela de erro | sim | ambas | ausente | Médio | permitido | permitido | permitido | permitido | permitido | recebe o identificador de erro da tela | especificado
71 | PATCH | /app/avisos/preferencias | avisos | Disparar avisos de prazo e de e-mail conforme preferência | sim | ambas | ausente | Médio | permitido | permitido | permitido | permitido | permitido | preferência declarada na tela de conta | especificado

## 02_papeis
papel | rotulo | escopo | pode_resumido | nao_pode_resumido | exige_registro | assina_entrega | ve_conteudo_de_caso | mexe_em_plano | status
administrador | Administrador | todo o espaço | Tudo no espaço, inclusive plano, equipe, fatura e encerramento | Não pode executar ato privativo sem registro declarado | condicional | sim | sim | sim | DEFINIDO
responsavel_tecnico | Responsável técnico | técnico e casos | Executar serviço, assinar entrega técnica e ver tudo do espaço | Não pode mexer em plano nem remover administrador | condicional | sim | sim | nao | DEFINIDO
assistente | Assistente | operação de casos | Executar serviço com revisão do responsável e ver tudo do espaço | Não pode assinar entrega, não pode convidar e não pode alterar clientes | nao | nao | sim | nao | DEFINIDO
financeiro | Financeiro | plano e cobrança | Ver plano, faturas, consumo e pedir estorno | Não pode ver conteúdo de caso nem cliente | nao | nao | nao | nao | DEFINIDO
leitor | Leitor | leitura | Ver caso e entrega sem executar nada | Não pode executar, editar nem baixar documento sem permissão expressa | nao | nao | sim | nao | DEFINIDO

## 03_regras
ordem | regra | enunciado | efeito_na_autoridade | status
1 | Papel vem do vínculo | O papel nunca é aceito como entrada do cliente e é resolvido do vínculo ativo entre conta e espaço | A autoridade ignora parâmetro de papel e usa o vínculo | DEFINIDO
2 | Negado é recusa | Papel sem permissão recebe recusa genérica igual à de espaço inexistente | Corpo, status e texto idênticos nas duas recusas | DEFINIDO
3 | Condicionado é condição verificada | Permissão condicionada só passa quando a condição declarada é verdadeira no servidor | A condição é conferida a cada requisição e nunca presumida | DEFINIDO
4 | Ato privativo exige registro | As três rotas de ato privativo exigem registro declarado e vigente da pessoa que executa | Sem registro a resposta é recusa específica | DEFINIDO
5 | Financeiro não vê caso | O papel financeiro acessa plano, fatura, consumo e estorno e não acessa conteúdo de caso nem cliente | Rotas de caso e cliente recusam para financeiro | DEFINIDO
6 | Leitor não baixa por padrão | O papel leitor vê a entrega e baixa apenas com permissão expressa do administrador | A permissão é atributo do vínculo e não do papel | DEFINIDO
7 | Último administrador | O espaço não pode ficar sem administrador ativo | Remoção ou rebaixamento do último administrador é recusado | DEFINIDO
8 | Plataforma é fora do espaço | Rotas de plataforma não pertencem a nenhum espaço de trabalho | Os cinco papéis de espaço recebem recusa | DEFINIDO
9 | Aplicativo sem identificador de espaço | Toda rota /app resolve o espaço pela sessão e nunca aceita identificador de espaço no caminho | Varredura de contrato recusa qualquer rota /app que contenha identificador de espaço | DEFINIDO
10 | Cobertura declarada | Toda rota da matriz tem cobertura especificado ou pendente declarada | Nenhuma rota fica sem classificação de cobertura | DEFINIDO

## 04_resumo
item | esperado | contagem | confere
Total de rotas | 71 |  | 
Rotas existentes | 39 |  | 
Rotas ausentes | 32 |  | 
Rotas de superfície site | 48 |  | 
Rotas de superfície app | 11 |  | 
Rotas de ambas as superfícies | 12 |  | 
Rotas que tocam dado de negócio | 65 |  | 
Rotas sem dado de negócio | 6 |  | 
Rotas com cobertura especificado | 56 |  | 
Rotas com cobertura pendente | 15 |  | 
Rotas com severidade vazia | 39 |  | 
Rotas de severidade crítica | 5 |  | 
Rotas de severidade alta | 16 |  | 
Rotas de severidade média | 10 |  | 
Rotas de severidade baixa | 1 |  | 
Células com permissão negado | 192 |  | 
Células com permissão condicionado | 10 |  | 
Rotas com regra de permissão vazia | 0 |  | 
Papéis cadastrados | 5 |  | 
Regras de permissão cadastradas | 10 |  | 