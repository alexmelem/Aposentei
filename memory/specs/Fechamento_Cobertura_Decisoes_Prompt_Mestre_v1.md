CONFIDENCIAL
Fechamento de Cobertura, Decisões Pendentes e Prompt Mestre de Construção
As quinze rotas que estavam pendentes, a matriz que passa a fechar em setenta e nove rotas especificadas e zero pendentes, as cinco decisões de produto fechadas com recomendação e o prompt mestre que ordena a construção em oito fases
Versão 1.0
Data: 3 de dezembro de 2026
Autoria: Alex Albuquerque Jorge Melem, advogado
Documento confidencial. Circulação restrita à equipe de produto e aos responsáveis pela construção. Especificação de produto, não é parecer jurídico.
Sumário
Campo automático. Ao abrir o arquivo, o Word pergunta se deseja atualizar os campos: responda Sim para gerar o sumário e os números de página.
Sumário: pressione F9 no Word para atualizar os campos.
1. Escopo e natureza
Este arquivo fecha três pendências que impediam a construção e entrega a ordem em que ela deve acontecer. A primeira era a distribuição de cobertura, que apontava sessenta e quatro rotas especificadas e quinze pendentes quando o correto era sessenta e cinco e catorze, e que agora passa a setenta e nove e zero porque as quinze foram especificadas. A segunda era o conjunto de cinco decisões de produto que estavam abertas e travavam catálogo, papel e cobrança. A terceira era a ausência de um prompt que ordenasse a construção, porque especificação sem ordem vira construção fora de sequência.
Construção de produto com espaço de trabalho não começa pela tela. Começa pela autoridade que resolve o espaço, porque é ela que impede o vazamento, e toda tela construída antes dela precisa ser refeita depois. A ordem das oito fases existe por isso.
Tabela 1. Números fixos do fechamento
O QUE ESTE DOCUMENTO NÃO É
Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada, não existe repositório em execução e nada foi executado. As rotas, os textos e as decisões descrevem o que deve ser construído, e não o que existe. Nenhuma tela foi construída, nenhuma rota foi implementada e nenhum teste foi rodado.
2. As quinze rotas que estavam pendentes
Cada uma destas rotas correspondia a uma tela ou a uma aba que já existia no desenho e não tinha fonte de dado. A especificação abaixo fixa o contrato, o papel mínimo e a regra que não pode ser violada.
Tabela 2. Rotas de leitura do espaço
Tabela 3. Rotas de ciclo de vida do caso e do cliente
Tabela 4. Rotas financeiras e de assinatura no site
Tabela 5. Rotas de plataforma
Tabela 6. Rotas de convite e de conta
A ROTA QUE MERECE CONSTRUÇÃO SEPARADA
A R-55 é a única escrita de plataforma que muda cálculo de todos os espaços ao mesmo tempo. Ela precisa de quarentena, de confirmação por texto e de registro de autor, e não pode ser construída junto com as rotas de leitura. Publicar base normativa sem quarentena é o defeito que estraga o resultado de todo mundo em um clique.
3. O efeito na matriz
Com as quinze rotas especificadas, a matriz deixa de ter cobertura pendente. A tabela abaixo registra o antes e o depois. A composição continua a mesma nas setenta e nove linhas: trinta e nove rotas existentes, trinta e duas ausentes identificadas e oito de assinatura.
Tabela 7. Antes e depois
A divergência anterior não era de dado, era de estimativa. Eu havia declarado sessenta e cinco e catorze, e a contagem real deu sessenta e quatro e quinze. Com as quinze rotas especificadas, os dois números deixam de existir como problema, porque a coluna passa a ter um único valor em todas as linhas.
4. As cinco decisões fechadas
Cada decisão abaixo estava aberta e travava alguma parte da construção. A recomendação é única e está justificada, para não voltar à mesa.
Tabela 8. Decisões, recomendação e efeito
A DECISÃO QUE MAIS ECONOMIZA RETRABALHO
A segunda. Se o papel leitor for tratado como cliente do escritório, todo o módulo de convite, transferência e isolamento precisa ser refeito, porque o cliente passaria a ter acesso de leitura a caso de outros clientes. Fixar leitor como interno agora custa uma frase e evita reescrever três módulos depois.
5. Prompt mestre de construção
O prompt abaixo é o documento que se entrega ao construtor. Ele fixa a ordem das oito fases, os invariantes, as proibições e o critério de aceite de cada fase. A ordem não é sugestão: cada fase depende da anterior.
prompt_mestre_construcao.md
Construa o produto Aposentei na ordem das oito fases abaixo. Não avance de fase sem que os testes da fase anterior passem. Se uma fase for impossível como descrita, pare e diga qual, em vez de contornar.
REGRA ZERO. A aplicação parte do zero. Não existe código anterior. Toda decisão de arquitetura precisa caber em documento único por agregado, sem esquema relacional paralelo e sem transação onde documento único resolve.
REGRA DE AUTORIDADE. Nenhuma rota aceita identificador de espaço, papel ou tipo de espaço vindo do cliente. A resolução de espaço é função única, aplicada na autoridade, em dez passos: identificar conta pela sessão, ler superfície, montar vínculos ativos, escolher espaço, conferir vínculo, conferir superfície contra tipo de espaço, conferir papel, conferir registro declarado quando for ato privativo, injetar contexto, gravar evento. As recusas de vínculo, superfície e papel usam o mesmo corpo, o mesmo status e a mesma mensagem.
REGRA DE IDEMPOTÊNCIA. Toda escrita que gera cobrança, execução ou criação de espaço exige chave de idempotência. A mesma chave devolve a mesma resposta. A mesma chave com conteúdo diferente é recusada. Sem chave, a requisição é recusada.
REGRA DE TEXTO. Todo texto de tela vem do banco de textos com código. É proibido escrever rótulo novo no código. As expressões ocorreu um erro inesperado, contato não cadastrado, e-mail não encontrado, usuário não existe, conta não localizada, verifique seus dados e você tem direito não podem aparecer em nenhuma tela.
REGRA DE BOTÃO. Nenhum botão sem destino. Se a rota não existir, o botão não aparece. Erro de validação mostra erro no campo com identificador e nunca redireciona para o suporte.
FASE 1, ACESSO E IDENTIDADE. Construa acesso sem senha com código de seis dígitos, validade de dez minutos, cinco tentativas por código, três códigos por hora por contato e dez por dia por dispositivo, sessão de trinta dias com lista de dispositivos. Implemente os seis estados de erro com texto literal. Implemente anti-enumeração nas três camadas: resposta idêntica em corpo, status e cabeçalhos, tempo equalizado e registro de tentativa gravado também para contato inexistente. Entregue as quinze verificações de acesso, incluindo a varredura das cinco expressões proibidas e a prova de que o código não aparece em log.
FASE 2, CONTA, ESPAÇO E AUTORIDADE. Construa as quatro entidades, conta, espaço, vínculo e caso, com as listas fechadas de tipo de espaço em quatro valores, papel em cinco valores, estado de vínculo em quatro e estado de espaço em três. Construa a função única de resolução com os dez passos. Construa a criação de espaço a partir do catálogo do serviço escolhido, com as exigências: espaço contábil exige declaração de registro do administrador, espaço de empresa exige CNPJ, espaço de escritório pede nome, e o criador recebe papel de administrador. Construa o seletor de cabeçalho com os seis estados, incluindo vínculo removido durante a sessão. Entregue os vinte testes de isolamento, inclusive os quatro que enviam identificador de espaço e papel pelo cliente e provam que o sistema ignora.
FASE 3, CATÁLOGO E CARGA. Carregue os quarenta e sete serviços com perfil, espaço exigido, status, saída, etiqueta e componente. Aplique as quatro etiquetas. Aplique a regra de densidade com os quatro parâmetros para conteúdo variável. Nenhuma tela pode ter rolagem horizontal, fonte reduzida para caber ou item oculto sem contagem visível.
FASE 4, APLICATIVO DO CONSUMIDOR. Construa o diagnóstico gratuito em sete etapas, sem documento, com identificação apenas entre o resultado parcial e o próximo passo. Construa o envio de documento com captura por página, o disparo da leitura com os seis estados e a tela de espera que nomeia a etapa. Construa a contratação com preço obrigatório antes do botão e a entrega com aviso de escopo acima do botão. Toda tela do consumidor exibe preço em real e nenhum indicador na primeira dobra. Entregue as trinta e sete rotas do aplicativo, todas resolvidas por sessão e nenhuma com identificador de espaço no caminho.
FASE 5, SITE PROFISSIONAL. Construa carteira, caso, documento, serviço e entrega, com as permissões da matriz. Implemente o bloqueio dos três serviços de ato privativo sem registro declarado vigente. Implemente a recusa com oferta do espaço correto para os seis serviços contábeis bloqueados, nunca recusa seca. Implemente as quinze rotas fechadas nesta etapa, com destaque para a R-48, que devolve prazo em texto, e para a R-55, que grava base normativa em quarentena antes de publicar.
FASE 6, ASSINATURA E FINANCEIRO. Construa as oito rotas de assinatura separadas do fluxo de serviço. Plano não cria caso e não usa rota de pagamento de caso. Implemente os oito estados de assinatura e os seis de cobrança, com tolerância de três dias antes de suspender e aviso no primeiro dia de atraso. Implemente cancelamento agendado com uso até o fim do ciclo, proporcionalidade na troca de plano e arrependimento de sete dias. Implemente a alternância entre mensal e anual, com valor anual equivalente a onze mensalidades. Entregue os dezesseis testes de assinatura, sendo os dois primeiros de idempotência de criação e de cobrança.
FASE 7, ESTORNO, CONVITE E AVISOS. Construa estorno com quatro gatilhos, sete estados e prazo de sete dias contado do pedido, com estado de falha que pede dado novo. Construa o convite de cliente com escopo de uma ação, uso único, sete dias e revogação imediata. Construa avisos com oito rotas, sete modelos, janela de envio entre oito e vinte e uma horas, bloqueio de repetição no mesmo dia e silêncio para caso encerrado e vínculo removido. Entregue os testes de estorno, de convite e de avisos.
FASE 8, DIREITOS DO TITULAR E PLATAFORMA. Construa os doze direitos com prazo, canal e limite declarado, com o limite visível antes do clique de exclusão. Construa as rotas de plataforma, incluindo a publicação de base normativa com quarentena, confirmação por texto e registro de autor. Entregue as verificações de exportação dentro de quinze dias e de exclusão que apaga dado pessoal e preserva retenção legal.
CRITÉRIO DE ACEITE GLOBAL. Nenhuma fase é considerada pronta por inspeção visual. Cada fase entrega seus testes, e o teste precisa reprovar antes da correção. A soma dos testes é cento e vinte e sete: quinze de acesso, vinte de isolamento, dezesseis de assinatura, dezesseis de estorno, oito de convite, dez de avisos, quatorze do contrato do aplicativo e vinte e oito do contrato de rotas do site.
PROIBIÇÕES, VALEM PARA TODA ENTREGA:
1. Nenhum módulo sem teste que reprove antes da correção.
2. Nenhum esquema relacional em documento; nenhuma transação onde documento único resolve.
3. Nenhum agente, sigla, tese ou termo fora da base passa em silêncio.
4. Nenhum dispositivo, tese ou precedente fora da base curada.
5. Nenhum texto promete resultado, chance, percentual ou prazo de órgão.
6. Nenhuma proteção de banco simulada.
7. Nenhum botão sem rota declarada.
8. Nenhum identificador de espaço aceito do cliente.
9. Nenhuma cobrança sem chave de idempotência.
10. Nenhum texto de tela escrito fora do banco de textos.
Se alguma destas for impossível nesta entrega, pare e diga qual, em vez de contornar.
As referências legais entram aqui apenas como contexto de produto, para dizer onde cada uma toca a construção. A Lei 8.906/1994 e o Decreto-Lei 9.295/1946 orientam a regra de ato privativo e de registro declarado que a fase 5 verifica, e é delas que vem o bloqueio dos três serviços de ato privativo sem registro declarado vigente. A Lei 13.709/2018 orienta os doze direitos do titular, o prazo de quinze dias para exportação e o limite visível antes do clique de exclusão da fase 8. A Lei 8.078/1990 orienta o arrependimento de sete dias, a informação de preço antes do botão e o comprovante como prova de pagamento. Nenhuma dessas referências é conclusão jurídica e nenhuma delas substitui análise própria.
6. O que não construir agora
A ordem importa tanto pelo que vem primeiro quanto pelo que fica para depois. Três blocos não entram nesta construção, e tentar construí-los antes das fases 1 e 2 faz retrabalho.
Tabela 9. Fora de escopo nesta rodada
7. Limite desta entrega
Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada e não existe repositório em execução, e nada foi executado. As quinze rotas, as cinco decisões e o prompt mestre descrevem o que deve ser construído, e não o que existe. As referências legais aparecem em contexto de produto e não constituem conclusão jurídica. A planilha consolidada na versão dois acompanha este arquivo e traz as setenta e nove rotas com cobertura especificada e as quarenta e uma verificações fechadas.
Anexo A. Checklist de fechamento
1. as quinze rotas estão especificadas com papel mínimo e regra;
2. a coluna de cobertura tem valor único em todas as setenta e nove linhas;
3. as quarenta e uma verificações fecham;
4. o Guia de orientação para defesa administrativa da empresa recebe etiqueta de subsídio;
5. a contagem de serviços com etiqueta de subsídio passa a quatro;
6. o papel leitor está definido como interno e nenhum cliente recebe esse papel;
7. o limite de quatro espaços ativos por conta está implementado;
8. escritório não abre espaço para cliente pessoa jurídica;
9. a alternância entre mensal e anual está no escopo com onze mensalidades;
10. o prompt mestre tem oito fases com dependência declarada;
11. os cento e vinte e sete testes estão distribuídos pelas fases;
12. as dez proibições estão no prompt;
13. a R-55 exige quarentena e confirmação por texto;
14. nenhuma fase é aprovada por inspeção visual.
Quando a cobertura fecha em cem por cento e a decisão está escrita, o que resta não é dúvida de produto, é trabalho de construção.

### Tabela 0
Dimensão | Valor
Rotas totais | 79, sendo 39 existentes, 32 ausentes identificadas e 8 de assinatura
Cobertura especificada | 79 rotas com cobertura especificada e 0 pendentes
Fechadas nesta etapa | 15 rotas, com papel mínimo e regra
Decisões de produto | 5 decisões fechadas, cada uma com recomendação única
Fases de construção | 8 fases no prompt mestre, com dependência declarada
Textos de tela no banco | 51, sendo 6 de acesso, 8 de recusa de espaço, 12 de seletor, 6 de convite de cliente, 12 de estorno, 8 de avisos e 6 de leitura, além dos textos novos citados neste arquivo
Papéis de espaço | 5 papéis
Regras de permissão | 10 regras
Tipos de espaço de trabalho | 4 tipos
Serviços no catálogo | 47 serviços, com 41 liberados e 6 bloqueados
Registro na Ordem | 3 serviços que exigem registro na Ordem
Testes especificados | 127, sendo 20 de isolamento, 16 de assinatura, 16 de estorno, 8 de convite, 10 de avisos e 15 de acesso, mais 14 do contrato do aplicativo e 28 do contrato de rotas do site
Prazos | 7 dias de token de convite e de transferência, 7 dias de arrependimento e 30 dias de sessão
Sistema visual | papel #FFFFFF, tinta #1F1F1F, apoio #7C8583, régua #E8E3D9, destaque #D0613A e âmbar #F2A65A

### Tabela 1
Código | Método e rota | O que devolve | Papel mínimo | Regra
R-48 | GET /painel | As doze linhas do painel do espaço, ordenadas por prazo. | Leitor | Prazo sempre em texto, Hoje, 3 dias, Vencido, nunca data absoluta. Sem gráfico, sem indicador e sem média.
R-49 | GET /espacos/:id/entregas | Entregas no nível do espaço, fora do caso, com serviço, data e nível. | Leitor | Dez por vez, com contagem do restante, filtro por serviço e por período, ordenação por data decrescente.
R-50 | GET /espacos/:id/exposicao | Exposição ao risco agregada por função. | Leitor | Nunca devolve nome de trabalhador, apenas função, faixa e contagem. Oito faixas antes de expandir, com contagem do restante.
R-51 | GET /espacos/:id/funcoes | Funções da empresa com estado de auto de infração. | Assistente | Oito faixas antes de expandir, com contagem e ordenação por risco decrescente.
R-52 | GET /espacos/:id/servicos | Catálogo filtrado pelo tipo do espaço, com crédito e nível de entrega. | Leitor | Crédito visível no profissional e proibido no consumidor. Preço em real não aparece no profissional, porque ali a unidade é crédito.

### Tabela 2
Código | Método e rota | O que faz | Papel mínimo | Regra
R-56 | PATCH /casos/:id/responsavel | Reatribui o responsável técnico. | Responsável técnico | O caso nunca fica sem responsável. Quando houver serviço de ato privativo em curso, o novo responsável precisa de registro declarado vigente.
R-57 | POST /casos/:id/fechamento | Fecha e reabre o caso. | Responsável técnico | Fechar exige pendência zerada e entrega gerada. Reabrir preserva histórico e exige motivo escrito com registro de autor e data.
R-59 | DELETE /espacos/:id/clientes/:id | Remove cliente do espaço. | Administrador | Recusa quando houver caso aberto. Remove o vínculo e preserva caso fechado pelo prazo de guarda declarado.
R-64 | DELETE /espacos/:id/convites/:id | Cancela convite pendente. | Administrador | Invalida o token na hora. Convite já aceito não é cancelado, e sim removido o vínculo, que é operação diferente e exige outro caminho.

### Tabela 3
Código | Método e rota | O que faz | Papel mínimo | Regra
R-61 | POST /espacos/:id/creditos | Compra pacote de crédito avulso. | Administrador | Valor vem do catálogo, chave de idempotência obrigatória, e o crédito entra no extrato do espaço, nunca no extrato da conta.

### Tabela 4
Código | Método e rota | O que faz | Papel mínimo | Regra
R-53 | GET /plataforma/escritorios | Lista escritórios para atendimento. | Papel de plataforma | Devolve dado de conta, plano e consumo, nunca dado de caso ou de cliente. Vinte por vez, com contagem.
R-54 | GET /plataforma/catalogo | Confere o catálogo com preço, crédito e nível. | Papel de plataforma | Devolve a versão vigente e a versão em quarentena lado a lado, para comparação antes da publicação.
R-55 | POST /plataforma/base-normativa | Grava a base normativa em quarentena e publica a versão vigente. | Papel de plataforma | Duas etapas obrigatórias: gravar em quarentena e publicar. Publicar exige confirmação por texto e registra autor, data e versão anterior. É a única rota de escrita da administração que altera cálculo de todos os espaços.

### Tabela 5
Código | Método e rota | O que faz | Papel mínimo | Regra
R-67 | POST /casos/:id/convites | Convida o cliente a enviar documento. | Responsável técnico | Escopo de uma única ação, token de uso único por sete dias, abre apenas o caso e nunca a carteira, e não revela nome de escritório antes de validar o token.
R-69 | GET /app/conta | Área pessoal do profissional dentro do aplicativo. | Titular | Mesma identidade das duas superfícies, devolve apenas vínculo de consumidor, e nunca expõe espaço de escritório no aplicativo.

### Tabela 6
Item | Antes | Depois
Rotas totais | 79 | 79
Rotas com cobertura especificada | 64 pela contagem real, 65 pela minha estimativa | 79
Rotas com cobertura pendente | 15 pela contagem real, 14 pela minha estimativa | 0
Verificações que fecham | 39 de 41 | 41 de 41

### Tabela 7
Decisão | Recomendação | Motivo | Efeito no sistema
Etiqueta do Guia de orientação para defesa administrativa da empresa | Recebe etiqueta de subsídio, ET-02. | Entrega documento com faixa de modelo e não argumento redigido, que é a definição de subsídio. O equivalente contábil já tem a etiqueta, e duas entregas iguais com rótulos diferentes ensinam o cliente a desconfiar do rótulo. | Uma linha de catálogo muda, e a contagem de serviços com etiqueta de subsídio passa de três para quatro.
Papel leitor, interno ou cliente do escritório | Interno, sempre. Cliente nunca é papel de espaço. | O leitor cobre estagiário, sócio em leitura e auditor, e o cliente entra pelo aplicativo com transferência de caso ou convite de envio. Se leitor fosse cliente, o cliente veria a carteira, que é o vazamento que a especificação existe para impedir. | Nenhuma rota nova. Os nove invariantes de isolamento continuam válidos sem exceção, e o convite de cliente permanece com escopo de uma ação.
Quantidade de espaços por conta | Até quatro espaços ativos por conta, com qualquer combinação de tipo, e um por CNPJ. | O seletor de cabeçalho foi desenhado para lista curta, e lista longa no cabeçalho não tem solução boa em tela pequena. O limite entra como regra de conta. | A criação do quinto espaço é recusada com texto próprio, e o seletor nunca precisa comportar mais de quatro itens.
Escritório abrindo espaço para cliente pessoa jurídica | Não. Empresa é espaço da própria empresa. | Quando o escritório atende pessoa jurídica, abre caso dentro do próprio espaço com o cliente pessoa jurídica cadastrado. Permitir isso duplicaria plano, duplicaria fatura e criaria dúvida sobre de quem é o dado. | Simplifica o modelo. Um único tipo de espaço por vínculo de trabalho, e o caso carrega o tipo de cliente, não o tipo de espaço.
Alternância entre cobrança mensal e anual | Entra no escopo, com anual equivalente a onze mensalidades. | As duas telas de plano já prometem desconto anual e não existe controle de periodicidade. Prometer e não executar é o mesmo defeito do estorno, que já corrigimos. | Duas rotas de leitura passam a aceitar o parâmetro de periodicidade, e o valor anual entra na tabela de catálogo com vigência própria.

### Tabela 8
Bloco | Por que fica para depois | Quando entra
Integração com conselho de classe | O registro profissional é declaratório por decisão de produto, e integração não muda o comportamento da autoridade. | Depois da fase 8, como melhoria.
Emissão de nota fiscal | O comprovante resolve a prova de pagamento, e nota fiscal depende de provedor externo. | Depois do primeiro cliente pagante.
Aplicativo nativo em loja | O aplicativo é web progressivo, e a fase 4 entrega o mesmo resultado sem custo de publicação. | Depois de validar retenção em produto real.