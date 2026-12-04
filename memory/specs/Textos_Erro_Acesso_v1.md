CONFIDENCIAL
Textos de Erro do Acesso e Prompt do Módulo de Acesso
Os seis estados de erro do acesso sem senha, com texto literal, identificador e ação, a regra de anti-enumeração aplicada ao texto e o prompt de construção do módulo com os testes de aceite
Versão 1.0
Data: 3 de dezembro de 2026
Autoria: Alex Albuquerque Jorge Melem, advogado
Documento confidencial. Circulação restrita à equipe de produto e aos responsáveis pela construção.
Especificação de produto. Não é parecer jurídico.
Sumário
Sumário: pressione F9 no Word para atualizar os campos.
Sumário do documento. Pressione F9 no Word para gerar a lista.
1. O que este arquivo entrega
O acesso sem senha resolve o problema da senha esquecida e cria três problemas novos, que são os estados de falha do código. Este arquivo fecha a redação dos seis estados possíveis, define o identificador que o suporte usa para localizar o caso, e entrega o prompt que constrói o módulo com os testes que impedem a enumeração de contas.
Nenhum dos seis textos diz se o contato existe. Essa é a regra que governa todos eles, e está detalhada na seção 4. Um texto bem escrito que revela se o e-mail está cadastrado transforma a tela de acesso em consulta pública de base de clientes.
Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada e nada foi executado.
Números fixos desta especificação
Os valores abaixo valem em todo o documento, nas tabelas, nos textos literais e no prompt, e não admitem variação de redação: seis estados de erro; código de seis dígitos; validade de dez minutos por código; limite de cinco tentativas por código; limite de três códigos por hora por contato; limite de dez códigos por dia por dispositivo; espera de quinze minutos após excesso de tentativas; espera de quinze minutos após excesso de pedidos por hora; sessão longa com trinta dias; cinco perfis, sendo consumidor, escritório, contábil, empresa e administração; doze componentes de interface.
O sistema visual é claro e vale para as seis telas de estado: papel #FFFFFF, tinta #1F1F1F, apoio #7C8583, régua #E8E3D9 e destaque #D0613A.
2. Os seis estados de erro
Cada estado tem um código de seis dígitos, um texto próprio e uma ação. O identificador ERR-ACESSO-XX aparece em texto pequeno no rodapé da tela, para o suporte localizar o caso, e não aparece em resposta de API nem em mensagem de erro de servidor.
Estados, quando aparecem e o que substituem
3. Os textos, palavra por palavra
Cada bloco traz o estado, o título, o corpo, a ação e o identificador. O texto é literal e não pode ser parafraseado na construção. O título aparece em negrito na tela; o corpo, em tinta #1F1F1F sobre papel #FFFFFF; a ação primária usa o destaque #D0613A; o identificador fica em texto pequeno, na cor de apoio #7C8583, acima da régua #E8E3D9 que fecha o rodapé da tela.
ERR-ACESSO-01, código incorreto
ERR-ACESSO-02, código expirado
ERR-ACESSO-03, tentativas excessivas
ERR-ACESSO-04, reenvio bloqueado
ERR-ACESSO-05, falha no envio
ERR-ACESSO-06, contato inválido
Regras de redação por estado
4. A regra de anti-enumeração aplicada ao texto
Anti-enumeração é impedir que alguém descubra, por tentativa, quais contatos têm conta. Ela se aplica em três camadas, e a terceira é a que quase sempre falta.
As três camadas
Comportamento esperado em cada caso
5. Prompt de construção do módulo de acesso
O prompt abaixo constrói o módulo com os seis estados, os limites e os testes de anti-enumeração. Ele não cria senha e não cria tela de cadastro separada. O texto é para colar inteiro, sem paráfrase.
O prompt cita a Lei 13.709/2018 apenas para a base legal do registro de acesso, que é a execução do contrato. A Lei 8.078/1990 entra no desenho da tela na medida em que o texto exibido ao consumidor precisa ser claro e não pode induzir a erro sobre a existência de conta: é exigência de informação adequada aplicada a produto, não análise de caso concreto.
6. Testes de aceite do acesso
Os quinze testes abaixo são o critério de aceite do módulo. Cada linha vira um teste automatizado que reprova antes da correção e passa depois dela.
Verificações
7. Limite desta entrega
Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada e não existe repositório em execução, e nada foi executado. Os seis textos são especificação de redação e as telas correspondentes ainda não existem. O código citado é referência de contrato e não foi compilado. A política de retenção de noventa dias é proposta e depende de decisão registrada no documento de tratamento de dados pessoais.
Nenhuma citação de lei aqui substitui análise de caso concreto. A Lei 13.709/2018 e a Lei 8.078/1990 aparecem como referência de desenho de produto, e o enquadramento de qualquer situação real depende de avaliação própria.
Anexo A. Checklist de fechamento do acesso
Doze itens verificados antes da entrega do módulo. Cada item é binário: existe ou não existe.
1. os seis estados existem no código com o identificador correspondente;
2. nenhuma tela diz se o contato existe;
3. a resposta de solicitação é idêntica nos dois casos;
4. o tempo de resposta é equalizado;
5. o registro de tentativa é gravado para contato sem conta;
6. o código é gravado apenas como resumo com sal;
7. o código é de uso único;
8. novo código invalida o anterior;
9. os três limites estão no servidor;
10. a sessão de trinta dias funciona com encerramento por dispositivo;
11. nenhuma rota aceita escritório vindo do cliente;
12. os quinze testes passam antes da entrega.
Acesso sem senha troca um problema de memória por um problema de texto, e o texto é o que decide se a tela informa ou entrega a base.

### Tabela 0
A REGRA QUE GOVERNA TODOS OS SEIS / O sistema nunca confirma, nem nega, a existência de uma conta. A tela de acesso responde igual para contato cadastrado e para contato inexistente. A diferença só aparece onde não é observável de fora, que é na entrega do código.

### Tabela 1
Código | Estado | Quando aparece | O que substitui
ERR-ACESSO-01 | Código incorreto | O código digitado não corresponde ao emitido e ainda há tentativas disponíveis. | Substitui a mensagem genérica de senha errada.
ERR-ACESSO-02 | Código expirado | Passaram mais de dez minutos da emissão. | Substitui a mensagem de link expirado.
ERR-ACESSO-03 | Tentativas excessivas | O código foi cancelado após cinco erros. | Substitui a mensagem de conta bloqueada, que aqui não existe.
ERR-ACESSO-04 | Reenvio bloqueado | Foram pedidos três códigos na mesma hora. | Substitui a mensagem de captcha.
ERR-ACESSO-05 | Falha no envio | O provedor de e-mail ou de mensagem falhou. | Substitui a mensagem de erro inesperado.
ERR-ACESSO-06 | Contato inválido | O valor digitado não tem formato de e-mail nem de celular. | Substitui a mensagem de usuário não encontrado.

### Tabela 2
O QUE NUNCA PODE APARECER / As expressões contato não cadastrado, e-mail não encontrado, usuário não existe, conta não localizada e verifique seus dados não podem aparecer em nenhuma das seis telas. Todas revelam existência de conta, e todas transformam a tela de acesso em ferramenta de varredura.

### Tabela 3
Estado: codigo_incorreto / Titulo: Código incorreto / Corpo: Confira os seis dígitos e tente de novo. Restam 3 tentativas. / Acao primaria: Tentar de novo / Acao secundaria: Receber um novo código / Identificador no rodapé: ERR-ACESSO-01

### Tabela 4
Estado: codigo_expirado / Titulo: O código expirou / Corpo: Por segurança, cada código vale 10 minutos. Envie um novo para alex@email.com. / Acao primaria: Enviar novo código / Acao secundaria: Trocar o e-mail ou WhatsApp / Identificador no rodapé: ERR-ACESSO-02

### Tabela 5
Estado: tentativas_excessivas / Titulo: Muitas tentativas / Corpo: O código foi cancelado depois de 5 tentativas erradas. Sua conta não está bloqueada. Tente de novo em 15 minutos. / Acao primaria: Usar outro contato / Acao secundaria: Falar com o suporte / Identificador no rodapé: ERR-ACESSO-03

### Tabela 6
Estado: reenvio_bloqueado / Titulo: Aguarde para pedir outro código / Corpo: Você já pediu 3 códigos nesta hora. O próximo pode ser pedido em 12 minutos. / Acao primaria: Voltar / Acao secundaria: Falar com o suporte / Identificador no rodapé: ERR-ACESSO-04

### Tabela 7
Estado: falha_no_envio / Titulo: Não conseguimos enviar o código / Corpo: O envio falhou do nosso lado. Nada foi cobrado e sua conta continua como estava. Tente de novo em alguns instantes. / Acao primaria: Tentar de novo / Acao secundaria: Usar outro contato / Identificador no rodapé: ERR-ACESSO-05

### Tabela 8
Estado: contato_invalido / Titulo: Confira o contato / Corpo: Digite um e-mail completo, como nome@dominio.com, ou um celular com DDD. / Acao primaria: Corrigir / Acao secundaria: nenhuma / Identificador no rodapé: ERR-ACESSO-06

### Tabela 9
Estado | Regra | Motivo
ERR-ACESSO-01 | A contagem de tentativas aparece em texto. | Contador em número não comunica a consequência.
ERR-ACESSO-02 | O destino é mascarado quando for e-mail. | Reduz exposição em tela compartilhada.
ERR-ACESSO-03 | Diz que a conta não está bloqueada. | Evita chamado de suporte por medo de perda de acesso.
ERR-ACESSO-04 | Informa o prazo exato, em minutos. | Prazo vago gera tentativa repetida e novo erro.
ERR-ACESSO-05 | Diz que nada foi cobrado. | A pessoa acabou de informar dado e teme cobrança.
ERR-ACESSO-06 | Dá exemplo de formato correto. | Corrigir sem exemplo produz o mesmo erro.

### Tabela 10
Camada | O que faz | Onde falha
Texto | Responde igual para contato existente e inexistente. | Falha quando uma tela do fluxo mostra mensagem diferente.
Tempo | Responde em tempo semelhante nos dois casos. | Falha quando a verificação de contato inexistente retorna antes de gerar o código.
Efeito colateral | Só o contato existente recebe mensagem. | Falha quando o sistema oferece reenvio imediato apenas para contato inexistente.

### Tabela 11
A CAMADA QUE QUASE SEMPRE FALTA / O texto e o tempo podem estar perfeitos e o fluxo ainda vazar. Basta o sistema oferecer, para contato inexistente, uma resposta mais rápida na segunda tentativa, ou permitir tentativa ilimitada porque não há o que bloquear. A verificação precisa ser aplicada no mesmo caminho, com o mesmo registro, para os dois casos.

### Tabela 12
Situação | Resposta ao usuário | Comportamento interno
Contato com conta | Tela de código, sem indicação de que a conta existe. | Código emitido e enviado.
Contato sem conta | Tela de código, idêntica. | Nenhum código emitido, com tempo de resposta equalizado.
Contato sem conta que tenta cinco vezes | Mesmo erro de tentativas excessivas. | Registro de tentativa gravado do mesmo modo.
Contato com conta que confirma o código | Sessão criada, conta existente carregada. | Conta nova criada no mesmo ato.
Contato sem conta que confirma qualquer código | Erro de código incorreto. | Nenhum registro de conta é criado.

### Tabela 13
PROMPT. MÓDULO DE ACESSO SEM SENHA / Construa o módulo de acesso sem senha, com código de seis dígitos, e os seis estados de erro definidos nesta etapa. / Escopo. Não existe senha em nenhum ponto do sistema. Não existe tela de cadastro separada: o primeiro acesso cria a conta no mesmo ato em que o código é confirmado. Não existe login social e não existe captcha. / Fluxo. O usuário informa um contato, que pode ser e-mail ou celular com DDD. O sistema valida apenas o formato. O sistema responde sempre com a tela de digitação de código, independentemente de o contato ter conta ou não. O usuário digita seis dígitos. Se o código estiver correto, válido e não usado, o sistema cria a sessão e, quando não houver conta, cria a conta com o papel de consumidor. Se estiver incorreto, expirado, já usado ou bloqueado, o sistema responde com o estado correspondente, sem revelar existência de conta em nenhum momento. / Regras de código. O código tem seis dígitos, gerado por fonte criptográfica, gravado apenas como resumo criptográfico com sal, com data de expiração de dez minutos. O código é de uso único: ao ser confirmado, é invalidado. A emissão de um novo código invalida todos os anteriores do mesmo contato. A comparação é feita em tempo constante. / Limites, aplicados no servidor e por contato. Cinco tentativas por código. O código é cancelado na sexta tentativa, e o estado passa a ser tentativas excessivas por quinze minutos. Três códigos por hora por contato. O quarto pedido na mesma hora é recusado com o estado de reenvio bloqueado, informando o tempo restante em minutos. Dez códigos por dia por dispositivo. O limite por dispositivo é registrado por identificador de dispositivo e por endereço de rede, e não bloqueia outros dispositivos da mesma conta. / Sessão. Duração de trinta dias, renovada por uso, com lista de dispositivos na tela de conta e ação de encerrar sessão por dispositivo. Nenhuma rota do produto aceita identificador de escritório vindo do cliente: o papel e o vínculo de escritório são resolvidos no servidor a partir da sessão. / Os seis estados de erro. Implemente exatamente estes estados, com os textos literais desta etapa, sem paráfrase: codigo_incorreto com ERR-ACESSO-01, codigo_expirado com ERR-ACESSO-02, tentativas_excessivas com ERR-ACESSO-03, reenvio_bloqueado com ERR-ACESSO-04, falha_no_envio com ERR-ACESSO-05 e contato_invalido com ERR-ACESSO-06. O identificador aparece em texto pequeno no rodapé da tela, para o suporte localizar o caso, e não aparece em mensagem de erro de servidor nem em resposta de API. Falha do provedor de e-mail ou de mensagem mapeia para falha_no_envio, nunca para erro genérico. / Anti-enumeração, obrigatória. A resposta de solicitação de código deve ser idêntica em corpo, em código de status e em cabeçalhos para contato com conta e sem conta. O tempo de resposta deve ser equalizado, executando o mesmo trabalho de gravação e o mesmo atraso mínimo nos dois casos, de modo que a diferença observável fique abaixo do ruído de rede. Para contato sem conta, nenhum código é emitido, mas o registro de tentativa e o controle de limite são gravados do mesmo modo. Nenhuma rota pode informar se um contato existe. Nenhuma mensagem de erro pode conter as expressões contato não cadastrado, e-mail não encontrado, usuário não existe, conta não localizada ou verifique seus dados. / Registro e privacidade. Registre evento de acesso com data, resultado, identificador de dispositivo e endereço de rede, sem gravar o código em texto. O código em texto só existe na mensagem enviada ao titular. A política de retenção do registro de acesso é de noventa dias, e a base legal do tratamento é a execução do contrato, na forma da Lei 13.709/2018. / Entrega. Rotas de solicitar código, confirmar código e encerrar sessão, com as validações no servidor, o registro de tentativa, o controle de limite e a sessão. Entregue também as seis telas de estado, com os textos literais e o identificador no rodapé. / Critério de aceite, verificado por teste automatizado. Primeiro, solicitar código para contato com conta e para contato sem conta devolve o mesmo corpo, o mesmo código de status e a mesma estrutura de cabeçalhos. Segundo, a diferença de tempo entre os dois casos fica abaixo do limite declarado no teste. Terceiro, cinco tentativas erradas cancelam o código e a sexta retorna tentativas_excessivas. Quatro, o quarto pedido de código na mesma hora retorna reenvio_bloqueado com o tempo restante em minutos. Cinco, um código confirmado não pode ser usado uma segunda vez. Seis, emitir novo código invalida o anterior. Sete, nenhuma resposta de nenhuma rota contém as cinco expressões proibidas. Oito, nenhuma rota aceita identificador de escritório vindo do cliente. Nove, a falha do provedor mapeia para falha_no_envio. Dez, o código não aparece em nenhum registro de log. / PROIBIÇÕES, VALEM PARA TODA ENTREGA: / 1. Nenhum módulo sem teste que reprove antes da correção. / 2. Nenhum esquema relacional em documento; nenhuma transação onde documento único resolve. / 3. Nenhum agente, sigla, tese ou termo fora da base passa em silêncio. / 4. Nenhum dispositivo, tese ou precedente fora da base curada. / 5. Nenhum texto promete resultado, chance, percentual ou prazo de órgão. / 6. Nenhuma proteção de banco simulada. / Se alguma destas for impossível nesta entrega, pare e diga qual, em vez de contornar.

### Tabela 14
ID | O que verifica | Critério
TAC-01 | Paridade de resposta entre contato com e sem conta. | Corpo, status e cabeçalhos idênticos.
TAC-02 | Paridade de tempo entre os dois casos. | Diferença abaixo do limite declarado.
TAC-03 | Registro de tentativa para contato sem conta. | Registro gravado igual ao do contato com conta.
TAC-04 | Cinco tentativas erradas. | Código cancelado e estado de tentativas excessivas.
TAC-05 | Sexta tentativa. | Recusa com espera de quinze minutos.
TAC-06 | Quarto código na mesma hora. | Estado de reenvio bloqueado com minutos restantes.
TAC-07 | Décimo primeiro código no mesmo dia e dispositivo. | Recusa registrada.
TAC-08 | Reuso de código confirmado. | Recusa.
TAC-09 | Novo código invalida o anterior. | Código antigo recusado.
TAC-10 | Expiração em dez minutos. | Código recusado após o prazo.
TAC-11 | Varredura das cinco expressões proibidas. | Zero ocorrências em todas as rotas.
TAC-12 | Identificador de escritório vindo do cliente. | Ignorado, com papel resolvido no servidor.
TAC-13 | Falha do provedor. | Estado de falha no envio, nunca erro genérico.
TAC-14 | Código em log. | Zero ocorrências de código em texto nos registros.
TAC-15 | Sessão de trinta dias. | Expiração correta e encerramento por dispositivo funcionando.