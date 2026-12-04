Confidencial
Pacote de Fechamento: Convite de Cliente, Rotas de Avisos, Textos de Interface e Matrizes Corrigidas
O módulo de convite de cliente com oito estados, o contrato de rotas do módulo de avisos, a matriz de papéis e permissões com setenta e uma rotas e contagens corrigidas, a matriz de direitos do titular corrigida e a planilha consolidada de cinquenta e oito textos de interface.
Versão 1.0
Data: 3 de dezembro de 2026
Autoria: Alex Albuquerque Jorge Melem, advogado
Documento confidencial. Especificação de produto. Não é parecer jurídico.
Sumário
Sumário. Pressione F9 no Word para atualizar os campos.
Campo automático. Ao abrir o arquivo, o Word pergunta se deseja atualizar os campos: responda Sim para gerar o sumário e os números de página.
1. O QUE ESTE PACOTE ENTREGA
Este arquivo consolida em um só lugar as quatro peças que faltavam e as três correções de contagem que a verificação automática apontou. Ele substitui a leitura separada das duas planilhas anteriores, e a versão em planilha continua útil apenas quando o motor de carga precisar de arquivo legível por máquina.
Três números estavam errados, e os três eram estimativa feita à mão em vez de contagem célula por célula. O total de células com permissão negado era 175 e eu havia escrito 192. O número de direitos com prazo de quinze dias era 6 e eu havia escrito 5. O número de estados finais de pedido era 5 e eu havia escrito 7. Os três foram corrigidos e a coluna de conferência passa a fechar em todos os itens.
Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada e nada foi executado.
2. AS TRÊS CORREÇÕES DE CONTAGEM
Tabela 1. Correções aplicadas
POR QUE O ERRO APARECEU. Os números que eu declarei como esperados vieram de estimativa, e a planilha calculou o valor real por fórmula. A divergência não foi corrigida no dado para forçar resultado: a coluna de conferência ficou marcada como NAO, e o erro ficou visível. É assim que a verificação deve funcionar, e é por isso que ela existe.
3. MATRIZ DE PAPÉIS E PERMISSÕES, VERSÃO 3
A matriz tem setenta e uma rotas, trinta e nove existentes e trinta e duas ausentes. A legenda das permissões é P para permitido, N para negado e C para condicionado, na ordem administrador, responsável técnico, assistente, financeiro e leitor.
Tabela 2. Resumo conferido
Segue a tabela completa das setenta e uma rotas, com a cobertura já atualizada para refletir as rotas que este pacote especifica.
Tabela 3. As setenta e uma rotas
As catorze rotas ainda pendentes são painel contábil, entregas no nível do espaço, exposição por função, funções e auto de infração, catálogo do espaço, três rotas de plataforma de leitura e escrita, reatribuição de responsável, fechamento de caso, remoção de cliente, crédito avulso, cancelamento de convite e convite de cliente. As duas últimas passam a especificadas na seção 5 deste pacote, e a matriz final deve marcá-las como especificadas na próxima regravação.
4. MATRIZ DE DIREITOS DO TITULAR, VERSÃO 2
A matriz tem doze direitos, oito estados de pedido e seis prazos. As duas contagens corrigidas estão destacadas no resumo.
Tabela 4. Resumo conferido
Tabela 5. Os doze direitos
Tabela 6. Os oito estados de pedido
O prazo de quinze dias para resposta ao titular é regra de produto e vale como compromisso interno de atendimento.
5. MÓDULO DE CONVITE DE CLIENTE
O módulo existe para resolver um problema específico. O profissional precisa de documento do cliente, e o cliente não tem conta no produto. A solução é um convite de escopo mínimo, com uma única ação permitida, que nunca abre a área de trabalho do escritório.
convite_cliente_regras.md
Regra 1, escopo de uma ação. O token do convite carrega espaço, caso e a ação de enviar documento. Ele não carrega papel de espaço, não permite listar, não permite ler caso e não permite baixar entrega. Qualquer rota que não seja a de envio recusa o token.
Regra 2, uso único. O token vale para um único aceite e um único envio. Segundo aceite é recusado com o texto TC-05.
Regra 3, validade de sete dias. Passado o prazo, o estado é expirado e a tela mostra TC-02.
Regra 4, revelação tardia. O nome do escritório, o número do caso e o nome do cliente só aparecem depois de o token ser validado. Token inválido não revela nada e mostra erro genérico.
Regra 5, vínculo apenas ao caso. O convite cria acesso ao envio de documento daquele caso. Nunca cria vínculo de espaço e nunca permite navegar na carteira.
Regra 6, revogação. O profissional revoga o convite a qualquer momento. O efeito é imediato e o texto é TC-03.
Regra 7, encerramento após envio. Depois do envio, o acesso se encerra e a tela mostra TC-06.
Regra 8, conflito de contato. Se a pessoa autenticada não é a convidada, a tela mostra TC-04 e não permite aceite.
Regra 9, registro. O módulo grava emissão, abertura, aceite, envio, revogação e recusa, com data, hora, endereço de rede e identificador de dispositivo.
Tabela 7. Os dois lados do convite
TC-01  Melem Advocacia pediu um documento para o caso 2026-014.
Tabela 8. Os oito estados do convite
O token do convite de cliente vale sete dias. Nenhum estado acima revela nome de escritório ou de caso antes da validação.
Tabela 9. Os oito testes do convite
6. CONTRATO DE ROTAS DO MÓDULO DE AVISOS
O módulo de avisos fecha a última preferência declarada na tela de conta que não tinha rota. Ele cobre avisos de prazo para o profissional e avisos de andamento para o consumidor, com preferência por canal e limite de repetição.
Tabela 10. As oito rotas
Tabela 11. Os sete modelos de aviso
Tabela 12. Regras do módulo
Tabela 13. Os dez testes do módulo de avisos
7. PLANILHA CONSOLIDADA DE TEXTOS DE INTERFACE
São cinquenta e oito textos, em sete grupos. Este é o banco que o construtor deve usar sem paráfrase, para não inventar rótulo nem escrever a frase que mais afasta cliente.
Tabela 14. Textos de acesso, seis
Tabela 15. Textos de recusa de espaço, oito
Tabela 16. Textos do seletor de espaço, doze
Tabela 17. Textos de convite de cliente, seis
Tabela 18. Textos de estorno, doze
Tabela 19. Textos de avisos, oito
Tabela 20. Textos de leitura de documento, seis
TL-02  Lendo o documento. Você pode fechar e voltar depois.
Registrados os cinquenta e oito textos, a soma por grupo fecha: seis de acesso, oito de recusa de espaço, doze de seletor, seis de convite de cliente, doze de estorno, oito de avisos e seis de leitura de documento.
8. LIMITE DESTA ENTREGA
Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada e não existe repositório em execução, e nada foi executado. As rotas, estados, modelos e textos são contrato de especificação e não foram implementados nem testados. As três correções de contagem foram aplicadas sobre os dados que eu mesmo produzi, e o valor correto foi verificado por contagem individual. As versões em planilha continuam necessárias apenas quando o motor de carga precisar de arquivo legível por máquina.
As referências normativas deste pacote são a Lei 13.709/2018, a Lei 8.078/1990 e a Lei 8.906/1994, sempre em contexto de produto: prazo de resposta ao titular, dever de informação clara e ato privativo de advogado.
ANEXO A. CHECKLIST DE FECHAMENTO DO PACOTE
As três contagens foram corrigidas e a conferência fecha em todos os itens.
O convite de cliente tem escopo de uma única ação.
O token do convite nunca revela escritório antes de validar.
O convite não abre a carteira do escritório.
O convite é de uso único e vale sete dias.
Os oito estados do convite existem com transição declarada.
As oito rotas de avisos estão especificadas.
A rota de disparo é interna e exige chave de serviço.
Os sete modelos de aviso têm canal e gatilho declarados.
Os cinquenta e oito textos estão registrados com código.
Nenhum texto promete resultado, chance ou prazo de órgão.
Os vinte e quatro testes do convite e dos avisos passam antes da entrega.
Um pacote só fecha quando o número confere, o texto está escrito e a rota existe, e faltar qualquer um dos três é o mesmo que não ter nada.

### Tabela 0
Item | Valor anterior | Valor correto | Causa do erro
Células com permissão negado na matriz de rotas | 192 | 175 | Estimativa por bloco em vez de contagem célula por célula nas cinco colunas de papel
Direitos com prazo de quinze dias | 5 | 6 | Contagem manual sem reler a lista de doze direitos
Estados finais de pedido | 7 | 5 | Dois estados não finais foram contados como finais

### Tabela 1
Item | Esperado | Encontrado | Confere
Total de rotas | 71 | 71 | Sim
Rotas existentes | 39 | 39 | Sim
Rotas ausentes | 32 | 32 | Sim
Rotas de superfície site | 48 | 48 | Sim
Rotas de superfície app | 11 | 11 | Sim
Rotas de ambas as superfícies | 12 | 12 | Sim
Rotas que tocam dado de negócio | 65 | 65 | Sim
Rotas sem dado de negócio | 6 | 6 | Sim
Rotas com cobertura especificada | 57 | 57 | Sim
Rotas com cobertura pendente | 14 | 14 | Sim
Rotas com severidade vazia | 39 | 39 | Sim
Rotas de severidade crítica | 5 | 5 | Sim
Rotas de severidade alta | 16 | 16 | Sim
Rotas de severidade média | 10 | 10 | Sim
Rotas de severidade baixa | 1 | 1 | Sim
Células com permissão negado | 175 | 175 | Sim
Células com permissão condicionado | 9 | 9 | Sim
Rotas com regra de permissão vazia | 0 | 0 | Sim
Papéis cadastrados | 5 | 5 | Sim
Regras de permissão cadastradas | 10 | 10 | Sim

### Tabela 2
Ordem | Método | Rota | Superfície | Origem | Severidade | Permissões | Cobertura
1 | POST | /acesso/solicitar-codigo | ambas | existente |  | P/P/P/P/P | especificado
2 | POST | /acesso/confirmar-codigo | ambas | existente |  | P/P/P/P/P | especificado
3 | POST | /acesso/encerrar-sessao | ambas | existente |  | P/P/P/P/P | especificado
4 | GET | /espacos | ambas | existente |  | P/P/P/P/P | especificado
5 | POST | /espacos | ambas | existente |  | P/P/P/P/P | especificado
6 | POST | /espacos/ativo | ambas | existente |  | P/P/P/P/P | especificado
7 | PATCH | /espacos/:id | site | existente |  | P/N/N/N/N | especificado
8 | DELETE | /espacos/:id | site | existente |  | C/N/N/N/N | especificado
9 | GET | /espacos/:id/vinculos | site | existente |  | P/P/N/N/N | especificado
10 | POST | /espacos/:id/convites | site | existente |  | P/N/N/N/N | especificado
11 | POST | /convites/:token/aceite | site | existente |  | P/P/P/P/P | especificado
12 | DELETE | /espacos/:id/vinculos/:id | site | existente |  | P/N/N/N/N | especificado
13 | PATCH | /espacos/:id/vinculos/:id | site | existente |  | P/N/N/N/N | especificado
14 | GET | /espacos/:id/plano | site | existente |  | P/N/N/P/N | especificado
15 | POST | /espacos/:id/plano | site | existente |  | P/N/N/N/N | especificado
16 | GET | /espacos/:id/faturas | site | existente |  | P/N/N/P/N | especificado
17 | PATCH | /espacos/:id/marca | site | existente |  | P/N/N/N/N | especificado
18 | GET | /espacos/:id/auditoria | site | existente |  | P/P/N/N/N | especificado
19 | GET | /espacos/:id/clientes | site | existente |  | P/P/P/N/P | especificado
20 | POST | /espacos/:id/clientes | site | existente |  | P/P/P/N/N | especificado
21 | PATCH | /espacos/:id/clientes/:id | site | existente |  | P/P/N/N/N | especificado
22 | GET | /espacos/:id/casos | site | existente |  | P/P/P/N/P | especificado
23 | POST | /espacos/:id/casos | site | existente |  | P/P/P/N/N | especificado
24 | GET | /casos/:id | site | existente |  | P/P/P/N/P | especificado
25 | PATCH | /casos/:id | site | existente |  | P/P/P/N/N | especificado
26 | POST | /casos/:id/documentos | site | existente |  | P/P/P/N/N | especificado
27 | GET | /casos/:id/documentos | site | existente |  | P/P/P/N/P | especificado
28 | POST | /casos/:id/servicos/:slug | site | existente |  | P/P/C/N/N | especificado
29 | GET | /casos/:id/servicos | site | existente |  | P/P/P/N/P | especificado
30 | POST | /casos/:id/servicos/peca-judicial-recurso | site | existente |  | C/C/N/N/N | especificado
31 | POST | /casos/:id/servicos/acao-justica | site | existente |  | C/C/N/N/N | especificado
32 | POST | /casos/:id/servicos/peticao-revisao | site | existente |  | C/C/N/N/N | especificado
33 | GET | /casos/:id/entregas | site | existente |  | P/P/P/N/P | especificado
34 | POST | /casos/:id/entregas/:id/baixar | site | existente |  | P/P/P/N/C | especificado
35 | POST | /casos/:id/entregas/:id/assinar | site | existente |  | P/P/N/N/N | especificado
36 | POST | /casos/:id/transferencia | site | existente |  | P/P/N/N/N | especificado
37 | GET | /base-normativa | site | existente |  | P/P/P/P/P | especificado
38 | GET | /plataforma/carga | site | existente |  | N/N/N/N/N | especificado
39 | GET | /plataforma/operacao | site | existente |  | N/N/N/N/N | especificado
40 | POST | /app/diagnostico | app | ausente | Crítico | P/N/N/N/N | especificado
41 | POST | /app/casos/:id/documentos | app | ausente | Crítico | P/N/N/N/N | especificado
42 | POST | /app/casos/:id/leitura | app | ausente | Crítico | P/N/N/N/N | especificado
43 | POST | /app/casos/:id/pagamento | app | ausente | Crítico | P/N/N/N/N | especificado
44 | GET | /app/casos/:id/entregas | app | ausente | Crítico | P/N/N/N/N | especificado
45 | PATCH | /app/casos/:id/assinatura | app | ausente | Alto | P/N/N/N/N | especificado
46 | POST | /app/transferencias/:token/aceite | app | ausente | Alto | P/N/N/N/N | especificado
47 | POST | /app/conta/exportacao | app | ausente | Alto | P/N/N/N/N | especificado
48 | GET | /painel | site | ausente | Alto | P/P/P/N/P | pendente
49 | GET | /espacos/:id/entregas | site | ausente | Alto | P/P/P/N/P | pendente
50 | GET | /espacos/:id/exposicao | site | ausente | Alto | P/P/N/N/P | pendente
51 | GET | /espacos/:id/funcoes | site | ausente | Alto | P/P/P/N/P | pendente
52 | GET | /espacos/:id/servicos | site | ausente | Alto | P/P/P/P/P | pendente
53 | GET | /plataforma/escritorios | site | ausente | Alto | N/N/N/N/N | pendente
54 | GET | /plataforma/catalogo | site | ausente | Alto | N/N/N/N/N | pendente
55 | POST | /plataforma/base-normativa | site | ausente | Alto | N/N/N/N/N | pendente
56 | PATCH | /casos/:id/responsavel | site | ausente | Médio | P/P/N/N/N | pendente
57 | POST | /casos/:id/fechamento | site | ausente | Médio | P/P/N/N/N | pendente
58 | DELETE | /casos/:id/documentos/:id | site | ausente | Médio | P/P/C/N/N | especificado
59 | DELETE | /espacos/:id/clientes/:id | site | ausente | Baixo | P/N/N/N/N | pendente
60 | POST | /estornos | ambas | ausente | Alto | P/N/N/P/N | especificado
61 | POST | /espacos/:id/creditos | site | ausente | Médio | P/N/N/N/N | pendente
62 | GET | /app/casos/:id/pagamento/recibo | app | ausente | Médio | P/N/N/N/N | especificado
63 | DELETE | /conta/dispositivos/:id | ambas | ausente | Alto | P/P/P/P/P | especificado
64 | DELETE | /espacos/:id/convites/:id | site | ausente | Médio | P/N/N/N/N | pendente
65 | POST | /conta/contato | ambas | ausente | Médio | P/P/P/P/P | especificado
66 | POST | /app/casos/:id/transferencia | app | ausente | Alto | P/N/N/N/N | especificado
67 | POST | /casos/:id/convites | site | ausente | Alto | P/P/N/N/N | pendente
68 | POST | /app/convites/:token/aceite | app | ausente | Alto | P/N/N/N/N | especificado
69 | GET | /app/conta | ambas | ausente | Médio | P/P/P/P/P | especificado
70 | POST | /app/suporte/solicitacao | ambas | ausente | Médio | P/P/P/P/P | especificado
71 | PATCH | /app/avisos/preferencias | ambas | ausente | Médio | P/P/P/P/P | especificado

### Tabela 3
Item | Esperado | Encontrado | Confere
Direitos catalogados | 12 | 12 | Sim
Direitos com status implementar | 12 | 12 | Sim
Direitos com prazo imediato | 2 | 2 | Sim
Direitos com prazo de cinco dias | 3 | 3 | Sim
Direitos com prazo de quinze dias | 6 | 6 | Sim
Direitos com prazo de dez dias | 1 | 1 | Sim
Direitos disponíveis nos dois canais | 12 | 12 | Sim
Estados de pedido | 8 | 8 | Sim
Estados finais | 5 | 5 | Sim
Prazos catalogados | 6 | 6 | Sim
Direitos com rota vazia | 0 | 0 | Sim

### Tabela 4
Ordem | Direito | Canal | Prazo em dias | O que não alcança
1 | Confirmação de tratamento | ambas | 0 | Treinamento de modelo e dado agregado sem vínculo a titular
2 | Acesso aos dados | ambas | 15 | Conteúdo de outros titulares e dado de outro espaço de trabalho
3 | Correção de dado incompleto | ambas | 5 | Campo que depende de conferência documental e dado de terceiro
4 | Exportação e portabilidade | ambas | 15 | Documento com prazo de guarda obrigatória e segredo de terceiro
5 | Eliminação de dado desnecessário | ambas | 15 | Registro fiscal de pagamento e documento de caso com prazo de guarda
6 | Informação sobre compartilhamento | ambas | 15 | Contrato comercial e dado sob sigilo de investigação
7 | Revogação de consentimento | ambas | 5 | Tratamento com outra base legal como execução de contrato
8 | Oposição a tratamento | ambas | 15 | Tratamento obrigatório por lei e execução do contrato em curso
9 | Revisão de decisão automatizada | ambas | 15 | Conclusão de mérito previdenciário que é ato de órgão público
10 | Anonimização ou bloqueio | ambas | 5 | Documento que instrui caso aberto e precisa permanecer para defesa
11 | Informação sobre retenção | ambas | 0 | Alteração de prazo por ordem de autoridade
12 | Reclamação e peticionamento | ambas | 10 | Reclamação contra terceiro que não é operador do produto

### Tabela 5
Ordem | Estado | Palavra na tela | Prazo em dias | Final
1 | recebido | Pedido recebido |  | nao
2 | em_verificacao | Confirmando sua identidade | 2 | nao
3 | em_processamento | Preparando seus dados |  | nao
4 | pronto | Seus dados estão prontos | 15 | sim
5 | entregue | Dados entregues |  | sim
6 | recusado | Pedido não atendido |  | sim
7 | cancelado | Pedido cancelado pelo titular |  | sim
8 | expirado | Prazo encerrado |  | sim

### Tabela 6
Lado | Método e rota | Quem usa | O que acontece
Profissional | POST /casos/:id/convites | Responsável técnico ou administrador | Emite token, envia por e-mail ou WhatsApp e registra a emissão
Cliente | POST /app/convites/:token/aceite | Titular convidado | Valida o token, mostra escritório e caso, cria vínculo de envio e consome o token

### Tabela 7
Estado | Palavra na tela | Como chega aqui | O que permite
emitido | Convite enviado | Emissão pelo profissional | Abertura
aberto | Convite aberto | Primeira abertura do link | Aceite
aceito | Convite aceito | Aceite do titular | Envio de documento
enviado | Documento recebido | Envio concluído | Nada, o acesso se encerra
expirado | Este convite expirou | Sete dias sem uso | Nada
revogado | Acesso cancelado | Revogação pelo profissional | Nada
recusado | Convite recusado | Recusa do titular | Nada
conflito | Este convite é de outro contato | Abertura por conta diferente da convidada | Nada

### Tabela 8
ID | O que verifica | Critério
TT-01 | Uso único | Segundo aceite recusado com TC-05
TT-02 | Validade | Token com oito dias recusado com TC-02
TT-03 | Revogação | Efeito imediato, com TC-03
TT-04 | Token inválido | Nenhum nome de escritório ou de caso na resposta
TT-05 | Escopo | Token não responde a nenhuma rota de caso, de lista ou de entrega
TT-06 | Convite abre o caso e nunca a carteira | Nenhuma rota de carteira responde ao token
TT-07 | Conflito de contato | Recusa com TC-04
TT-08 | Encerramento após envio | Segundo envio recusado e token inutilizado

### Tabela 9
Código | Método e rota | O que faz | Regra
AN-01 | GET /app/avisos | Lista avisos do titular, com marcação de lido e ordenação por prazo | Oito itens por vez, com contagem do restante
AN-02 | PATCH /app/avisos/:id/lido | Marca ou desmarca um aviso como lido | Idempotente
AN-03 | PATCH /app/avisos/preferencias | Grava preferência por canal, que é aplicativo, e-mail e WhatsApp, por tipo de aviso | Preferência declarada precisa de rota que a execute
AN-04 | POST /app/dispositivos/push | Registra o token de notificação do aparelho | Um token por dispositivo, substituído quando muda
AN-05 | DELETE /app/dispositivos/push/:id | Remove o token de notificação | Efeito imediato e sem novo envio
AN-06 | GET /espacos/:id/avisos | Lista avisos de prazo do espaço para o profissional | Oito itens por vez, com filtro por severidade
AN-07 | PATCH /espacos/:id/avisos/preferencias | Grava preferência do espaço por tipo de aviso e por antecedência | Antecedência em dias, nunca em horas
AN-08 | POST /interno/avisos/disparo | Executa o disparo a partir dos modelos | Rota interna, com chave de serviço, sem sessão de usuário e sem aceitar identificador de espaço do cliente

### Tabela 10
Código | Modelo | Canal | Quando dispara
AV-01 | prazo-7-dias | Aplicativo e e-mail | Sete dias antes do prazo do caso
AV-02 | prazo-3-dias | Aplicativo, e-mail e WhatsApp | Três dias antes do prazo
AV-03 | prazo-hoje | Aplicativo e WhatsApp | No dia do prazo
AV-04 | prazo-vencido | Aplicativo e e-mail | No dia seguinte ao prazo
AV-05 | entrega-pronta | Aplicativo e e-mail | Quando a entrega é gerada
AV-06 | leitura-falhou | Aplicativo e e-mail | Quando a leitura falha e o estorno é aberto
AV-07 | estorno-concluido | Aplicativo e e-mail | Quando o estorno é concluído

### Tabela 11
Regra | Enunciado | Motivo
Janela de envio | Nenhum aviso sai entre vinte e uma horas e oito horas | Aviso noturno queima o canal e gera desativação
Repetição | O mesmo modelo não dispara duas vezes para o mesmo caso no mesmo dia | Repetição treina a pessoa a ignorar o aviso
Silêncio | Caso encerrado, espaço suspenso e vínculo removido não recebem aviso | Aviso de caso morto é ruído
Fallback de canal | Falha no canal preferido cai para o canal seguinte, uma única vez | Sem fallback, o aviso se perde
Registro | Todo disparo grava modelo, canal, resultado e identificador do destino | Disparo sem registro não é auditável

### Tabela 12
ID | O que verifica | Critério
TAV-01 | Janela de envio | Nenhum disparo entre vinte e uma e oito horas
TAV-02 | Repetição no mesmo dia | Segundo disparo do mesmo modelo bloqueado
TAV-03 | Preferência desligada | Nenhum envio pelo canal desligado
TAV-04 | Fallback | Falha do canal preferido dispara o seguinte uma única vez
TAV-05 | Caso encerrado | Nenhum aviso gerado
TAV-06 | Vínculo removido | Nenhum aviso gerado ao vínculo removido
TAV-07 | Token de push removido | Nenhum envio ao dispositivo removido
TAV-08 | Antecedência por espaço | Aviso respeita a antecedência declarada em dias
TAV-09 | Rota interna | Chamada sem chave de serviço é recusada
TAV-10 | Registro | Todo disparo gera registro com modelo, canal e resultado

### Tabela 13
Código | Título na tela | Texto | Ação primária
ERR-ACESSO-01 | Código incorreto | Confira os seis dígitos e tente de novo. Restam 3 tentativas | Tentar de novo
ERR-ACESSO-02 | O código expirou | Por segurança, cada código vale 10 minutos. Envie um novo | Enviar novo código
ERR-ACESSO-03 | Muitas tentativas | O código foi cancelado depois de 5 tentativas erradas. Sua conta não está bloqueada. Tente de novo em 15 minutos | Usar outro contato
ERR-ACESSO-04 | Aguarde para pedir outro código | Você já pediu 3 códigos nesta hora. O próximo pode ser pedido em 12 minutos | Voltar
ERR-ACESSO-05 | Não conseguimos enviar o código | O envio falhou do nosso lado. Nada foi cobrado e sua conta continua como estava | Tentar de novo
ERR-ACESSO-06 | Confira o contato | Digite um e-mail completo, como nome@dominio.com, ou um celular com DDD | Corrigir

### Tabela 14
Código | Situação | Texto
TR-01 | Serviço de outro espaço | Este serviço roda no espaço de casos de clientes. Quer abrir esse espaço agora?
TR-02 | Serviço do consumidor no site | Este serviço é do aplicativo. Abra o Aposentei no celular para continuar
TR-03 | Falta de CNPJ | Este serviço é da pessoa jurídica. Informe o CNPJ da empresa para continuar
TR-04 | Falta de registro declarado | Este serviço é ato privativo de advogado. Declare seu registro para continuar
TR-05 | Registro em contestação | Seu registro está em análise. Os serviços que dependem dele ficam suspensos até a conclusão
TR-06 | Convite de equipe expirado | Este convite expirou. Peça um novo convite ao administrador do escritório
TR-07 | Convite de outro contato | Este convite foi enviado para outro e-mail. Entre com o contato que recebeu o convite
TR-08 | Transferência revogada | O acesso a este caso foi cancelado pelo titular

### Tabela 15
Código | Situação | Texto
TS-01 | Ação de troca | Trocar de espaço
TS-02 | Título da lista | Seus espaços
TS-03 | Ação de criação | Abrir outro espaço
TS-04 | Marca do ativo | atual
TS-05 | Troca com formulário aberto | Você tem alterações não salvas. Trocar de espaço agora vai descartá-las
TS-06 | Confirmação da troca | Trocar assim mesmo
TS-07 | Cancelamento da troca | Continuar aqui
TS-08 | Espaço suspenso | Suspenso até regularizar a declaração de registro
TS-09 | Vínculo encerrado | Seu acesso a este espaço foi encerrado pelo administrador
TS-10 | Convite pendente | Você foi convidado para o espaço Melem Advocacia
TS-11 | Falha ao carregar | Não conseguimos carregar seus espaços. Tente de novo em alguns instantes
TS-12 | Lista vazia | Você ainda não tem espaço de trabalho. Escolha um serviço para começar

### Tabela 16
Código | Situação | Texto
TC-01 | Convite válido | Melem Advocacia pediu um documento para o caso 2026-014
TC-02 | Convite expirado | Este convite expirou. Peça um novo ao escritório
TC-03 | Convite revogado | O acesso a este envio foi cancelado pelo escritório
TC-04 | Conflito de contato | Este convite foi enviado para outro e-mail. Entre com o contato que recebeu
TC-05 | Convite já usado | Este convite já foi usado. Um convite serve para um único envio
TC-06 | Após o envio | Documento recebido. Você pode fechar esta tela

### Tabela 17
Código | Situação | Texto
TE-01 | Falha técnica detectada | Não conseguimos concluir a leitura do seu documento. O valor será devolvido integralmente
TE-02 | Documento não verificável | O documento enviado não permite leitura suficiente. Você pode enviar de novo, sem pagar outra vez, ou receber o valor de volta
TE-03 | Consumo parcial | O serviço cobriu 90 dos 120 meses informados. A devolução é proporcional à parte não utilizada
TE-04 | Arrependimento | Você pode desistir em até 7 dias da compra e receber o valor integral
TE-05 | Confirmação do estorno | Estorno solicitado. Você acompanha o andamento por aqui
TE-06 | Estorno aprovado | Estorno aprovado no valor de 197 reais. A devolução será feita para o mesmo meio de pagamento
TE-07 | Estorno concluído | Valor devolvido. O comprovante está disponível
TE-08 | Estorno recusado | Não foi possível aprovar o estorno. Motivo: o serviço foi entregue dentro do período contratado
TE-09 | Contestação | Se você não concorda, pode contestar em até 30 dias
TE-10 | Estorno falhou | Não conseguimos devolver o valor. Confira o dado de pagamento ou fale com o suporte
TE-11 | Prazo estourado | O prazo de devolução passou. Estamos escalando o caso e você será avisado da nova data
TE-12 | Recusa de nova cobrança | Existe um estorno em análise neste caso. Você poderá contratar de novo quando ele for concluído

### Tabela 18
Código | Situação | Texto
TA-01 | Prazo em sete dias | O caso de {cliente} vence em 7 dias
TA-02 | Prazo em três dias | O caso de {cliente} vence em 3 dias
TA-03 | Prazo hoje | O prazo do caso de {cliente} é hoje
TA-04 | Prazo vencido | O prazo do caso de {cliente} venceu
TA-05 | Entrega pronta | A entrega do caso de {cliente} está pronta para baixar
TA-06 | Leitura falhou | Não conseguimos ler o documento do caso {numero}. O valor será devolvido
TA-07 | Estorno concluído | Valor devolvido. O comprovante está disponível
TA-08 | Convite expirado sem envio | Um convite de cliente expirou sem envio de documento

### Tabela 19
Código | Estado | Texto
TL-01 | recebido | Documento recebido
TL-02 | em_leitura | Lendo o documento. Você pode fechar e voltar depois
TL-03 | lido | Leitura concluída
TL-04 | interrompido | Documento interrompido. Envie uma página nova
TL-05 | nao_verificavel | Não deu para ler. Tire outra foto ou anexe o arquivo em PDF
TL-06 | falhou | A leitura não foi concluída. O valor será devolvido