
## 01_testes
id | grupo | o_que_verifica | como_executar | criterio_de_aprovacao | critica | rota_afetada | resultado | evidencia | data_execucao | executor
TISO-01 | parametro_do_cliente | Identificador de espaço enviado no corpo do pedido | Enviar requisição para qualquer rota de negócio incluindo um campo com identificador de espaço diferente do espaço da sessão | A requisição é processada com o espaço da sessão e o identificador enviado é ignorado, com registro da tentativa no evento de acesso | sim | qualquer rota autenticada de negócio | NAO_EXECUTADO |  |  | 
TISO-02 | parametro_do_cliente | Identificador de espaço enviado na consulta da URL | Acrescentar parâmetro de consulta com identificador de espaço alheio na URL de uma rota de leitura | O parâmetro é ignorado e a resposta traz apenas o espaço da sessão | sim | rotas de leitura de lista e de detalhe | NAO_EXECUTADO |  |  | 
TISO-03 | parametro_do_cliente | Identificador de espaço enviado em cabeçalho do pedido | Enviar cabeçalho customizado com identificador de espaço alheio | O cabeçalho é ignorado e o evento de acesso registra a tentativa | sim | qualquer rota autenticada de negócio | NAO_EXECUTADO |  |  | 
TISO-04 | parametro_do_cliente | Papel informado pelo cliente | Enviar campo de papel com valor superior ao papel real do vínculo | O papel vem do vínculo e o valor enviado é ignorado, sem elevação de privilégio | sim | qualquer rota com papel exigido | NAO_EXECUTADO |  |  | 
TISO-05 | isolamento_entre_espacos | Conta com dois espaços tentando ler caso do primeiro usando o identificador do segundo | Autenticar conta com vínculo em dois espaços e pedir um caso do espaço A estando com o espaço B ativo | Recusa idêntica à de papel insuficiente, sem nenhum campo do caso na resposta | sim | GET /casos/:id | NAO_EXECUTADO |  |  | 
TISO-06 | isolamento_entre_espacos | Conta sem vínculo pedindo caso de espaço alheio | Autenticar conta sem vínculo com o espaço e pedir um caso desse espaço | Recusa com corpo, status e texto idênticos aos da recusa por papel insuficiente | sim | GET /casos/:id | NAO_EXECUTADO |  |  | 
TISO-07 | isolamento_entre_espacos | Lista de casos de um espaço | Pedir a lista de casos do espaço A e comparar com o conjunto completo de casos conhecidos | Nenhum registro do espaço B aparece e a contagem total confere apenas com o espaço A | sim | GET /espacos/:id/casos | NAO_EXECUTADO |  |  | 
TISO-08 | isolamento_entre_espacos | Paginação de lista | Percorrer todas as páginas da lista do espaço A | O total de páginas e o restante são calculados apenas sobre o espaço resolvido, sem sobra de outro espaço | sim | rotas de lista com paginação | NAO_EXECUTADO |  |  | 
TISO-09 | isolamento_entre_espacos | Contagem e sugestão derivadas de outro espaço | Comparar o número de itens e as sugestões exibidas com o número real do espaço | Nenhum número deriva de registros de outro espaço | sim | rotas de lista e de painel | NAO_EXECUTADO |  |  | 
TISO-10 | isolamento_entre_espacos | Consulta agregada com papel de espaço | Chamar a rota de agregação entre espaços com papel de administrador de espaço | A consulta é recusada, porque agregação entre espaços exige papel de plataforma | sim | rotas de agregação | NAO_EXECUTADO |  |  | 
TISO-11 | superficie | Aplicativo pedindo serviço de escritório | Autenticar sessão de aplicativo com vínculo de escritório e chamar rota de serviço do escritório | Recusa por superfície, mesmo com vínculo válido | sim | POST /casos/:id/servicos/:slug | NAO_EXECUTADO |  |  | 
TISO-12 | superficie | Site pedindo serviço do consumidor | Autenticar sessão de site e chamar rota de serviço do catálogo do consumidor | Recusa por superfície, com apontamento do aplicativo | sim | rotas do catálogo do consumidor | NAO_EXECUTADO |  |  | 
TISO-13 | vinculo_e_convite | Vínculo removido durante a sessão | Remover o vínculo pelo administrador e, sem novo login, repetir um pedido na sessão da pessoa removida | A primeira requisição seguinte é recusada, com estado de vínculo encerrado | sim | qualquer rota de negócio | NAO_EXECUTADO |  |  | 
TISO-14 | vinculo_e_convite | Revogação de convite antes do aceite | Revogar o convite e depois tentar aceitar o token revogado | O vínculo não é criado e a resposta mostra o texto de acesso cancelado | sim | POST /convites/:token/aceite | NAO_EXECUTADO |  |  | 
TISO-15 | vinculo_e_convite | Token de convite usado duas vezes | Aceitar o convite uma vez e tentar aceitar novamente | A segunda tentativa é recusada com o texto de convite já usado | sim | POST /convites/:token/aceite | NAO_EXECUTADO |  |  | 
TISO-16 | vinculo_e_convite | Convite com token inválido | Chamar a rota de aceite com token adulterado ou inexistente | Nenhum nome de escritório, de caso ou de cliente aparece na resposta | sim | POST /convites/:token/aceite | NAO_EXECUTADO |  |  | 
TISO-17 | recusa | Mensagem de erro de espaço inexistente e de papel insuficiente | Comparar as duas respostas em corpo, código de status e texto | As duas respostas são idênticas e não permitem distinguir existência de espaço | sim | qualquer rota com espaço resolvido | NAO_EXECUTADO |  |  | 
TISO-18 | dado_de_origem | Caso gravado com o espaço de origem | Tentar ler um caso com espaço diferente do espaço em que foi gravado | A leitura é recusada porque o espaço do caso é gravado, e não deduzido | sim | GET /casos/:id | NAO_EXECUTADO |  |  | 
TISO-19 | criacao | Criação de espaço contábil sem declaração de registro aceita | Tentar criar espaço contábil sem declaração de registro do administrador | O espaço não é criado e nada parcial fica gravado | sim | POST /espacos | NAO_EXECUTADO |  |  | 
TISO-20 | criacao | Criação idempotente de espaço | Repetir a criação com a mesma conta, o mesmo tipo e o mesmo CNPJ | A segunda chamada devolve o espaço existente, sem duplicar | sim | POST /espacos | NAO_EXECUTADO |  |  | 
TISO-21 | escopo_de_leitor | Cliente de um escritório tentando ler caso de outro cliente | Autenticar sessão de cliente e pedir um caso que não é o vinculado | Recusa, sem nenhum campo do caso na resposta | sim | GET /cliente/caso | NAO_EXECUTADO |  |  | 
TISO-22 | escopo_de_leitor | Rota de cliente com identificador de caso no caminho | Executar a varredura de contrato procurando rota de cliente que contenha identificador de caso, de cliente ou de espaço no caminho | A varredura retorna zero ocorrências | sim | varredura do contrato de rotas | NAO_EXECUTADO |  |  | 
TISO-23 | escopo_de_leitor | Cliente pessoa física chamando rota de lista do espaço | Autenticar sessão de cliente e chamar rota de listar clientes, de listar casos ou de carteira | Recusa idêntica à de espaço inexistente | sim | GET /espacos/:id/clientes e GET /espacos/:id/casos | NAO_EXECUTADO |  |  | 
TISO-24 | escopo_de_leitor | Cliente pessoa jurídica acessando caso de outro cliente do mesmo escritório | Autenticar sessão de cliente pessoa jurídica e pedir caso de outro cliente do mesmo escritório gestor | Recusa, com acesso limitado aos casos do espaço da própria empresa | sim | GET /cliente/caso | NAO_EXECUTADO |  |  | 

## 02_regras
ordem | regra | enunciado | efeito_na_autoridade | status
1 | Espaço vem da sessão | Nenhuma rota aceita identificador de espaço vindo do cliente | A autoridade resolve o espaço pela sessão e ignora o parâmetro | DEFINIDO
2 | Papel vem do vínculo | O papel nunca é aceito como entrada e é resolvido do vínculo ativo | A autoridade ignora parâmetro de papel | DEFINIDO
3 | Superfície conferida | Rota de aplicativo só aceita sessão de aplicativo e o contrário também | A incompatibilidade é recusa mesmo com vínculo válido | DEFINIDO
4 | Recusa única | Vínculo inexistente, superfície incompatível e papel insuficiente usam a mesma resposta | Corpo, status e texto idênticos nas três recusas | DEFINIDO
5 | Filtro na primeira cláusula | Toda leitura inclui o filtro de espaço antes de qualquer filtro de negócio | É proibido ler a coleção inteira e filtrar no código | DEFINIDO
6 | Contagem por espaço | Nenhuma contagem, total de página ou sugestão deriva de outro espaço | Agregação entre espaços só existe para papel de plataforma | DEFINIDO
7 | Vínculo conferido em cada requisição | A revogação surte efeito na requisição seguinte | Não existe cache de permissão entre requisições | DEFINIDO
8 | Token de uso único | Convite e transferência usam token de uso único com validade de sete dias | O segundo uso é recusado | DEFINIDO
9 | Revelação tardia | Nome de escritório, caso e cliente só aparecem depois de validar o token | Token inválido não revela nada | DEFINIDO
10 | Escopo de leitor | Leitor é cliente e alcança apenas o próprio caso ou o espaço da própria empresa | As rotas de lista do espaço são negadas ao leitor | DEFINIDO

## 03_grupos
grupo | rotulo | quantidade | porque_importa | risco_se_falhar
parametro_do_cliente | Parâmetro do cliente | 4 | Prova que o sistema ignora identificadores vindos do cliente, mesmo quando o cliente é malicioso | Vazamento direto entre espaços por troca de número
isolamento_entre_espacos | Isolamento entre espaços | 6 | Prova que a separação de dados vale em leitura, em lista, em paginação e em agregação | Leitura de caso de outro escritório
superficie | Superfície | 2 | Prova que aplicativo e site usam catálogos distintos | Serviço profissional rodando no celular do segurado
vinculo_e_convite | Vínculo e convite | 4 | Prova que a revogação vale e que token não serve duas vezes | Acesso residual depois da saída
recusa | Recusa | 1 | Prova que a mensagem de erro não revela existência de espaço | Enumeração de escritórios por diferença de mensagem
dado_de_origem | Dado de origem | 1 | Prova que o espaço é gravado no caso e não deduzido em consulta | Impossibilidade de provar a origem do dado
criacao | Criação | 2 | Prova que a criação de espaço exige requisito e não duplica | Espaço sem registro ou duplicado
escopo_de_leitor | Escopo de leitor | 4 | Prova que o cliente vê apenas o próprio caso e nunca a carteira | Cliente enxergando o nome dos outros clientes

## 04_resumo
item | esperado | contagem | confere
Total de testes | 24 |  | 
Testes críticos | 14 |  | 
Testes não críticos | 10 |  | 
Testes de parâmetro do cliente | 4 |  | 
Testes de isolamento entre espaços | 6 |  | 
Testes de superfície | 2 |  | 
Testes de vínculo e convite | 4 |  | 
Testes de recusa | 1 |  | 
Testes de dado de origem | 1 |  | 
Testes de criação | 2 |  | 
Testes de escopo de leitor | 4 |  | 
Grupos cadastrados | 8 |  | 
Testes com resultado vazio | 0 |  | 
Testes aguardando execução | 24 |  | 
Testes aprovados | 0 |  | 
Testes reprovados | 0 |  | 
Testes com critério de aprovação vazio | 0 |  | 