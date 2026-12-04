CONFIDENCIAL
Contrato de Rotas do Aplicativo do Consumidor
As trinta e sete rotas do aplicativo, resolvidas por sessão e sem identificador de espaço no caminho, com envio de documento, disparo da leitura, contratação, pagamento, entrega, transferência, direitos do titular e os quatorze testes de aceite
Versão 1.0
Data: 3 de dezembro de 2026
Autoria: Alex Albuquerque Jorge Melem, advogado
Documento confidencial. Circulação restrita à equipe de produto e aos responsáveis pela construção.
Especificação de produto. Não é parecer jurídico.
Sumário
Campo automático. Pressione F9 no Word, ou responda Sim ao aviso de atualização ao abrir o arquivo, para gerar a lista com os títulos e as páginas.
Sumário: pressione F9 no Word para atualizar os campos.
1. O que este contrato fecha
A auditoria de caminhos mostrou que nenhuma das trinta e nove rotas existentes pertencia ao aplicativo. O consumidor tinha nove serviços no catálogo, quatro abas desenhadas e um fluxo de contratação em quatro telas, e nenhum contrato de rota. Este arquivo fecha essa lacuna com trinta e sete rotas, na ordem em que a pessoa as usa.
Nenhuma rota do aplicativo carrega identificador de espaço no caminho. O aplicativo tem um espaço de consumidor por conta, e esse espaço é resolvido pela sessão. Isso não é economia de digitação, é a mesma regra de isolamento do módulo de espaço aplicada à superfície onde ela é mais fácil de violar, porque a URL fica visível e editável no aparelho.
A REGRA QUE GOVERNA TODAS AS TRINTA E SETE.  Rota do aplicativo começa com /app, resolve o espaço pela sessão e nunca aceita identificador de espaço, de papel ou de dono do caso vindo do cliente. Se o caminho tiver identificador de espaço, ele está errado por construção, mesmo que o servidor ignore o valor.
rotas/app.contrato.yaml
# rotas/app.contrato.yaml
superficie: aplicativo
prefixo: /app
espaco: resolvido_pela_sessao
identificador_de_espaco_no_caminho: proibido
identificador_de_papel_vindo_do_cliente: proibido
identificador_de_dono_do_caso_vindo_do_cliente: proibido
rotas: 37
Números fixos desta especificação
Os números abaixo valem para todo o documento e não admitem variação.
Tabela 1. Números fixos
Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada e nada foi executado.
2. As regras gerais do contrato
As dez regras abaixo valem para toda rota das seções 3 a 10. Rota que viole uma delas está errada mesmo quando funciona.
Tabela 2. Regras gerais
Os doze componentes de interface do aplicativo seguem o sistema visual claro: papel #FFFFFF, tinta #1F1F1F, apoio #7C8583, régua #E8E3D9 e destaque #D0613A. Componente fora dessa paleta não entra no contrato.
rotas/app.regras.yaml
# rotas/app.regras.yaml
prefixo: /app
sessao: 30 dias
codigo_de_acesso: 6 digitos
paginacao: 8 itens
arquivos_por_envio: 5
paginas_por_arquivo: 20
megabytes_por_arquivo: 20
formatos: [PDF, JPEG, PNG]
erro: identificador com prefixo ERR-APP no rodape da tela
3. Rotas de diagnóstico gratuito
O diagnóstico é questionário, sem documento. Ele não exige identificação e cria um registro temporário, que só se vincula à conta quando a pessoa escolhe guardar.
Tabela 3. Rotas de diagnóstico
TEXTO LITERAL DO RESULTADO PARCIAL
Título: O que encontramos no seu caso
Apoio: Três caminhos possíveis a partir das suas respostas.
Rótulo de cada item: Caminho possível
Rótulo do complemento: Falta comprovar
Aviso: Este diagnóstico orienta. Ele não é parecer jurídico, não garante resultado e não calcula valor de benefício.
Ação primária: Guardar meu resultado
Ação secundária: Começar de novo
4. Rotas de documento e de leitura
Este é o bloco que destrava a receita. Sem envio e sem leitura, a tela de pagamento confirmado manda a pessoa para um botão que não tem destino.
Tabela 4. Rotas de documento
Tabela 5. Os seis estados de leitura
O ESTADO QUE A PESSOA OLHA POR MINUTOS.  Entre o disparo e o resultado existe uma espera real. A tela de espera precisa nomear a etapa, dizer o tempo estimado e oferecer saída. Tela de espera muda, com roda girando, é onde o abandono acontece, e ele acontece depois de o dinheiro ter sido pago.
5. Rotas de catálogo, contratação e pagamento
O catálogo tem quarenta e sete serviços em cinco perfis: consumidor, escritório, contábil, empresa e administração. O aplicativo expõe apenas os nove do consumidor, distribuídos em quatro atos.
Tabela 6. Rotas de contratação
Tabela 7. Regras de valor e de cobrança
O prazo de sete dias de arrependimento e de estorno segue, em contexto de produto, a Lei 8.078/1990. O texto do botão de arrependimento declara o prazo e o canal, na mesma tela em que a pessoa pede.
rotas/pagamento.regras.yaml
# rotas/pagamento.regras.yaml
origem_do_valor: catalogo_vigente
valor_enviado_pelo_cliente: ignorado
idempotencia: obrigatoria
estados: [aguardando, em_analise, aprovado, recusado, expirado, estornado]
estorno_dias: 7
base_do_prazo: Lei 8.078/1990
6. Rotas de entrega
A entrega é o único produto que a pessoa baixa. Ela nasce de leitura concluída, entra na lista do caso e só sai por autorização registrada.
Tabela 8. Rotas de entrega
TEXTO LITERAL DA TELA DE ENTREGA
Bloco 1, resumo: O que foi analisado, com documento, período e data da leitura.
Bloco 2, cartão do documento: nome do arquivo, formato e tamanho.
Bloco 3, pendências: Quantas pendências continuam abertas, em texto.
Aviso, acima do botão: Este relatório é uma conferência de documentos. Não é parecer jurídico e não substitui a análise de um advogado.
Ação primária: Baixar o relatório
Ação secundária: Ver o comprovante
7. Rotas de acompanhamento e de assinatura
O acompanhamento é mensal e recorrente. Ele não é crédito, não é pacote e não aparece como saldo em nenhuma tela do consumidor.
Tabela 9. Rotas de acompanhamento
Tabela 10. Regras do acompanhamento
8. Rotas de transferência e de convite
A transferência é o momento em que o caso sai do espaço do consumidor e passa a ser lido por um advogado. O consentimento do titular é parte da rota, não do texto de ajuda.
Tabela 11. Rotas entre superfícies
O CONVITE QUE VAZARIA A CARTEIRA.  Se o link enviado ao cliente abrir a área de trabalho do escritório, o cliente de um escritório enxerga o nome dos outros clientes. A rota de aceite precisa vincular o convite ao caso e ao envio de documento, e nada além disso.
9. Rotas de conta, dispositivos e direitos do titular
O bloco de conta existe para que o titular exerça os direitos da Lei 13.709/2018 dentro do aplicativo, sem abrir chamado e sem esperar e-mail.
Tabela 12. Rotas de conta e de direitos
rotas/conta.direitos.yaml
# rotas/conta.direitos.yaml
resposta_ao_titular_dias: 15
base_do_prazo_de_resposta: Lei 13.709/2018
exportacao: com_estado_consultavel
link_de_download: vida_curta
exclusao: confirmação_por_texto
retencao_legal: declarada_antes_do_clique
A EXCLUSÃO QUE NÃO PODE SER TUDO.  A exclusão apaga o que é dado pessoal do titular e não apaga o que a lei manda guardar, como registro fiscal de pagamento e documento de caso com prazo de guarda. Prometer exclusão total e não cumprir é pior do que explicar o limite antes do clique.
10. Rotas de avisos e de suporte, testes e limite
Tabela 13. Rotas de avisos e suporte
Tabela 14. Verificações de aceite
Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada e não existe repositório em execução, e nada foi executado. As trinta e sete rotas são contrato de especificação e não foram implementadas nem testadas. Os prazos de quinze e de sete dias são regras de produto ancoradas nas leis citadas em contexto de produto, e não conclusão jurídica.
Anexo A. Tabela consolidada das trinta e sete rotas
A lista abaixo repete cada rota na ordem dos códigos A-01 a A-37, como aparece nas seções 3 a 10, no formato método, rota e módulo.
A-01. POST /app/diagnostico. Módulo: diagnóstico.
A-02. POST /app/diagnostico/:id/respostas. Módulo: diagnóstico.
A-03. GET /app/diagnostico/:id. Módulo: diagnóstico.
A-04. POST /app/diagnostico/:id/guardar. Módulo: diagnóstico.
A-05. POST /app/casos/:id/documentos. Módulo: documento.
A-06. GET /app/casos/:id/documentos. Módulo: documento.
A-07. DELETE /app/casos/:id/documentos/:docId. Módulo: documento.
A-08. POST /app/casos/:id/documentos/:docId/paginas/:n/recapturar. Módulo: documento.
A-09. POST /app/casos/:id/leitura. Módulo: leitura.
A-10. GET /app/casos/:id/leitura. Módulo: leitura.
A-11. GET /app/servicos. Módulo: catálogo.
A-12. POST /app/casos. Módulo: contratação.
A-13. POST /app/casos/:id/pagamento. Módulo: pagamento.
A-14. GET /app/casos/:id/pagamento. Módulo: pagamento.
A-15. GET /app/casos/:id/pagamento/recibo. Módulo: pagamento.
A-16. GET /app/casos/:id/entregas. Módulo: entrega.
A-17. POST /app/casos/:id/entregas/:id/baixar. Módulo: entrega.
A-18. GET /app/casos/:id/entregas/:id/arquivo. Módulo: entrega.
A-19. GET /app/casos. Módulo: acompanhamento.
A-20. GET /app/casos/:id. Módulo: acompanhamento.
A-21. POST /app/casos/:id/assinatura. Módulo: acompanhamento.
A-22. PATCH /app/casos/:id/assinatura. Módulo: acompanhamento.
A-23. POST /app/casos/:id/transferencia. Módulo: transferência.
A-24. DELETE /app/casos/:id/transferencia/:id. Módulo: transferência.
A-25. POST /app/convites/:token/aceite. Módulo: convite.
A-26. GET /app/conta. Módulo: conta.
A-27. PATCH /app/conta. Módulo: conta.
A-28. POST /app/conta/contato. Módulo: conta.
A-29. GET /app/conta/dispositivos. Módulo: conta.
A-30. DELETE /app/conta/dispositivos/:id. Módulo: conta.
A-31. POST /app/conta/exportacao. Módulo: direitos do titular.
A-32. GET /app/conta/exportacao/:id. Módulo: direitos do titular.
A-33. POST /app/conta/exclusao. Módulo: direitos do titular.
A-34. DELETE /app/conta/exclusao/:id. Módulo: direitos do titular.
A-35. GET /app/avisos. Módulo: avisos.
A-36. PATCH /app/avisos/preferencias. Módulo: avisos.
A-37. POST /app/suporte/solicitacao. Módulo: suporte.
O aplicativo não tem contrato menor que o do site, tem contrato diferente, e a diferença que importa é não carregar identificador de espaço no caminho.

### Tabela 0
Item | Valor
Rotas do aplicativo | 37, de A-01 a A-37
Superfícies | 1 de aplicativo e 1 de site
Arquivos por envio | 5 no máximo
Páginas por arquivo | 20 no máximo
Tamanho por arquivo | 20 megabytes no máximo
Formatos aceitos | PDF, JPEG e PNG
Dígitos do código de acesso | 6
Duração da sessão | 30 dias
Validade do token de transferência e do token de convite | 7 dias
Prazo de resposta ao titular | 15 dias, na forma da Lei 13.709/2018
Prazo de arrependimento e de estorno | 7 dias, na forma da Lei 8.078/1990
Testes de aceite | 14, de TA-01 a TA-14
Perfis de catálogo | 5: consumidor, escritório, contábil, empresa e administração
Serviços no catálogo | 47, sendo 9 do consumidor
Componentes de interface | 12
Sistema visual claro: papel | #FFFFFF
Sistema visual claro: tinta | #1F1F1F
Sistema visual claro: apoio | #7C8583
Sistema visual claro: régua | #E8E3D9
Sistema visual claro: destaque | #D0613A

### Tabela 1
Regra | Enunciado | Motivo
Prefixo | Toda rota do aplicativo começa com /app. | Separa a superfície no próprio caminho e impede chamada cruzada entre aplicativo e site.
Resolução de espaço | O espaço é resolvido na sessão, a partir do vínculo ativo da conta. | Elimina o identificador de espaço da URL e do corpo.
Superfície | Rota /app só aceita sessão criada no aplicativo. | Rota de site em sessão de aplicativo é recusada, e o contrário também.
Autoria do caso | O caso só é acessível se pertencer ao espaço resolvido. | O identificador do caso não é suficiente para autorizar leitura.
Papel | O consumidor é administrador do próprio espaço de consumidor, que tem um vínculo só. | Não existe convite para esse espaço.
Idempotência | Contratação, pagamento e execução de serviço exigem chave de idempotência. | O mesmo toque duas vezes não cobra duas vezes.
Paginação | Toda lista usa oito itens por vez, com contagem do restante e ordenação declarada. | Nenhuma rolagem infinita.
Erro | Todo erro tem identificador no rodapé da tela, com prefixo ERR-APP. | Erro de servidor não vaza nome de tabela, caminho interno nem identificador de outra conta.
Arquivo | O envio aceita PDF, JPEG e PNG, até cinco arquivos por vez, vinte páginas por arquivo e vinte megabytes por arquivo. | Formato fora da lista é recusado no cliente e no servidor.
Resposta de arquivo | O download é feito por rota autenticada, com URL de vida curta. | Nenhum caminho interno aparece na resposta da API.

### Tabela 2
Código | Método e rota | O que faz | Regra
A-01 | POST /app/diagnostico | Abre um diagnóstico anônimo e devolve o identificador temporário. | Sem sessão obrigatória, com limite por dispositivo e por endereço de rede.
A-02 | POST /app/diagnostico/:id/respostas | Grava a resposta de uma etapa e devolve a próxima. | Uma etapa por requisição, sem salto de etapa.
A-03 | GET /app/diagnostico/:id | Devolve o resultado parcial com os caminhos possíveis e o que falta comprovar. | Nunca afirma direito e nunca calcula valor.
A-04 | POST /app/diagnostico/:id/guardar | Vincula o diagnóstico à conta e o transforma em caso. | Exige identificação já feita e é idempotente.

### Tabela 3
Código | Método e rota | O que faz | Regra
A-05 | POST /app/casos/:id/documentos | Envia arquivo, com captura por página quando vier de câmera. | Multipart, formato e limites da seção 2, marca de tempo e resumo de integridade por arquivo.
A-06 | GET /app/casos/:id/documentos | Lista documentos com estado de leitura e contagem de páginas. | Oito itens por vez, com contagem do restante.
A-07 | DELETE /app/casos/:id/documentos/:docId | Remove documento enviado por engano. | Só antes do início da leitura, ou com o caso suspenso e sem cobrança.
A-08 | POST /app/casos/:id/documentos/:docId/paginas/:n/recapturar | Substitui uma página ilegível, sem reenviar o arquivo inteiro. | Grava nova versão e preserva a anterior para auditoria.
A-09 | POST /app/casos/:id/leitura | Dispara a leitura do documento. | Exige serviço contratado e pago, é idempotente e não inicia duas leituras do mesmo documento.
A-10 | GET /app/casos/:id/leitura | Devolve o estado do processamento e a etapa atual em texto. | Estado sempre com palavra, nunca só com cor.

### Tabela 4
Estado | Palavra na tela | Efeito
recebido | Documento recebido | Aguarda disparo.
em_leitura | Lendo o documento | Bloqueia novo disparo.
lido | Leitura concluída | Libera a conferência.
interrompido | Documento interrompido | Pede página nova ou novo arquivo.
nao_verificavel | Não deu para ler | Explica o motivo e oferece nova captura, sem cobrar de novo.
falhou | A leitura não foi concluída | Dispara estorno pela regra do módulo de estorno.

### Tabela 5
Código | Método e rota | O que faz | Regra
A-11 | GET /app/servicos | Lista os nove serviços do consumidor, em quatro atos, com preço em real. | Preço é obrigatório em todo item. Crédito nunca aparece.
A-12 | POST /app/casos | Abre o caso a partir do serviço escolhido e cria o espaço de consumidor quando não existir. | Resolve o primeiro ato do aplicativo, é idempotente por conta e serviço.
A-13 | POST /app/casos/:id/pagamento | Inicia o pagamento com Pix ou cartão e devolve o identificador da cobrança. | Valor vem do catálogo, nunca do cliente.
A-14 | GET /app/casos/:id/pagamento | Devolve o estado da cobrança. | Seis estados: aguardando, em análise, aprovado, recusado, expirado e estornado.
A-15 | GET /app/casos/:id/pagamento/recibo | Devolve o recibo em PDF, com valor, data, forma e identificador. | Emitido apenas para cobrança aprovada.

### Tabela 6
Regra | Enunciado | Motivo
Origem do valor | O valor vem da tabela de catálogo vigente no momento do pedido. | Cliente que envia valor é recusado, e a tentativa é registrada.
Chave de idempotência | A mesma chave devolve o mesmo resultado, sem nova cobrança. | Toque duplo é o erro de cobrança mais comum.
Valor repetido | O rótulo do botão repete o valor. | A pessoa confirma sabendo quanto paga.
Estorno | Toda cobrança aprovada com falha técnica posterior entra na regra do módulo de estorno. | Política escrita precisa de execução.

### Tabela 7
Código | Método e rota | O que faz | Regra
A-16 | GET /app/casos/:id/entregas | Lista as entregas do caso com nível, data e pendências abertas. | Oito itens por vez, com contagem do restante.
A-17 | POST /app/casos/:id/entregas/:id/baixar | Autoriza o download e devolve URL de vida curta. | Registra data, hora e dispositivo do download.
A-18 | GET /app/casos/:id/entregas/:id/arquivo | Entrega o arquivo a partir da autorização anterior. | Exige autorização válida e não reabre o arquivo para quem não pediu.

### Tabela 8
Código | Método e rota | O que faz | Regra
A-19 | GET /app/casos | Lista os casos da conta com etapa, prazo em texto e situação. | Oito itens por vez, ordenação por prazo ascendente.
A-20 | GET /app/casos/:id | Lê o caso, com etapa atual, histórico e o que falta. | Uma etapa por tela, com barra de etapa em texto.
A-21 | POST /app/casos/:id/assinatura | Ativa o acompanhamento mensal. | Valor mensal visível, forma de cancelamento declarada na mesma tela.
A-22 | PATCH /app/casos/:id/assinatura | Pausa, retoma ou cancela o acompanhamento. | Cancelamento tem efeito no ciclo seguinte e não apaga o histórico.

### Tabela 9
Regra | Enunciado | Motivo
Cobrança recorrente | O acompanhamento é mensal, com valor declarado e sem crédito. | Consumidor não vê crédito em nenhuma tela.
Cancelamento | Cancelar tem um toque e não exige contato com suporte. | Cancelamento difícil gera reclamação e perda de confiança.
Pausa | Pausar suspende a cobrança e preserva o caso. | Quem viaja ou espera documento não precisa cancelar.

### Tabela 10
Código | Método e rota | O que faz | Regra
A-23 | POST /app/casos/:id/transferencia | Gera código de compartilhamento do caso com um advogado, com escopo escolhido pelo titular. | Token de uso único, sete dias, consentimento registrado com data, hora e lista do que foi compartilhado.
A-24 | DELETE /app/casos/:id/transferencia/:id | Revoga o acesso concedido. | Efeito na requisição seguinte do advogado, com registro da revogação.
A-25 | POST /app/convites/:token/aceite | Aceita convite de escritório para enviar documento de caso. | O convite abre apenas o caso indicado e nunca a carteira do escritório.

### Tabela 11
Código | Método e rota | O que faz | Regra
A-26 | GET /app/conta | Lê dados da conta, plano vigente e situação. | Não devolve crédito, porque consumidor não tem crédito.
A-27 | PATCH /app/conta | Corrige nome e dados cadastrais. | Alteração de dado sensível exige confirmação por código.
A-28 | POST /app/conta/contato | Troca o contato de acesso, com confirmação nos dois contatos. | Exige código no contato atual e no novo, para impedir troca por terceiro.
A-29 | GET /app/conta/dispositivos | Lista dispositivos com sessão ativa, data do último acesso e origem. | Base para o titular encerrar o que não reconhece.
A-30 | DELETE /app/conta/dispositivos/:id | Encerra a sessão de um dispositivo. | Efeito imediato, inclusive na sessão que fez o pedido, com aviso prévio.
A-31 | POST /app/conta/exportacao | Pede a exportação dos dados pessoais. | Prazo de quinze dias, na forma da Lei 13.709/2018, com estado consultável.
A-32 | GET /app/conta/exportacao/:id | Consulta o estado e baixa o pacote quando estiver pronto. | Link de vida curta e registro do download.
A-33 | POST /app/conta/exclusao | Pede a exclusão da conta e dos dados. | Exige confirmação por texto e informa o que é retido por obrigação legal e por prazo declarado.
A-34 | DELETE /app/conta/exclusao/:id | Cancela o pedido de exclusão antes da execução. | Só vale enquanto o estado for de espera.

### Tabela 12
Código | Método e rota | O que faz | Regra
A-35 | GET /app/avisos | Lista avisos de prazo e de andamento. | Ordenação por prazo e marcação de lido.
A-36 | PATCH /app/avisos/preferencias | Grava preferência de aviso por e-mail e por aplicativo. | Preferência declarada na tela de conta precisa de rota que a execute.
A-37 | POST /app/suporte/solicitacao | Abre solicitação de suporte, com identificador de erro quando houver. | Toda tela de erro que oferece falar com o suporte precisa desta rota.

### Tabela 13
ID | O que verifica | Critério
TA-01 | Rota do aplicativo com identificador de espaço no caminho. | Nenhuma existe, e a varredura de contrato retorna zero.
TA-02 | Rota /app chamada em sessão de site. | Recusa por superfície.
TA-03 | Chamada de rota do aplicativo alterando identificador de espaço no corpo. | Ignorado, com registro da tentativa.
TA-04 | Envio de documento com seis arquivos. | Recusa antes do upload completo.
TA-05 | Envio de formato fora da lista. | Recusa no cliente e no servidor.
TA-06 | Disparo duplo de leitura. | Uma única leitura, com a segunda requisição devolvendo o mesmo estado.
TA-07 | Contratação com a mesma chave de idempotência. | Uma única cobrança.
TA-08 | Valor enviado pelo cliente no corpo do pagamento. | Ignorado, e o valor do catálogo prevalece.
TA-09 | Leitura com falha. | Estado falhou e estorno disparado pela regra do módulo de estorno.
TA-10 | Download sem autorização prévia. | Recusa.
TA-11 | Revogação de transferência. | Acesso do advogado encerrado na requisição seguinte.
TA-12 | Aceite de convite de cliente. | Acesso restrito ao caso, e nenhuma carteira visível.
TA-13 | Exportação de dados. | Concluída dentro de quinze dias, com estado consultável e link de vida curta.
TA-14 | Exclusão de conta. | Dados pessoais apagados, retenção legal preservada e informada antes do clique.