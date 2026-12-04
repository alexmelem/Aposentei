CONFIDENCIAL
Primeiro Ato, Conta com Múltiplos Espaços e Navegação entre Aplicativo e Site
As três portas de entrada, a tela de primeiro ato, o mapeamento de serviço para perfil, a regra de registro profissional declarado, o modelo de conta com múltiplos espaços de trabalho e os quatro sentidos de navegação entre aplicativo e site
Versão 1.0
Data: 3 de dezembro de 2026
Autoria: Alex Albuquerque Jorge Melem, advogado
Natureza: especificação de produto. Não é parecer jurídico.
Documento confidencial. Circulação restrita à equipe de produto e aos responsáveis pela conta.
Sumário
Sumário: pressione F9 no Word para atualizar os campos.
1. O QUE ESTE ARQUIVO FECHA
Faltava decidir o que acontece no primeiro segundo depois do login de quem ainda não tem conta configurada. Este arquivo fecha isso com três portas de entrada, uma tela de primeiro ato que não pergunta profissão, um motor que cria o espaço de trabalho a partir do serviço escolhido, uma regra de registro profissional declarado e o modelo de conta que permite mais de um espaço.
A lógica central é uma só. O perfil não é declarado e não é perguntado. Ele é consequência do serviço. Quem escolhe Leitura do CNIS está dizendo, sem dizer, que trabalha com casos de clientes. Quem escolhe Conferência de evento e folha está dizendo que trabalha com folha de empresa. A tela de primeiro ato só oferece caminhos, e o caminho escolhido cria o espaço.
A REGRA QUE EVITA TODO O RESTO DO PROBLEMA
O sistema nunca pergunta se a pessoa é advogado, contador ou empresa. Perguntar é autodeclaração sem consequência, e qualquer pessoa responde advogado para chegar na peça judicial. O perfil vem do serviço escolhido, e a trava fica na rota, não na resposta.
Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada e nada foi executado.
Números fixos desta especificação
Os números abaixo valem para todo o documento e para a matriz que o acompanha. Não admitem variação.
2. AS TRÊS PORTAS DE ENTRADA
Cada porta resolve o perfil de um jeito diferente, e é isso que impede a tela de primeiro ato de ser um formulário de cadastro travestido.
Tabela 1. As três portas
POR QUE O APLICATIVO NÃO PEDE LOGIN NA ABERTURA
O aplicativo abre com pergunta e caminhos porque o diagnóstico gratuito é a propaganda. Portão de cadastro antes de qualquer valor entregue derruba a conversão justamente no público de 55 anos ou mais, que é o público do produto.
3. A TELA DE PRIMEIRO ATO
A tela de primeiro ato aparece uma única vez, quando a conta autenticada não tem nenhum espaço de trabalho. Ela não pede profissão, não pede CNPJ, não pede plano e não mostra preço. Ela pede uma coisa só: com o que a pessoa vai trabalhar primeiro.
TEXTO LITERAL DA TELA DE PRIMEIRO ATO
Titulo: Com o que você vai trabalhar?
Apoio: Escolha o primeiro serviço. O espaço de trabalho é criado a partir dele.
Opção 1
Título: Casos de clientes
Apoio: Leitura de CNIS, revisão de benefício e recursos
Cria: espaço de escritório
Opção 2
Título: Empresas e folha
Apoio: Conferência de folha, retenção e passivo previdenciário
Cria: espaço contábil
Opção 3
Título: Minha empresa
Apoio: Risco por função, auto de infração e passivo
Cria: espaço de empresa
Ação de texto no rodapé: Fui convidado para uma equipe
Tabela 2. Estados da tela de primeiro ato
Tabela 3. O que a tela de primeiro ato nunca faz
4. O MOTOR QUE CRIA O ESPAÇO A PARTIR DO SERVIÇO
O motor é uma função única, com uma regra só: cada serviço pertence a um catálogo, e cada catálogo corresponde a um tipo de espaço. Não existe heurística, não existe pontuação e não existe aprendizado.
Tabela 4. Catálogo, espaço e efeito
TEXTO LITERAL DO PEDIDO MÍNIMO POR TIPO DE ESPAÇO
Espaço de escritório
Título: Como se chama o seu escritório?
Campos: nome do escritório, CNPJ opcional
Apoio: Você pode convidar a equipe depois.
Espaço contábil
Título: Como se chama o seu escritório contábil?
Campos: nome, CNPJ opcional, registro profissional, unidade da federação
Apoio: O registro é declarado por você. O sistema não consulta o conselho.
Espaço de empresa
Título: Qual é a empresa?
Campos: CNPJ, nome de exibição
Apoio: O CNPJ é obrigatório porque os serviços são da pessoa jurídica.
Tabela 5. Conflito e conduta
Catálogo contábil vigente, dezessete serviços
Os nomes abaixo são os vigentes do catálogo contábil e não admitem alteração de redação.
Conferência de evento e folha
Risco por função
Leitura do auto de infração
Conferência de retenção
Simulação de desoneração
Passivo previdenciário
Idade do quadro
Conferência de compensação
Tese para o auto de infração
Guia para a defesa
Tempo especial por função
Revisão de benefício do trabalhador
Requerimento de benefício do trabalhador
Recurso de negativa do trabalhador
Peça para a Justiça
Simulação de aposentadoria do trabalhador
Preparação para a perícia
RECUSA SECA É ERRO DE PRODUTO
Os seis serviços contábeis bloqueados não são proibidos, são serviços de outro espaço. Recusar sem oferecer a porta certa transforma limite de arquitetura em defeito percebido, e a pessoa conclui que o sistema está quebrado.
5. A REGRA DE REGISTRO PROFISSIONAL DECLARADO
O sistema não consulta base de conselho de classe. Não há integração, não há convênio e não há verificação automática. O registro é declarado pelo titular, com consequência definida, e a diferença de tratamento está no que o sistema faz quando a declaração falta, vence ou é contestada.
Contexto normativo citado. O produto enquadra o registro contábil como declaração de quem cria o espaço contábil, na referência do Decreto-Lei 9.295/1946, e o registro na Ordem como condição declarada de quem executa ato privativo, na referência da Lei 8.906/1994. A Lei 12.121/2009 aparece apenas como referência de organização entre profissionais e não altera a regra do motor. Nenhuma dessas normas é interpretada aqui, porque este documento é especificação de produto e não é parecer jurídico.
Tabela 6. Registro por tipo de espaço e por ato
Tabela 7. Os três serviços que exigem registro na Ordem
regra_05_registro_profissional.md
REGRA 05, DECLARAÇÃO DE REGISTRO PROFISSIONAL
Campos: tipo de registro, número, unidade da federação. Validação apenas de formato: unidade da federação válida e número com quatro a seis dígitos. O sistema não confirma o número junto ao conselho.
Estado do registro, em lista fechada: declarado, em contestação, vencido e recusado.
Efeito por estado. Declarado libera os serviços dependentes. Em contestação suspende os serviços dependentes e mantém o histórico. Vencido suspende até nova confirmação. Recusado bloqueia a declaração e exige contato com o suporte.
Registro de aceite. A declaração grava data, hora, endereço de rede e o texto aceito, na íntegra, com a versão do texto. O texto aceito é recuperável pelo titular a qualquer momento.
Reexame. A cada doze meses o sistema pede reconfirmação. Sem reconfirmação em trinta dias, o estado passa a vencido.
Contestação. Qualquer denúncia de terceiro coloca o registro em contestação, com prazo declarado para resposta e direito de manifestação antes de qualquer decisão.
Falsa declaração. Suspensão do espaço, preservação do histórico e abertura de ocorrência interna, com direito de manifestação antes da decisão.
Linguagem. O sistema nunca grava nem exibe a palavra verificado para registro profissional. A palavra é declarado, e o rótulo de tela é registro declarado.
TEXTO LITERAL DA DECLARAÇÃO
Título: Seu registro profissional
Campos: tipo de registro, número, unidade da federação
Texto de responsabilidade: Declaro que o registro informado é verdadeiro e que sou responsável pela informação. O sistema não consulta o conselho de classe e não confirma este número.
Rótulo do aceite: Confirmo a declaração
Ação primária: Salvar declaração
Apoio: Você pode alterar ou remover esta declaração a qualquer momento.
O QUE A DECLARAÇÃO NÃO FAZ
Ela não habilita ninguém a exercer profissão, não substitui a verificação legal e não protege quem declara falso. Ela apenas registra quem afirmou o quê, quando, e permite que o sistema trate o ato privativo com a consequência prevista.
6. O MODELO DE CONTA COM MÚLTIPLOS ESPAÇOS
Conta e espaço de trabalho são coisas diferentes, e separar as duas é o que evita a conta duplicada. A pessoa tem uma identidade. O trabalho acontece em espaços. Quem tem dois trabalhos tem dois espaços, e uma conta só.
Tabela 8. As quatro entidades
Tabela 9. Os cinco papéis de espaço
Tabela 10. Regras do modelo
regra_06_resolucao_de_espaco.md
REGRA 06, RESOLUÇÃO DE ESPAÇO NA AUTORIDADE
Toda rota resolve o espaço a partir da sessão e do tipo de superfície. A rota nunca aceita identificador de espaço vindo do corpo, da consulta ou do cabeçalho do pedido.
Se a sessão tiver um único vínculo, o espaço é esse. Se tiver mais de um, o pedido carrega a escolha feita na interface, e a autoridade confirma que existe vínculo ativo entre a conta e o espaço escolhido. Sem vínculo ativo, a resposta é recusa, e a recusa não revela se o espaço existe.
Superfície e espaço. O aplicativo só opera espaço do tipo consumidor. O site opera escritório, contábil e empresa. Pedido do tipo errado para a superfície é recusado, mesmo com vínculo válido.
7. OS QUATRO SENTIDOS DE NAVEGAÇÃO ENTRE APLICATIVO E SITE
Aplicativo e site não são o mesmo produto em tamanhos diferentes. Um atende o segurado, o outro atende o profissional. A navegação entre os dois precisa de regra, senão o dado de uma ponta aparece na outra sem consentimento.
A transferência de caso é tratada no produto como compartilhamento por decisão do titular, na referência da Lei 13.709/2018, e como dever de informação clara sobre o que é compartilhado, na referência da Lei 8.078/1990. O produto não cita dispositivo, não classifica base legal e não conclui sobre enquadramento jurídico.
Tabela 11. Os quatro sentidos
TEXTO LITERAL DA TRANSFERÊNCIA DE CASO
Título: Levar meu caso a um advogado
Apoio: Você escolhe o que o advogado vai ver. Nada é compartilhado sem a sua confirmação.
Lista de itens compartilháveis: relatório do caso, documentos enviados, mapa de prova
Texto: O advogado recebe um código para abrir este caso. Você pode cancelar o acesso depois.
Ação primária: Gerar código de compartilhamento
Ação secundária: Cancelar
Após gerar: Código válido por 7 dias, para uso único.
Tabela 12. Regras da transferência
A REGRA QUE IMPEDE O VAZAMENTO CLÁSSICO
Convite do escritório para o cliente nunca abre o espaço do escritório. Abre o caso, e só o caso. Se o link abrir a carteira, o cliente de um escritório enxerga o nome dos outros clientes, e isso não tem correção depois que acontece.
8. TESTES DE ACEITE
Tabela 13. Verificações
9. LIMITE DESTA ENTREGA
Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada e não existe repositório em execução, e nada foi executado. O sistema não consulta base oficial de conselho de classe, e o registro profissional é declaratório, com as consequências aqui definidas, e não verificado. A declaração não substitui a verificação legal nem garante habilitação profissional. A matriz de serviço para perfil acompanha este documento em planilha separada e é o arquivo de carga do motor.
ANEXO A. CHECKLIST DE FECHAMENTO
as três portas estão implementadas com autenticação própria
a tela de primeiro ato não pergunta profissão
a tela não mostra preço, plano nem crédito
a ação de convite está visível
o motor cria espaço a partir do catálogo do serviço
o espaço contábil exige declaração de registro do administrador
o espaço de empresa exige CNPJ
os três serviços de ato privativo recusam sem declaração
a declaração grava texto, versão, data e rede
o registro tem os quatro estados
o espaço é resolvido na autoridade e nunca pelo cliente
superfície e tipo de espaço são conferidos
a transferência de caso tem consentimento, escopo, uso único, validade e revogação
o convite de cliente abre o caso e não a carteira
ANEXO B. TEXTOS DE RECUSA E DE LIMITE
Tabela 14. Textos literais
A porta define quem entra, o serviço define onde a pessoa trabalha, e a rota impede que ela trabalhe onde não pode.

### Tabela 0
Item | Número e conteúdo
Perfis de catálogo | 5: consumidor, escritório, contábil, empresa e administração. Administração não é espaço de trabalho, é papel de plataforma.
Tipos de espaço de trabalho | 4: consumidor, escritório, contábil e empresa.
Portas de entrada | 3: aplicativo, site profissional e convite de equipe.
Sentidos de navegação entre aplicativo e site | 4.
Papéis de espaço | 5: administrador, responsável técnico, assistente, financeiro e leitor.
Serviços no catálogo | 47, sendo 9 do consumidor, 15 do escritório, 6 da empresa e 17 do contábil.
Serviços contábeis | 17, dos quais 11 disponíveis e 6 bloqueados por pertencerem ao escritório.
Serviços que exigem registro profissional declarado | 3, todos do escritório: Peça judicial no recurso, Ação na Justiça e Petição de revisão.
Código de acesso | 6 dígitos.
Sessão | 30 dias.
Token de convite e token de transferência de caso | 7 dias de validade cada um.
Componentes de interface | 12.
Sistema visual claro | papel #FFFFFF, tinta #1F1F1F, apoio #7C8583, régua #E8E3D9, destaque #D0613A.

### Tabela 1
Porta | Quem chega | Autenticação | O que resolve o perfil | O que a pessoa vê primeiro
Aplicativo | Consumidor, pessoa física com problema previdenciário | Nenhuma na abertura, código de seis dígitos só ao guardar, enviar documento ou pagar | A própria porta, que só oferece catálogo do consumidor | Pergunta de abertura e quatro caminhos, sem preço e sem número
Site profissional | Advogado, contador e empresa | Código de seis dígitos antes de qualquer conteúdo de cliente | O primeiro serviço escolhido no catálogo | Tela de primeiro ato com três caminhos de trabalho
Convite de equipe | Quem foi convidado por um escritório ou por um contador | Token do link, sem escolha | O token, que já carrega papel e espaço | Cartão de aceite com escritório, papel e limite de acesso

### Tabela 2
Estado | Quando ocorre | O que a tela mostra
Sem espaço | Conta autenticada sem nenhum vínculo | As três opções e a ação de convite
Um espaço | Conta com um vínculo ativo | A tela não aparece, e a pessoa entra direto na tela inicial do espaço
Dois ou mais espaços | Conta com mais de um vínculo | A tela não aparece, e o cabeçalho ganha seletor de espaço
Convite pendente | Existe convite válido para o contato | Faixa no topo informando o convite, acima das três opções
Escolha que exige registro | A opção escolhida leva a um serviço de ato privativo e não há registro declarado | Passo de declaração antes de abrir o espaço, com texto de responsabilidade
Menor de idade ou representação pendente | Conta sem capacidade civil plena | Bloqueio com orientação de responsável, sem criar espaço

### Tabela 3
Item | Motivo
Perguntar a profissão | Autodeclaração não é controle
Pedir CNPJ antes do serviço | O serviço escolhido é que define se há pessoa jurídica
Mostrar preço ou plano | Preço aparece perto da ação, não na abertura de trabalho
Mostrar crédito | Crédito é linguagem de escritório, e a tela atende três perfis
Exibir indicação de popularidade ou número de escritórios | Indicador de vaidade em tela de decisão
Ocultar a ação de convite | Quem foi convidado não deve criar espaço por engano

### Tabela 4
Catálogo do serviço | Espaço criado | O que o sistema pede antes de abrir | Regra de unicidade
Consumidor | Consumidor | Nada além da identificação já feita | Um espaço consumidor por conta
Escritório | Escritório | Nome do escritório e, opcionalmente, CNPJ | Vários espaços de escritório por conta
Contábil | Contábil | Nome do escritório contábil e declaração de registro profissional do administrador | Vários espaços contábeis por conta
Empresa | Empresa | CNPJ da empresa, obrigatório | Um espaço por CNPJ por conta

### Tabela 5
Situação | Conduta | O que a pessoa vê
Escolha de serviço do escritório em conta com espaço contábil apenas | O sistema oferece abrir espaço de escritório em vez de recusar | Pergunta única com duas ações, abrir ou cancelar
Execução de serviço do escritório dentro de espaço contábil | Recusa na rota, com identificação do espaço correto | Mensagem que nomeia o serviço e o espaço onde ele roda
Execução de serviço do contábil dentro de espaço de escritório | Recusa na rota, com oferta de abrir espaço contábil | Mesma mensagem, invertida
Serviço do consumidor em espaço profissional | Recusa, porque o consumidor usa o aplicativo | Mensagem que aponta o aplicativo
Serviço de empresa sem CNPJ no espaço | Recusa com pedido de CNPJ | Campo único de CNPJ

### Tabela 6
Registro | De quem é exigido | Quando é exigido | O que acontece sem ele
Registro contábil, na forma do Decreto-Lei 9.295/1946 | Do administrador que cria o espaço contábil | Na criação do espaço | O espaço contábil não é criado
Registro na Ordem, na forma da Lei 8.906/1994 | Da pessoa que executa o serviço | Em cada execução de ato privativo | Os três serviços dependentes ficam recusados para essa pessoa
Nenhum registro | Dos demais papéis | Nunca | Nada muda, porque leitura e assistência não exigem registro

### Tabela 7
Serviço | Por que exige | O que o sistema faz quando falta
Peça judicial no recurso | Ato privativo de advogado, na forma da Lei 8.906/1994 | Recusa com explicação e caminho para declarar o registro
Ação na Justiça | Ato privativo de advogado | Mesma recusa
Petição de revisão | Ato privativo de advogado | Mesma recusa

### Tabela 8
Entidade | O que é | O que guarda
Conta | A pessoa | Contato de acesso, nome, sessões, declaração de registro quando houver
Espaço de trabalho | Onde o trabalho acontece | Tipo, nome de exibição, CNPJ quando houver, plano, assentos, situação
Vínculo | A relação entre conta e espaço | Papel, estado, data de entrada, quem convidou
Caso | O trabalho em si | Espaço a que pertence, cliente, etapa, documentos, entregas

### Tabela 9
Papel | Pode | Não pode
Administrador | Tudo, inclusive plano, equipe, fatura e exclusão do espaço | Não pode executar ato privativo sem registro declarado
Responsável técnico | Executar serviço, assinar entrega técnica e ver tudo do espaço | Não pode mexer em plano nem remover administrador
Assistente | Executar serviço com revisão do responsável e ver tudo do espaço | Não pode assinar entrega nem convidar
Financeiro | Ver plano, fatura e consumo | Não pode ver conteúdo de caso
Leitor | Ver caso e entrega, sem executar nada | Não pode baixar documento sem permissão expressa do administrador

### Tabela 10
Regra | Enunciado | Motivo
Isolamento | Toda consulta é limitada ao espaço resolvido na sessão, nunca a um identificador enviado pelo cliente | Impede vazamento entre espaços
Cobrança | Cada espaço tem plano e fatura próprios | O sócio de dois escritórios não mistura consumo
Assento | Assento pertence ao espaço, não à conta | A mesma pessoa pode ocupar assento em dois espaços
Identidade | A conta é única nos dois produtos, aplicativo e site | Evita duas senhas e dois históricos
Sem migração automática | Vínculo de consumidor não vira vínculo de escritório, e o contrário também não | Perfis têm consequências diferentes
Unicidade de empresa | Um espaço por CNPJ por conta | Evita duplicidade de passivo
Saída | Sair do espaço não apaga nada, e o histórico fica com o espaço | O trabalho é do escritório, e não da pessoa
Exclusão | Só administrador exclui, com confirmação por texto e sem caso aberto | Evita perda de prazo em curso
Contexto | O cabeçalho mostra o espaço ativo e permite trocar | Ninguém trabalha no espaço errado por engano

### Tabela 11
Sentido | Quem inicia | O que acontece | O que protege | O que não pode acontecer
1, aplicativo para site público | Consumidor, pelos links de rodapé | Abre a página pública do produto, sem dado do caso | Nada a proteger, porque não há dado | Levar identificador de caso na URL
2, aplicativo para site profissional | Consumidor, ao decidir levar o caso a um advogado | Gera um código de transferência, o consumidor escolhe o que compartilhar e o advogado abre o caso no site | Consentimento explícito, escolha por documento e token de uso único | Compartilhar sem ação do titular ou enviar mais do que foi escolhido
3, site para aplicativo, cliente do escritório | Profissional, ao pedir documento ao cliente | Envia convite com link que abre o aplicativo já vinculado ao caso | Token de uso único, validade de sete dias e vínculo apenas ao caso indicado | O convite criar acesso a outros casos do escritório
4, site para aplicativo, área pessoal do profissional | Profissional, ao querer ver o próprio caso | Abre o aplicativo na área pessoal, com a mesma identidade | Sessão única entre superfícies | O espaço de escritório ser acessível no aplicativo

### Tabela 12
Regra | Enunciado | Efeito
Consentimento | A transferência só existe por ação do titular, com registro de data, hora e do que foi compartilhado | Sem ação, nenhum dado sai
Escopo | O código abre apenas os itens marcados | O advogado não vê o resto do caso
Uso único | O código abre uma vez e vincula o caso ao espaço do advogado | Segundo uso é recusado
Validade | Sete dias para o primeiro uso | Depois disso, o código expira
Revogação | O titular pode cancelar o acesso a qualquer momento | O vínculo é encerrado e o acesso cessa
Identidade | O caso transferido entra como caso do cliente no espaço do advogado, e não como conta nova | Duas contas, um caso
Devolutiva | A entrega produzida pelo advogado pode ser devolvida ao aplicativo do cliente, com o mesmo consentimento | O cliente vê o que foi produzido

### Tabela 13
ID | O que verifica | Critério
TPA-01 | Conta sem espaço autenticada no site | Tela de primeiro ato com três opções e a ação de convite
TPA-02 | Conta com um espaço | Tela de primeiro ato não aparece
TPA-03 | Conta com dois espaços | Seletor de espaço no cabeçalho
TPA-04 | Escolha de serviço do escritório | Espaço de escritório criado com um vínculo de administrador
TPA-05 | Escolha de serviço do contábil sem declaração | Espaço não criado até a declaração ser aceita
TPA-06 | Serviço de empresa sem CNPJ | Recusa com pedido de CNPJ
TPA-07 | Serviço do escritório em espaço contábil | Recusa na rota com oferta de abrir o espaço correto
TPA-08 | Serviço do contábil em espaço de escritório | Recusa na rota com oferta de abrir o espaço contábil
TPA-09 | Serviço do consumidor no site | Recusa com apontamento do aplicativo
TPA-10 | Identificador de espaço vindo do cliente | Ignorado, com espaço resolvido na sessão
TPA-11 | Ato privativo sem registro declarado | Recusa nos três serviços
TPA-12 | Registro em contestação | Serviços dependentes suspensos e histórico preservado
TPA-13 | Registro vencido após doze meses sem reconfirmação | Serviços dependentes suspensos
TPA-14 | Palavra verificado em registro profissional | Zero ocorrências em texto e em dado gravado
TPA-15 | Duas contas com o mesmo CNPJ no mesmo espaço | Recusa por unicidade
TPA-16 | Transferência de caso sem ação do titular | Nenhum dado compartilhado
TPA-17 | Código de transferência usado duas vezes | Segundo uso recusado
TPA-18 | Revogação após transferência | Acesso do advogado encerrado
TPA-19 | Convite de cliente abrindo o espaço do escritório | Recusa, acesso limitado ao caso
TPA-20 | Mesma conta nas duas superfícies | Um só cadastro e sessões visíveis em ambos

### Tabela 14
Código | Situação | Texto
TR-01 | Serviço de outro espaço | Este serviço roda no espaço de casos de clientes. Quer abrir esse espaço agora?
TR-02 | Serviço do consumidor no site | Este serviço é do aplicativo. Abra o Aposentei no celular para continuar.
TR-03 | Falta de CNPJ | Este serviço é da pessoa jurídica. Informe o CNPJ da empresa para continuar.
TR-04 | Falta de registro declarado | Este serviço é ato privativo de advogado. Declare seu registro para continuar.
TR-05 | Registro em contestação | Seu registro está em análise. Os serviços que dependem dele ficam suspensos até a conclusão.
TR-06 | Convite expirado | Este convite expirou. Peça um novo convite ao administrador do escritório.
TR-07 | Convite de outro contato | Este convite foi enviado para outro e-mail. Entre com o contato que recebeu o convite.
TR-08 | Transferência revogada | O acesso a este caso foi cancelado pelo titular.