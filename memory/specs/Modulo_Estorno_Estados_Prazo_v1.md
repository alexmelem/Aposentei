Confidencial
Módulo de Estorno, Estados e Prazo de Sete Dias
Os quatro gatilhos de estorno, os sete estados, as regras de valor, o prazo de sete dias, o que bloqueia e o que libera, os textos literais e os dezesseis testes de aceite
Versão 1.0
Data: 3 de dezembro de 2026
Autoria: Alex Albuquerque Jorge Melem, advogado
Documento: especificação de produto, não é parecer jurídico
Sumário
O sumário é um campo automático. No Word, confirme a atualização dos campos ao abrir o arquivo.
Sumário: pressione F9 no Word para atualizar.
1. O que este módulo fecha
A política de estorno está escrita com todas as letras e o sistema não a executa. Ela promete devolver crédito não utilizado, devolver o valor integral em falha técnica, devolver a parte proporcional quando há consumo parcial e concluir em até sete dias. Nenhuma dessas quatro promessas tem rota, estado, prazo medido nem comprovante. Este módulo fecha essa distância.
Promessa escrita com prazo declarado não é só texto de marketing, é expectativa criada. Quando o prazo passa sem execução, o problema deixa de ser produto e passa a ser reclamação com data.
A REGRA QUE GOVERNA O MÓDULO
Estorno não é favor, é consequência. Cada gatilho tem valor, prazo e estado definidos antes de o caso acontecer. Se a decisão depender de julgamento caso a caso, o prazo de sete dias não é cumprido nunca.
Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada e nada foi executado.
2. Os quatro gatilhos
Tabela 1. Gatilhos, valor e prazo
POR QUE O ARREPENDIMENTO É INTEGRAL MESMO COM DOWNLOAD
Discutir centavos com quem baixou o arquivo custa mais em atendimento, reclamação e reputação do que devolver. A regra de produto devolve integral em sete dias e trata o custo como custo de aquisição, não como perda.
Tabela 2. Diferença entre estorno de dinheiro e devolução de crédito
3. Os sete estados
Tabela 3. Estados do estorno
Tabela 4. Transições permitidas
O ESTADO QUE FALTA EM TODO ESTORNO MAL FEITO
O estado falhou. A operadora recusa, o dado de cartão está vencido, a chave Pix foi encerrada. Sem esse estado, o caso fica parado em processamento para sempre e o suporte não sabe o que fazer. O estorno precisa de um estado de falha que pede dado novo, e não de um estado de espera eterna.
4. As regras de valor
estorno_regras_de_valor.md
Regra 1, falha técnica. Valor integral do serviço, sem dedução e sem análise de mérito. A falha é do sistema e o titular não tem dever de provar nada.
Regra 2, documento não verificável. Valor integral, mas apenas depois de o titular recusar a nova captura ou de a segunda tentativa falhar. Antes disso, a oferta é nova captura, e não estorno.
Regra 3, consumo parcial. Valor proporcional ao não utilizado, calculado sobre o período ou sobre os vínculos efetivamente cobertos. A memória de cálculo vai na tela, com a fração usada e a fração devolvida, e vai no comprovante.
Regra 4, arrependimento. Valor integral, sem dedução, em até sete dias da compra, mesmo quando o arquivo já foi baixado.
Regra 5, crédito não utilizado. Devolução de crédito ao saldo do espaço, sem devolução de dinheiro, quando a compra foi de pacote de crédito e nenhum crédito foi consumido.
Regra 6, limite. A soma dos estornos de um mesmo serviço nunca excede o valor pago por aquele serviço. Segunda devolução do mesmo item é recusada por duplicidade.
Regra 7, arredondamento. O valor é calculado em centavos e a devolução é arredondada para cima, em favor do titular. Centavo de diferença não vale discussão.
Regra 8, registro. Todo estorno grava gatilho, valor pago, valor devolvido, fração usada, autor da decisão, data, hora e identificador da operadora.
Tabela 5. Memória de cálculo, exemplo de consumo parcial
O QUE A MEMÓRIA DE CÁLCULO IMPEDE
Sem a conta na tela, o titular não sabe por que recebeu menos do que pagou e conclui que foi enganado. Com a conta na tela, a mesma devolução parcial vira explicação e não vira reclamação.
5. O prazo de sete dias
O prazo de sete dias é a espinha do módulo. Ele começa no pedido, e não na análise, e é contado em dias corridos. O que ele mede é a conclusão registrada, não a intenção de devolver.
Tabela 6. Prazos por etapa
TEXTO LITERAL DO ACOMPANHAMENTO DO ESTORNO 
Título: Estorno do serviço
Linha de estado: Em análise
Linha de valor: Valor pago 197 reais. Valor a devolver 197 reais.
Linha de prazo: Previsão de devolução até 10 de dezembro.
Linha de motivo: O documento não pôde ser lido na segunda tentativa.
Ação primária: Ver comprovante, quando concluído
Ação secundária: Contestar, quando recusado
Apoio: A devolução vai para o mesmo meio de pagamento usado na compra.
6. O que bloqueia e o que libera
Tabela 7. Efeito sobre o caso e sobre o espaço
Tabela 8. Regras de bloqueio
7. Os textos literais
Tabela 9. Textos de estado e de ação
8. Os dezesseis testes de aceite
São dezesseis testes de aceite, identificados de TES-01 a TES-16, e todos precisam passar antes da entrega.
Tabela 10. Verificações
9. Limite desta entrega
Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada e não existe repositório em execução, e nada foi executado. O módulo não foi implementado nem testado. O prazo de sete dias é regra de produto e não conclusão sobre prazo legal. A política de estorno já estava escrita e o sistema não a executa, e a distância entre a política e a execução é o que este módulo fecha em especificação.
As referências normativas usadas neste documento são de produto, e não análise de caso: Lei 8.078/1990, Lei 13.709/2018 e Lei 8.213/91. A Lei 8.078/1990 orienta o arrependimento em sete dias; a Lei 13.709/2018 orienta o tratamento de dados do documento lido e a exclusão pedida pelo titular; a Lei 8.213/91 orienta a leitura de vínculos e períodos nos documentos previdenciários. Nenhuma delas é aqui aplicada a caso concreto, e nada neste documento garante resultado de reclamação.
Anexo A. Checklist de fechamento do estorno
Doze itens verificáveis antes de considerar o módulo fechado.
os quatro gatilhos existem no código com valor e prazo definidos;
a falha técnica dispara estorno sem ação do titular;
os sete estados existem com transições declaradas;
o estado de falha tem nova tentativa e aviso;
a memória de cálculo aparece na tela e no comprovante;
o arredondamento é em favor do titular;
a soma dos estornos não excede o valor pago;
o caso bloqueia nova cobrança enquanto houver estorno em análise;
o comprovante é emitido ao concluir;
o estorno de crédito aparece no extrato do espaço;
o prazo é medido em dias corridos e escalado quando estoura;
os dezesseis testes passam antes da entrega.
Política de estorno sem rota e sem estado é promessa com data, e data vencida é reclamação.

### Tabela 0
Gatilho | Quando ocorre | Valor a devolver | Prazo | Quem inicia
Falha técnica. | A leitura falha, o documento não pode ser processado ou a entrega não é gerada. | Integral, sem discussão. | Quarenta e oito horas para análise e sete dias para o crédito. | O sistema, de forma automática, sem pedido do titular.
Documento não verificável. | O documento enviado não permite leitura suficiente e a nova captura também falha. | Integral, com oferta de novo envio antes de estornar. | Sete dias. | O sistema, com confirmação do titular.
Consumo parcial. | O serviço entregue cobre parte do período ou parte dos vínculos informados. | Proporcional ao não utilizado, com memória de cálculo visível. | Sete dias. | O titular ou o sistema, quando a cobertura for inferior ao contratado.
Arrependimento. | O titular desiste em até sete dias da compra, na forma de produto que acompanha a Lei 8.078/1990. | Integral, mesmo quando o arquivo já foi baixado. | Sete dias. | O titular, na tela do caso.

### Tabela 1
Ponto | Consumidor | Escritório, contábil e empresa
O que se devolve. | Dinheiro, na mesma forma de pagamento. | Crédito, de volta ao saldo do espaço.
Prazo. | Sete dias corridos. | Sete dias corridos para o crédito voltar ao saldo.
Comprovante. | Recibo de estorno em PDF. | Registro no extrato de crédito do espaço.
Quem vê. | O titular no aplicativo. | Administrador e financeiro no site.

### Tabela 2
Estado | Palavra na tela | Quem pode estar aqui | O que acontece
solicitado | Estorno solicitado | Estado inicial. | Registro de gatilho, valor, motivo, autor e origem. Nada é devolvido ainda.
em_analise | Em análise | Falha técnica, documento não verificável e consumo parcial. | Prazo de quarenta e oito horas para falha técnica e de sete dias para os demais. Bloqueia nova cobrança no caso.
aprovado | Estorno aprovado | Decisão registrada com valor final e memória de cálculo. | Aguarda execução financeira.
em_processamento | Devolvendo o valor | Valor aprovado enviado ao meio de pagamento. | Aguarda confirmação da operadora.
concluido | Valor devolvido | Confirmação recebida. | Comprovante disponível e caso encerrado para cobrança.
recusado | Estorno não aprovado | Motivo escrito, em linguagem simples, com caminho de contestação em trinta dias. | Caso permanece ativo.
falhou | Não conseguimos devolver | Falha na operadora ou dado de pagamento inválido. | Nova tentativa automática e aviso ao titular com ação de atualizar dados.

### Tabela 3
De | Para | Condição
solicitado | em_analise | Sempre, na criação.
em_analise | aprovado | Valor apurado e motivo registrado.
em_analise | recusado | Motivo escrito e caminho de contestação.
aprovado | em_processamento | Execução iniciada.
em_processamento | concluido | Confirmação da operadora.
em_processamento | falhou | Recusa ou erro da operadora.
falhou | em_processamento | Nova tentativa autorizada.
recusado | em_analise | Contestação apresentada em até trinta dias.
Qualquer estado não concluído | solicitado | Reabertura com novo gatilho, quando aplicável.

### Tabela 4
Item | Regra | Exemplo com números fixos de teste
Valor pago. | Valor do catálogo vigente na compra. | 197 reais.
Período coberto. | Período informado pelo documento. | 120 meses.
Período lido. | Período efetivamente conferido. | 90 meses.
Fração usada. | Período lido dividido pelo período coberto. | Sessenta e cinco por cento.
Fração devolvida. | Um menos a fração usada. | Trinta e cinco por cento.
Valor devolvido. | Valor pago multiplicado pela fração devolvida, arredondado para cima. | 69 reais e 95 centavos.

### Tabela 5
Etapa | Prazo | O que acontece se estourar
Falha técnica, análise. | Quarenta e oito horas. | Aprovação automática, sem esperar decisão humana.
Falha técnica, crédito. | Sete dias. | Aviso ao titular com estado e previsão, e escalada interna.
Documento não verificável. | Sete dias. | Aprovação automática.
Consumo parcial. | Sete dias. | Aprovação pelo valor mínimo entre o calculado e o pedido do titular.
Arrependimento. | Sete dias. | Aprovação automática.
Crédito na conta do titular. | Sete dias após a aprovação. | Escalada e registro de atraso.
Cartão de crédito. | Dois ciclos de fatura após a aprovação. | Aviso ao titular com a data prevista na fatura.
Contestação de recusa. | Trinta dias para o titular apresentar. | Análise em quarenta e oito horas após a contestação.

### Tabela 6
Situação | Bloqueia | Libera
Estorno em análise. | Novo disparo de leitura e nova contratação no mesmo caso. | Consulta ao histórico e exportação de dados.
Estorno aprovado. | Cobrança no caso. | Abertura de novo caso com outro serviço.
Estorno concluído. | Nada no caso, que passa a encerrado para cobrança. | Tudo, inclusive abrir novo caso.
Estorno recusado. | Nada, com motivo registrado. | Contestação e novo pedido com gatilho diferente.
Estorno falhou. | A devolução, até o dado ser atualizado. | Atualização de dado de pagamento.

### Tabela 7
Regra | Enunciado | Motivo
Não cobra duas vezes. | Enquanto houver estorno em análise no caso, nova cobrança no mesmo caso é recusada. | Evita pagar e receber em paralelo.
Preserva o histórico. | Estorno não apaga caso, documento nem entrega. | Apagar destrói a prova do próprio estorno.
Não apaga documento. | O documento enviado permanece disponível para exportação do titular, salvo pedido de exclusão. | Direito do titular é independente do estorno.
Registra a recusa. | Toda recusa grava motivo em linguagem simples e autor. | Recusa sem motivo não é auditável.

### Tabela 8
Código | Situação | Texto
TE-01 | Falha técnica detectada. | Não conseguimos concluir a leitura do seu documento. O valor será devolvido integralmente.
TE-02 | Documento não verificável. | O documento enviado não permite leitura suficiente. Você pode enviar de novo, sem pagar outra vez, ou receber o valor de volta.
TE-03 | Consumo parcial. | O serviço cobriu 90 dos 120 meses informados. A devolução é proporcional à parte não utilizada.
TE-04 | Arrependimento. | Você pode desistir em até 7 dias da compra e receber o valor integral.
TE-05 | Confirmação do estorno. | Estorno solicitado. Você acompanha o andamento por aqui.
TE-06 | Estorno aprovado. | Estorno aprovado no valor de 197 reais. A devolução será feita para o mesmo meio de pagamento.
TE-07 | Estorno concluído. | Valor devolvido. O comprovante está disponível.
TE-08 | Estorno recusado. | Não foi possível aprovar o estorno. Motivo: o serviço foi entregue dentro do período contratado.
TE-09 | Contestação. | Se você não concorda, pode contestar em até 30 dias.
TE-10 | Estorno falhou. | Não conseguimos devolver o valor. Confira o dado de pagamento ou fale com o suporte.
TE-11 | Prazo estourado. | O prazo de devolução passou. Estamos escalando o caso e você será avisado da nova data.
TE-12 | Recusa de nova cobrança. | Existe um estorno em análise neste caso. Você poderá contratar de novo quando ele for concluído.

### Tabela 9
ID | O que verifica | Critério
TES-01 | Falha de leitura dispara estorno. | Estado solicitado criado sem ação do titular.
TES-02 | Falha técnica tem aprovação automática. | Estado aprovado em até quarenta e oito horas, sem decisão humana.
TES-03 | Documento não verificável oferece nova captura antes do estorno. | Estorno só após recusa ou segunda falha.
TES-04 | Consumo parcial calcula proporção. | Memória de cálculo presente na tela e no comprovante.
TES-05 | Arredondamento em favor do titular. | Valor devolvido nunca inferior ao calculado.
TES-06 | Arrependimento em sete dias. | Estorno integral mesmo com arquivo baixado.
TES-07 | Arrependimento no oitavo dia. | Recusa com motivo e caminho de contestação.
TES-08 | Soma dos estornos de um serviço. | Nunca excede o valor pago.
TES-09 | Segunda devolução do mesmo item. | Recusada por duplicidade.
TES-10 | Estorno em análise bloqueia nova cobrança no caso. | Recusa com texto TE-12.
TES-11 | Estorno concluído. | Comprovante disponível e caso encerrado para cobrança.
TES-12 | Estado falhou. | Nova tentativa automática e aviso ao titular.
TES-13 | Prazo estourado. | Aviso TE-11 e registro de escalada.
TES-14 | Contestação de recusa. | Aceita em até trinta dias e reanalisada em quarenta e oito horas.
TES-15 | Estorno de crédito no escritório. | Crédito volta ao saldo do espaço e aparece no extrato.
TES-16 | Estorno não apaga histórico. | Caso, documento e entrega permanecem disponíveis, salvo exclusão pedida pelo titular.