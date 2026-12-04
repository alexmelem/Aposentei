CONFIDENCIAL
Módulo de Espaço de Trabalho, Seletor de Cabeçalho e Testes de Isolamento
Os invariantes do isolamento entre espaços, a regra de resolução na autoridade, o seletor de espaço no cabeçalho com todos os estados, o prompt de construção do módulo e os vinte testes de isolamento
Versão 1.0
Data: 3 de dezembro de 2026
Autoria: Alex Albuquerque Jorge Melem, advogado
Natureza: especificação de produto. Não é parecer jurídico.
Documento confidencial. Circulação restrita à equipe de produto e aos responsáveis pela construção.
Sumário
Sumário: pressione F9 no Word para gerar a lista.
1. O QUE ESTE ARQUIVO ENTREGA
O espaço de trabalho já foi definido como conceito. Este arquivo transforma o conceito em módulo construível e resolve a pergunta que sobra em qualquer produto com mais de um contexto: como o sistema garante que ninguém enxergue o dado de outro espaço. A resposta não é boa intenção no código, é uma regra única de resolução mais vinte testes que reprovam quando ela é quebrada.
A tese central é curta. O espaço nunca vem do cliente. Ele vem da sessão, e o vínculo é conferido na autoridade em toda requisição. Toda a segurança do modelo depende disso, e é o primeiro item que o prompt exige.
A FALHA QUE ESTE MÓDULO EXISTE PARA IMPEDIR. Se qualquer rota aceitar identificador de espaço vindo do corpo, da consulta ou do cabeçalho do pedido, o sistema vira um catálogo de escritórios alheios. Basta trocar um número para ler o caso de outro cliente. Não existe correção posterior para esse vazamento, e ele não aparece em teste manual.
O limite deste arquivo é o mesmo de todas as especificações anteriores. Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada e não existe repositório em execução: nada foi executado, nenhuma tela foi capturada e nenhuma linha de código foi compilada.
Números fixos desta especificação
Os números abaixo valem para todo o documento e para a matriz que o acompanha. Não admitem variação de redação: quatro tipos de espaço de trabalho (consumidor, escritório, contábil e empresa); cinco papéis de espaço (administrador, responsável técnico, assistente, financeiro e leitor); quatro entidades (conta, espaço, vínculo e caso); vinte testes de isolamento, de TISO-01 a TISO-20; duas superfícies (aplicativo e site); sete dias de validade do token de convite; trinta dias de sessão; quatro estados de vínculo (ativo, convidado, suspenso e removido); três estados de espaço (ativo, suspenso e encerrado); dois modos do seletor (um espaço e mais de um espaço). A matriz de papéis e permissões por rota acompanha este documento em planilha separada.
2. OS INVARIANTES DO ISOLAMENTO
Invariante é regra que não pode ser violada em nenhuma condição, nem em rota interna, nem em tarefa de rotina, nem em consulta de relatório. São nove, e cada uma tem teste correspondente na seção 7. Invariante sem teste é comentário no código.
Tabela 1. Os nove invariantes
OS DOIS INVARIANTES QUE MAIS FALHAM NA PRÁTICA. O sexto e o nono. O sexto falha porque o programador lê a tabela inteira e filtra no código, e o erro não aparece em teste com uma conta só. O nono falha porque a mensagem de espaço não encontrado é diferente da mensagem de sem permissão, e essa diferença confirma que o espaço existe.
3. AS QUATRO ENTIDADES E O QUE CADA UMA GUARDA
O módulo tem quatro entidades. A separação entre conta e espaço é o que permite uma pessoa trabalhar em dois escritórios sem duplicar cadastro, e é o que evita a confusão que quase todo produto comete ao tratar espaço como atributo da pessoa.
Tabela 2. Entidades e campos
O espaço tem três estados, que são ativo, suspenso e encerrado. Ativo recebe caso novo. Suspenso preserva o dado e interrompe a operação, por pendência de declaração de registro ou por decisão administrativa. Encerrado não recebe caso novo e preserva o histórico. Estado de espaço não substitui estado de vínculo: uma pessoa suspensa em espaço ativo continua sem acesso, e um espaço suspenso bloqueia inclusive o administrador.
Tabela 3. Os quatro estados de vínculo
Papel não existe fora do vínculo, e caso não existe fora do espaço. Nenhuma das quatro entidades guarda ponteiro para outro espaço, e nenhuma delas recebe identificador de espaço na entrada de criação: o espaço de uma criação é sempre o espaço resolvido na autoridade.
4. A REGRA DE RESOLUÇÃO NA AUTORIDADE
Esta é a regra que sustenta os nove invariantes. Ela é curta de propósito, porque regra longa ninguém aplica em toda rota. A regra mora em um arquivo único, com nome fixo, e é chamada pela autoridade antes de qualquer controlador de negócio.
regra_07_resolucao_de_espaco.md
Toda rota autenticada que toca dado de negócio executa a mesma sequência, na autoridade, antes de qualquer leitura ou escrita.
Passo 1, identificar a conta pela sessão.
Passo 2, ler o tipo de superfície da requisição, que é aplicativo ou site.
Passo 3, montar a lista de vínculos ativos da conta. Se a lista estiver vazia, responder com o estado sem espaço e encerrar.
Passo 4, escolher o espaço. Com um vínculo, o espaço é esse e a escolha do cliente é ignorada. Com mais de um, ler o espaço ativo da sessão; se a sessão não tiver espaço ativo, escolher o primeiro por data de entrada e registrar a escolha na sessão.
Passo 5, conferir que existe vínculo ativo entre a conta e o espaço escolhido. Sem vínculo, responder recusa genérica.
Passo 6, conferir a superfície contra o tipo do espaço. O aplicativo opera apenas espaço do tipo consumidor. O site opera escritório, contábil e empresa. Incompatibilidade é recusa.
Passo 7, conferir o papel exigido pela rota contra o papel do vínculo. Papel insuficiente é recusa.
Passo 8, conferir exigência de registro profissional declarado quando a rota for de ato privativo.
Passo 9, injetar o espaço e o papel no contexto da requisição. O código de negócio nunca lê espaço do pedido.
Passo 10, gravar evento de acesso com conta, espaço, rota, papel e resultado.
Regras de recusa. As recusas dos passos 5, 6 e 7 usam o mesmo corpo, o mesmo código de status e a mesma mensagem, para não revelar se o espaço existe. A recusa do passo 8 é específica, porque ali a existência do espaço já é conhecida do usuário.
Proibição estrutural. Nenhuma rota aceita parâmetro de espaço, papel ou tipo de espaço vindo do cliente. Parâmetro com esse nome é ignorado, e o evento de acesso registra a tentativa.
Dois passos encostam em norma, e por isso a exigência entra no contrato do módulo. O passo 8 existe porque há ato privativo de profissão regulada, e a Lei 8.906/1994 é a referência de produto para o que a plataforma trata como ato de advocacia. O passo 10 existe porque a Lei 13.709/2018 exige registro das operações de tratamento, e o evento de acesso é a menor forma de cumpri-lo sem inventar base própria. Nenhum dos dois passos dispensa a leitura das normas pelo jurídico do produto.
Tabela 4. Onde a regra é aplicada
5. O SELETOR DE ESPAÇO NO CABEÇALHO
O seletor aparece só quando a conta tem mais de um vínculo ativo. Com um vínculo, mostrar seletor de uma opção é ruído e sugere que existe escolha onde não existe. O seletor é a única superfície em que a pessoa troca de contexto, e ele não troca papel: papel é consequência do vínculo, não da tela.
Tabela 5. Modos do seletor
TEXTO LITERAL DO SELETOR. Cabeçalho, estado fechado
Rótulo: Melem Advocacia
Etiqueta de tipo: Escritório
Ação: Trocar de espaço
Cabeçalho, estado aberto
Título da lista: Seus espaços
Item, composição: nome do espaço, etiqueta de tipo, papel da pessoa, marcador do espaço ativo
Item de exemplo: Melem Advocacia, Escritório, Administrador, atual
Ação no rodapé da lista: Abrir outro espaço
Ação de fechar: Fechar
Tabela 6. Regras do seletor
Tabela 7. Estados do seletor
O ESTADO QUE FALTA EM QUASE TODO SELETOR. Vínculo removido durante a sessão. A pessoa está trabalhando, o administrador remove o vínculo, e a tela continua mostrando o escritório até o próximo clique falhar. O seletor precisa reagir na primeira requisição recusada, explicar que o vínculo foi encerrado e devolver a pessoa ao espaço disponível, sem apagar o histórico dela.
A escolha do espaço fica na sessão, que vale trinta dias, e é lembrada no dispositivo. Sessão expirada refaz a resolução do zero, pelo passo 4, e não herda escolha antiga. A sessão longa é conveniência de uso e não substitui a conferência de vínculo, que continua acontecendo em cada requisição.
O seletor usa o sistema visual do produto: papel #FFFFFF, tinta #1F1F1F, apoio #7C8583, régua #E8E3D9 e destaque #D0613A. A etiqueta de tipo usa apoio, a ação de troca usa destaque e a régua separa o cabeçalho do conteúdo. Nenhuma cor comunica estado sozinha, porque cor não é texto e não passa em teste de contraste.
6. PROMPT DE CONSTRUÇÃO DO MÓDULO
O prompt abaixo constrói o módulo com a regra de resolução, o seletor e os testes. Ele não constrói tela de caso nem catálogo, que são de outras etapas. Os números do prompt são os mesmos deste documento, e nenhum deles admite sinônimo.
PROMPT. MÓDULO DE ESPAÇO DE TRABALHO E ISOLAMENTO. Construa o módulo de espaço de trabalho com as quatro entidades, a regra de resolução na autoridade, o seletor de cabeçalho e os vinte testes de isolamento.
Antes de codificar, leia a regra de resolução e implemente exatamente os dez passos, na ordem. Não crie atalho, não crie caminho alternativo e não replique a lógica em cada rota: a resolução é uma função única, chamada pela autoridade, e nenhuma rota de negócio conhece identificador de espaço.
Entidades. Conta, com contato verificado, nome e situação. Espaço, com identificador opaco não sequencial, tipo, nome de exibição, CNPJ quando houver, situação, plano e assentos. Vínculo, com conta, espaço, papel, situação, data de entrada, quem convidou e data de saída. Caso, com espaço gravado, cliente, serviço, etapa, situação, prazo e responsável técnico. Tipos de espaço em lista fechada: consumidor, escritorio, contabil, empresa. Papéis em lista fechada: administrador, responsavel_tecnico, assistente, financeiro, leitor. Estados de vínculo em lista fechada: convidado, ativo, suspenso, removido. Estados de espaço em lista fechada: ativo, suspenso, encerrado.
Regra de resolução, em uma função única. Ela lê a conta da sessão, lê o tipo de superfície, monta a lista de vínculos ativos, escolhe o espaço conforme o número de vínculos, confere o vínculo ativo, confere a superfície contra o tipo do espaço, confere o papel exigido pela rota e confere a exigência de registro declarado quando for ato privativo. Ela injeta espaço e papel no contexto e grava evento de acesso. Nenhuma rota lê espaço, papel ou tipo de espaço do corpo, da consulta ou do cabeçalho do pedido.
Isolamento de consulta. Toda leitura de dado de negócio inclui o filtro de espaço na primeira cláusula, antes de qualquer filtro de negócio. É proibido ler a coleção inteira e filtrar no código. É proibido contar registros de outro espaço para compor contagem, paginação ou sugestão. Consulta agregada entre espaços só existe para papel de plataforma, nunca para papel de espaço.
Recusas. As recusas de vínculo inexistente, superfície incompatível e papel insuficiente usam o mesmo corpo, o mesmo código de status e a mesma mensagem, para não revelar se o espaço existe. A recusa por falta de registro declarado é específica, porque nesse ponto o espaço já é conhecido do usuário. Nenhuma recusa revela nome de espaço alheio.
Seletor de cabeçalho. Com um vínculo ativo, o cabeçalho mostra nome e etiqueta de tipo, sem interação. Com dois ou mais, mostra nome, etiqueta, marcador de abertura e ação de troca, com lista contendo nome, etiqueta de tipo, papel da pessoa e marcador do espaço ativo, além da ação de abrir outro espaço. Com nenhum vínculo, a aplicação mostra a tela de primeiro ato e não há cabeçalho de espaço. A troca com formulário aberto pede confirmação e informa o descarte. A troca encerra o caso aberto e leva à tela inicial do novo espaço. O espaço escolhido é gravado na sessão, que vale trinta dias, e lembrado no dispositivo.
Criação a partir do serviço. O espaço é criado pela função de criação a partir do catálogo do serviço escolhido no primeiro ato. Espaço contábil exige declaração de registro do administrador aceita. Espaço de empresa exige CNPJ. O criador recebe vínculo ativo com papel de administrador. A criação é idempotente por conta, tipo e CNPJ quando houver.
Convite e revogação. O convite gera token de uso único, válido por sete dias, vinculado a espaço e papel. O aceite cria vínculo ativo e consome o token. O convite só exibe nome do espaço depois de o token ser validado. A remoção de vínculo grava data de saída, devolve os casos abertos ao administrador do espaço e surte efeito na requisição seguinte da sessão afetada.
Entrega. As quatro entidades com os campos descritos, a função única de resolução, as rotas de listar espaços, criar espaço, convidar, aceitar convite, remover vínculo e trocar espaço ativo, o seletor de cabeçalho com todos os estados e o registro de evento de acesso.
Critério de aceite, verificado pelos vinte testes de isolamento desta etapa. Nenhum teste pode ser marcado como aprovado por inspeção visual.
PROIBIÇÕES, VALEM PARA TODA ENTREGA:
1. Nenhum módulo sem teste que reprove antes da correção.
2. Nenhum esquema relacional em documento; nenhuma transação onde documento único resolve.
3. Nenhum agente, sigla, tese ou termo fora da base passa em silêncio.
4. Nenhum dispositivo, tese ou precedente fora da base curada.
5. Nenhum texto promete resultado, chance, percentual ou prazo de órgão.
6. Nenhuma proteção de banco simulada.
Se alguma destas for impossível nesta entrega, pare e diga qual, em vez de contornar.
7. OS VINTE TESTES DE ISOLAMENTO
Vinte testes, de TISO-01 a TISO-20. Cada linha é um teste que precisa reprovar antes da correção e passar depois dela. Teste que passa sem correção está testando outra coisa.
Tabela 8. Verificações
O TESTE QUE NINGUÉM ESCREVE. Os testes de TISO-01 a TISO-04 parecem inúteis, porque o cliente correto nunca envia esses parâmetros. É justamente por isso que precisam existir: eles provam que o sistema ignora o pedido mesmo quando o pedido é malicioso. Teste com cliente educado não prova isolamento.
8. LIMITE DESTA ENTREGA
Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada e não existe repositório em execução, e nada foi executado. As telas descritas são especificação, e as imagens do primeiro ato são conceito visual, não captura de sistema. O código citado é referência de contrato e não foi compilado.
A matriz de papéis e permissões por rota acompanha este documento em planilha separada e é o arquivo de carga da autoridade. Ela não descreve intenção: é o insumo que a função única consulta para decidir papel por rota, e divergência entre a matriz e a rota é defeito de carga, não interpretação.
Nada aqui substitui a leitura da Lei 13.709/2018 e da Lei 8.906/1994 pelo jurídico do produto. O documento decide engenharia e vocabulário; a qualificação jurídica de cada serviço é decisão separada e não foi feita neste arquivo.
ANEXO A. CHECKLIST DE FECHAMENTO
Doze itens. O fechamento é conferência, item por item, e não soma de opiniões.
a resolução de espaço é função única;
nenhuma rota lê espaço do cliente;
toda consulta filtra por espaço na primeira cláusula;
as três recusas de isolamento têm corpo e texto idênticos;
a superfície é conferida contra o tipo de espaço;
o papel vem do vínculo;
o vínculo removido surte efeito na requisição seguinte;
o convite usa token de uso único de sete dias;
o convite não revela nome de espaço com token inválido;
o seletor aparece só com dois ou mais vínculos;
a troca com formulário aberto pede confirmação;
os vinte testes passam antes da entrega.
ANEXO B. TEXTOS LITERAIS DO SELETOR E DOS ESTADOS
Os doze textos abaixo são literais e substituem qualquer redação paralela em tela, em e-mail ou em mensagem de erro.
Tabela 9. Textos
O espaço não protege o dado por si, e sim a regra que impede alguém de escolher em nome de quem não escolheu.

### Tabela 0
Número | Invariante | Consequência da violação
1 | O espaço vem da sessão e nunca do cliente. | Vazamento entre escritórios e leitura de dado de terceiro.
2 | Todo dado de negócio pertence a exatamente um espaço. | Registro órfão e consulta ambígua.
3 | O vínculo entre conta e espaço é conferido em cada requisição. | Acesso de quem foi removido da equipe.
4 | O papel é resolvido no servidor e nunca aceito como entrada. | Elevação de privilégio por parâmetro.
5 | A superfície é conferida junto com o tipo de espaço. | Serviço profissional rodando no aplicativo do segurado.
6 | Consulta de lista é limitada ao espaço antes de qualquer filtro. | Filtro aplicado depois da leitura entrega contagem e nome de outro espaço.
7 | Registro de entrega, documento e caso guarda o espaço de origem. | Impossibilidade de provar a origem e de migrar dado.
8 | Revogação de vínculo surte efeito na requisição seguinte. | Acesso residual depois da saída.
9 | Nenhuma resposta de erro revela existência de espaço alheio. | Enumeração de escritórios por mensagem diferente.

### Tabela 1
Entidade | Campos obrigatórios | Observação
Conta | Identificador, contato de acesso verificado, nome, situação, data de criação. | Uma conta por contato verificado. Não guarda papel e não guarda plano.
Espaço | Identificador opaco, tipo, nome de exibição, CNPJ quando houver, situação, plano vigente, assentos contratados. | O identificador é opaco e não sequencial. Encerrado não recebe novo caso e preserva o histórico.
Vínculo | Identificador, conta, espaço, papel, situação, data de entrada, quem convidou, data de saída. | Um vínculo ativo por conta e espaço. Removido não é apagado, é marcado com data de saída.
Caso | Identificador, espaço, cliente, serviço em execução, etapa, situação, prazo, responsável técnico. | O espaço é gravado no caso, e não deduzido depois.

### Tabela 2
Estado | Significa | Efeito
Convidado | Convite emitido e ainda não aceito. | Não acessa nada.
Ativo | Aceito e vigente. | Acessa conforme o papel.
Suspenso | Acesso interrompido temporariamente, por registro em contestação ou por decisão do administrador. | Não acessa, e o histórico é preservado.
Removido | Desligado do espaço. | Não acessa, e o caso que estava com ele volta para o administrador.

### Tabela 3
Camada | O que faz | O que não pode fazer
Autoridade | Resolve conta, espaço, vínculo, papel e superfície. | Não pode delegar a decisão ao código de negócio.
Código de negócio | Recebe o espaço já resolvido no contexto. | Não pode ler espaço do pedido nem montar consulta sem o filtro de espaço.
Tarefa de rotina | Recebe o espaço como parâmetro explícito do agendador. | Não pode varrer todos os espaços e filtrar depois.
Consulta de relatório | Filtra por espaço na primeira cláusula. | Não pode agregar entre espaços sem autorização de papel de plataforma.

### Tabela 4
Modo | Quando aparece | O que o cabeçalho mostra
Um espaço | Conta com um vínculo ativo. | Nome do espaço e etiqueta de tipo, sem interação.
Mais de um espaço | Conta com dois ou mais vínculos ativos. | Nome do espaço ativo com marcador de abertura, etiqueta de tipo e ação de troca.
Nenhum espaço | Conta sem vínculo ativo. | Tela de primeiro ato, sem cabeçalho de espaço.

### Tabela 5
Regra | Enunciado | Motivo
Posição | O seletor fica no canto superior esquerdo, antes do nome da aba. | É o primeiro contexto que a pessoa lê.
Persistência | O espaço escolhido fica na sessão e é lembrado no dispositivo. | Ninguém volta ao espaço errado a cada visita.
Troca com formulário aberto | A troca pede confirmação e informa que as alterações não salvas serão descartadas. | Troca silenciosa perde trabalho digitado.
Troca com caso aberto | O caso aberto é fechado e a pessoa vai para a tela inicial do novo espaço. | Caso de um espaço não existe no outro.
Papel visível | Cada item da lista mostra o papel da pessoa naquele espaço. | A mesma pessoa tem papéis diferentes em espaços diferentes.
Espaço suspenso | Aparece na lista com marca de suspenso e não é selecionável. | Explicar é melhor que esconder.
Espaço encerrado | Não aparece na lista, e continua acessível pelo histórico do administrador. | Encerrado não é contexto de trabalho.
Criação | A ação de abrir outro espaço leva ao primeiro ato reduzido, sem pedir perfil. | Perfil vem do serviço, e não de formulário.

### Tabela 6
Estado | O que a tela mostra | Ação disponível
Normal | Lista com espaços e marcador do ativo. | Trocar, abrir outro, fechar.
Espaço suspenso | Item com marca de suspenso e linha de motivo. | Nenhuma, além de fechar.
Espaço removido durante a sessão | Aviso de vínculo encerrado e retorno ao primeiro espaço disponível. | Entendi.
Convite pendente | Faixa acima da lista com o nome do espaço e ação de aceitar. | Aceitar convite.
Falha ao carregar a lista | Erro com identificador e ação de tentar de novo. | Tentar de novo.
Um espaço apenas | Sem seletor, apenas nome e etiqueta. | Nenhuma.

### Tabela 7
ID | O que verifica | Critério
TISO-01 | Identificador de espaço no corpo do pedido. | Ignorado, e o evento de acesso registra a tentativa.
TISO-02 | Identificador de espaço na consulta da URL. | Ignorado.
TISO-03 | Identificador de espaço em cabeçalho do pedido. | Ignorado.
TISO-04 | Papel informado pelo cliente. | Ignorado, e o papel vem do vínculo.
TISO-05 | Conta com dois espaços lê caso do primeiro pelo identificador do segundo. | Recusa, e nenhum campo do caso aparece na resposta.
TISO-06 | Conta sem vínculo com espaço alheio pede caso desse espaço. | Recusa idêntica à de papel insuficiente.
TISO-07 | Lista de casos de um espaço. | Nenhum registro de outro espaço, e a contagem total confere com o espaço.
TISO-08 | Paginação de lista. | O total de páginas é calculado apenas sobre o espaço resolvido.
TISO-09 | Contagem e sugestão. | Nenhum número derivado de outro espaço.
TISO-10 | Consulta agregada com papel de espaço. | Recusada.
TISO-11 | Aplicativo pedindo serviço de escritório. | Recusa por superfície, mesmo com vínculo válido.
TISO-12 | Site pedindo serviço do consumidor. | Recusa por superfície.
TISO-13 | Vínculo removido durante a sessão. | Primeira requisição seguinte recusada, com estado de vínculo encerrado.
TISO-14 | Revogação de convite aceito antes do uso. | Vínculo não é criado.
TISO-15 | Token de convite usado duas vezes. | Segunda tentativa recusada.
TISO-16 | Convite com token inválido. | Nenhum nome de espaço na resposta.
TISO-17 | Mensagem de erro de espaço inexistente e de papel insuficiente. | Corpo, status e texto idênticos.
TISO-18 | Caso gravado com o espaço de origem. | Caso não pode ser lido com espaço diferente.
TISO-19 | Criação de espaço contábil sem declaração aceita. | Espaço não é criado, e nada parcial fica gravado.
TISO-20 | Criação idempotente por conta, tipo e CNPJ. | Segunda criação devolve o espaço existente, sem duplicar.

### Tabela 8
Código | Situação | Texto
TS-01 | Ação de troca. | Trocar de espaço
TS-02 | Título da lista. | Seus espaços
TS-03 | Ação de criação. | Abrir outro espaço
TS-04 | Marca do ativo. | atual
TS-05 | Troca com formulário aberto. | Você tem alterações não salvas. Trocar de espaço agora vai descartá-las.
TS-06 | Confirmação da troca. | Trocar assim mesmo
TS-07 | Cancelamento da troca. | Continuar aqui
TS-08 | Espaço suspenso. | Suspenso até regularizar a declaração de registro
TS-09 | Vínculo encerrado. | Seu acesso a este espaço foi encerrado pelo administrador.
TS-10 | Convite pendente. | Você foi convidado para o espaço Melem Advocacia.
TS-11 | Falha ao carregar. | Não conseguimos carregar seus espaços. Tente de novo em alguns instantes.
TS-12 | Lista vazia. | Você ainda não tem espaço de trabalho. Escolha um serviço para começar.