Confidencial
ESPECIFICAÇÃO DE PRODUTO
Motor de Conferência: Regras, Entradas e Saídas
O contrato de regra, as doze regras de núcleo, os treze eixos de revisão, as sete regras de conferência de pagamento com as sete situações por competência, o contrato de saída e os testes de aceite
Versão: 1.0
Data: 3 de dezembro de 2026
Autoria: Alex Albuquerque Jorge Melem, advogado
Este documento é especificação de produto e não é parecer jurídico.
Sumário
Sumário: ao abrir o arquivo no Word, responda Sim para atualizar os campos e montar este sumário com os títulos e as páginas.
1. Escopo e natureza
A conferência é o que transforma dado extraído em afirmação verificável. Ela recebe o que o motor de leitura extraiu do CNIS e do PPP, aplica regras com identificador e devolve resultado em três estados. Não produz prognóstico, não produz percentual e não produz valor de benefício.
A diferença que sustenta o produto é esta: qualquer sistema consegue dizer que encontrou um vínculo. Poucos conseguem dizer que o vínculo está comprovado na página três, que o período seguinte tem divergência de remuneração e que falta a carta de concessão para fechar a carência. A diferença está na regra e na âncora, e é isso que este documento fixa.
A referência normativa aparece apenas em contexto de produto. A Lei 8.213/91 é a origem dos parâmetros que a base curada versiona e que cada regra declara no campo de parâmetro. A Lei 13.709/2018 orienta o tratamento dos dados pessoais que o motor lê no CNIS, no PPP e nos extratos de pagamento. A Lei 8.078/1990 orienta a clareza da informação entregue ao titular, porque o relatório precisa ser legível por quem não é técnico.
O QUE ESTE DOCUMENTO NÃO É
Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada, não existe repositório em execução e nada foi executado. As regras abaixo descrevem comportamento de motor.
Nenhuma delas conclui direito adquirido, reconhece tempo especial para agente específico ou calcula valor de benefício, e nenhuma foi implementada ou testada. Os parâmetros normativos de cada regra dependem da base curada na versão vigente.
2. O contrato de regra
Toda regra do motor tem a mesma estrutura. Isso não é formalidade: sem os nove campos abaixo, a regra não pode entrar na entrega, porque não seria possível reproduzir o resultado nem apontar a prova.
Os nove campos obrigatórios
Os três estados de resultado
Os quatro tipos de pendência
Os seis estados de leitura
contrato_de_regra.md
Toda regra é declarativa e obedece ao mesmo formato: identificador, versão, entrada, parâmetro com versão da base, cálculo com memória, saída em um dos três estados, âncora obrigatória, limiar de confiança e conduta de falha.

Nenhuma regra lê campo que não esteja declarado na entrada.
Nenhuma regra grava resultado sem âncora.
Nenhuma regra inventa valor para campo ausente: campo ausente produz estado ausente, nunca estimativa.
Nenhuma regra aplica parâmetro sem gravar a versão da base que o forneceu.
Nenhuma regra muda de resultado entre duas execuções com a mesma entrada e a mesma versão.

Confiança abaixo de 0,85 impede resultado automático e abre pendência de conferência humana, preservando o resultado calculado como registro interno e não como afirmação no relatório.
3. As doze regras de núcleo
As regras de núcleo trabalham sobre o que o CNIS e o PPP entregam. Cada uma abaixo traz a entrada, a saída e o que a distingue das demais.
CF-01 a CF-06
CF-07 a CF-12
A REGRA QUE MAIS CONFUNDE O TITULAR
A CF-07. O motor não conclui que o período é especial, e sim que o PPP preenche os pontos que a base exige para aquela exposição. A diferença parece pequena e não é. A primeira frase afirma um direito, a segunda afirma um fato documental. O produto só pode afirmar a segunda.
4. Os treze eixos de revisão
Os eixos são categorias de verificação sobre benefício já concedido. Cada eixo compara o que o documento de concessão registra com o que o CNIS e o PPP sustentam, e devolve os três estados. A regra não afirma que a revisão procede. Ela afirma se o dado do documento está coerente com o dado do extrato.
RV-01 a RV-07
RV-08 a RV-13
O QUE OS EIXOS NÃO SÃO
Os treze eixos são categorias de produto, e não hipóteses jurídicas de procedência. O motor não decide se a revisão é cabível, se o prazo existe ou se há decadência. Ele aponta incoerência entre documento e extrato, com página e trecho, e para aí. A conclusão é do profissional, e o produto nunca a antecipa.
5. A conferência de pagamento e as sete situações
A conferência de pagamento trabalha por competência, e não por total. O total esconde o erro, porque uma competência paga a maior compensa uma paga a menor.
As sete situações por competência
PG-01 a PG-07
A REGRA QUE EVITA ACUSAÇÃO FALSA
A diferença entre sem_informacao e nao_pago. Sem dado não é ausência de pagamento. Tratar competência sem informação como não paga produz lista de valores que não existem, e a pessoa leva isso ao profissional como se fosse crédito. Sem informação fica sem informação.
6. O contrato de saída
A saída do motor é o que alimenta o relatório. Ela é estruturada, e não texto livre, porque o relatório precisa destacar trecho, abrir a página e contar pendência.
Estrutura do resultado
Como a saída vira relatório
Sistema visual do relatório
7. O que o motor nunca faz
As cinco proibições abaixo são parte do contrato, e cada uma tem teste na seção 8.
As cinco proibições
TEXTO LITERAL DO ACHADO DIVERGENTE
Item: Remuneração de 03/2019
Estado: Divergente
Origem 1: página 4 do CNIS, valor 2.100,00
Origem 2: página 2 do PPP, valor 2.450,00
Memória: os dois documentos declaram a mesma competência com valores diferentes.
Ação: enviar o documento que comprova a remuneração
Apoio: toque para ver os dois trechos
8. Os vinte testes de aceite do motor
Verificações
9. Limite desta entrega
Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada e não existe repositório em execução, e nada foi executado.
As doze regras de núcleo, os treze eixos, as sete regras de pagamento e os vinte testes são especificação e não foram implementados nem testados. Os parâmetros normativos de cada regra dependem da base curada na versão vigente e precisam de validação antes da construção.
Os eixos de revisão são categorias de produto e não afirmação de procedência em caso concreto. Nenhuma passagem deste documento reconhece tempo especial para agente determinado, conclui direito adquirido ou calcula valor de benefício.
Anexo A. Checklist de fechamento do motor
Toda regra tem os nove campos declarados.
Toda regra lê apenas campo declarado na entrada.
Nenhum resultado é gravado sem âncora de página e trecho.
Campo ausente produz estado ausente.
Toda regra grava a versão da base.
Confiança abaixo de 0,85 abre conferência humana.
As doze regras de núcleo estão implementadas.
Os treze eixos estão implementados como comparação documental.
As sete situações por competência existem e sem_informacao não vira nao_pago.
Nenhuma saída contém percentual, chance ou valor de benefício.
O relatório traz carimbo de versão do motor e da base.
As pendências têm tipo e ação esperada.
Os vinte testes passam antes da entrega.
O motor não decide o direito, ele prova o documento, e a diferença entre as duas coisas é o que separa conferência de opinião.

### Tabela 0
Campo | O que é | O que acontece se faltar
Identificador | Código estável, como CF-01, que nunca muda de significado. | O resultado deixa de ser auditável entre versões.
Versão | Versão da regra, incrementada a cada alteração de parâmetro. | Reprocessamento muda resultado antigo sem registro.
Entrada | Lista fechada dos campos do documento que a regra lê. | A regra passa a ler campo não declarado.
Parâmetro | Valor normativo usado, com a versão da base que o forneceu. | O resultado não se sustenta depois de mudar a base.
Cálculo | Fórmula ou comparação, com a memória em texto. | A pessoa não entende por que o resultado foi aquele.
Saída | Um dos três estados, sempre com os campos de apoio. | O relatório fica ambíguo.
Âncora | Página, trecho e posição de cada dado que sustentou o resultado. | A afirmação vira opinião.
Limiar | Confiança mínima para resultado automático. | Achado ruim entra como comprovado.
Falha | O que fazer quando a entrada está incompleta. | A regra quebra em silêncio.

### Tabela 1
Estado | Significa | O que aparece no relatório
comprovado | O dado existe e sustenta o que a regra verifica. | Item com página, trecho e ação de ver no documento.
divergente | O dado existe e não sustenta, ou dois documentos divergem. | Item com as duas origens citadas e a memória da diferença.
ausente | O dado não existe no documento enviado. | Item com a pendência e a ação esperada do titular.

### Tabela 2
Tipo | Quando nasce | Ação oferecida ao titular
documento_faltante | A regra precisa de documento que não foi enviado. | Enviar o documento, com nome e formato.
pagina_ilegivel | A página não permitiu leitura. | Recapturar apenas aquela página, sem cobrança.
divergencia | Dois documentos apontam dados diferentes. | Enviar o documento que comprova, com o trecho em conflito citado.
conferencia_humana | A confiança ficou abaixo do limiar. | Nenhuma ação do titular, com prazo interno de análise.

### Tabela 3
Estado de leitura | Significa | Efeito na conferência
lido | Página processada com texto reconhecido e confiança igual ou acima de 0,85. | Segue para as regras de núcleo.
lido_com_ressalva | Texto reconhecido com confiança abaixo de 0,85. | Entra como pendência de conferencia_humana e não como comprovado.
ilegivel | Página sem texto reconhecível. | Pendência pagina_ilegivel, com recaptura daquela página.
ausente | Documento esperado que não foi enviado. | Pendência documento_faltante.
duplicado | Mesmo documento enviado mais de uma vez. | Uma via é mantida e as demais são registradas como duplicidade.
conflitante | Dois documentos do mesmo tipo com dados diferentes. | Comparação com as duas origens citadas e saída divergente.

### Tabela 4
Código | Regra | Entrada | Saída e memória
CF-01 | Tempo de contribuição | Períodos do CNIS com data de início e de fim. | Total em anos, meses e dias, com a lista de períodos somados e a lista de períodos descontados por concomitância.
CF-02 | Carência | Competências com recolhimento. | Total de competências e a lista das competências que faltam, com mês e ano.
CF-03 | Qualidade de segurado | Último vínculo, último recolhimento e período de graça declarado na base. | Situação em texto, com a data de referência usada, sem prognóstico.
CF-04 | Vínculo sem data de fim | Vínculos com início e sem fim. | Divergente, com a lista de vínculos abertos e o pedido de comprovação.
CF-05 | Período concomitante | Competências sobrepostas entre dois ou mais vínculos. | Divergente quando a sobreposição não está declarada, com a memória da sobreposição.
CF-06 | Remuneração ausente | Competências sem valor de remuneração. | Ausente, com a lista de competências e o pedido de documento.

### Tabela 5
Código | Regra | Entrada | Saída e memória
CF-07 | Tempo especial por exposição | PPP com agente nocivo, intensidade, técnica, EPC e EPI com eficácia declarada. | Comprovado quando o PPP preenche os pontos exigidos pela base, com a ressalva de que a regra não conclui enquadramento nem conversão.
CF-08 | Divergência entre CNIS e PPP | Períodos e empregadores dos dois documentos. | Divergente, com as duas origens citadas, cada uma com sua página e seu trecho.
CF-09 | Salário de contribuição por competência | Remuneração declarada e valor recolhido. | Comprovado quando os dois conferem, e divergente quando não conferem, com a diferença em valor.
CF-10 | Data de início do benefício | Data de entrada do requerimento e documentos de concessão. | Comprovado quando a data confere, e divergente com as duas datas citadas.
CF-11 | Renda mensal entre cálculo e pagamento | Valor apurado no documento de concessão e valor efetivamente pago. | Divergente com a diferença em valor e a competência de cada um.
CF-12 | Desconto aplicado no pagamento | Descontos registrados e descontos autorizados declarados. | Divergente quando há desconto sem autorização declarada, com valor e competência.

### Tabela 6
Código | Eixo | O que compara
RV-01 | Tempo de contribuição não computado | Períodos do CNIS contra períodos considerados na concessão.
RV-02 | Vínculo não reconhecido | Empregadores do CNIS contra empregadores considerados na concessão.
RV-03 | Remuneração não considerada | Competências com remuneração contra competências usadas no cálculo declarado.
RV-04 | Atividade especial não convertida | Períodos do PPP contra períodos com conversão declarada.
RV-05 | Período rural não computado | Período rural declarado e comprovado contra período considerado.
RV-06 | Carência averbada de forma diversa | Competências com recolhimento contra carência registrada na concessão.
RV-07 | Data de início divergente | Data do requerimento e documentos contra data de início registrada.

### Tabela 7
Código | Eixo | O que compara
RV-08 | Reajuste não aplicado | Competências de reajuste da base contra valores pagos por competência.
RV-09 | Desconto não autorizado | Descontos registrados no pagamento contra autorizações declaradas.
RV-10 | Cumulação indevida | Benefícios recebidos em paralelo contra regra de acumulação da base.
RV-11 | Cálculo de renda mensal | Memória de cálculo declarada contra regra de cálculo da base.
RV-12 | Dados cadastrais divergentes | Nome, documento e data de nascimento entre documentos.
RV-13 | Pagamento em competência indevida | Competências pagas contra competências devidas.

### Tabela 8
Código | Situação | Significado
ST-01 | pago | Valor pago igual ao valor devido.
ST-02 | nao_pago | Competência devida sem pagamento registrado.
ST-03 | pago_a_menor | Valor pago inferior ao devido.
ST-04 | pago_a_maior | Valor pago superior ao devido.
ST-05 | pago_em_duplicidade | Dois pagamentos para a mesma competência.
ST-06 | em_analise | Competência com processamento pendente no documento.
ST-07 | sem_informacao | Competência sem dado no documento enviado.

### Tabela 9
Código | Regra | Entrada | Saída
PG-01 | Competência devida | Período de concessão e regra de competências devidas. | Lista de competências devidas, com memória.
PG-02 | Competência paga | Extrato de pagamento. | Lista de competências pagas com valor.
PG-03 | Diferença por competência | As duas listas anteriores. | Uma situação para cada competência, sem total agregado.
PG-04 | Duplicidade | Competências com mais de um pagamento. | Situação pago_em_duplicidade, com os valores e as datas de cada pagamento.
PG-05 | Data de pagamento | Data de crédito de cada competência. | Divergência entre a data devida e a data em que o valor foi creditado, sem cálculo de juros.
PG-06 | Consignação e desconto | Descontos por competência. | Divergência quando o desconto não tem autorização declarada.
PG-07 | Lacuna de informação | Competências sem dado. | Situação sem_informacao, que nunca é tratada como não paga.

### Tabela 10
Campo | Conteúdo | Obrigatório
regra | Identificador, versão e versão da base. | Sim
estado | Comprovado, divergente ou ausente. | Sim
itens | Lista de itens afetados, cada um com identificador e descrição curta. | Sim
ancora | Página, trecho com até duzentos caracteres e posição, para cada item. | Sim, quando o estado não é ausente.
memoria | Cálculo em texto, legível por pessoa. | Sim, quando há cálculo.
valores | Valores em centavos e datas, quando houver. | Não
pendencia | Tipo e ação esperada, quando o estado é ausente ou divergente. | Sim, nesses casos.
confianca | Menor confiança entre os campos que sustentaram o resultado. | Sim

### Tabela 11
Bloco do relatório | O que mostra | Regra
Resumo | Documento, período e data da leitura. | Uma vez por documento.
Comprovados | Itens comprovados, com ação de ver na página. | Ordenação por página.
Divergências | Itens divergentes, com as duas origens. | Ordenação por severidade e depois por página.
Pendências | Itens ausentes, com a ação esperada. | Ordenação por tipo.
Carimbo | Versão do motor, versão da base e data. | Sempre no pé do relatório.

### Tabela 12
Token | Cor | Uso
papel | #FFFFFF | Fundo do relatório e das páginas impressas.
tinta | #1F1F1F | Texto principal e títulos.
apoio | #7C8583 | Rótulos secundários, carimbo de versão e rodapé.
régua | #E8E3D9 | Linhas de separação entre blocos.
destaque | #D0613A | Estado divergente e pendência aberta.
âmbar | #F2A65A | Estado ausente e leitura com ressalva.

### Tabela 13
Proibição | Motivo
Calcular valor de benefício. | Valor depende de decisão do órgão e não é conferência de documento.
Afirmar direito adquirido ou expectativa de direito. | O produto orienta e não conclui.
Atribuir percentual de chance ou probabilidade. | Percentual não é conferível e cria expectativa.
Preencher campo ausente por estimativa. | Estimativa sem documento é opinião disfarçada.
Arredondar tempo ou valor em favor de qualquer parte. | Arredondamento esconde divergência.

### Tabela 14
ID | O que verifica | Critério
TMC-01 | Regra sem âncora. | A gravação é recusada, e o teste reprova a implementação.
TMC-02 | Campo ausente. | Estado ausente, nunca estimativa.
TMC-03 | Confiança abaixo do limiar. | Resultado não entra como comprovado e abre conferência humana.
TMC-04 | Mesma entrada e mesma versão. | Resultado idêntico nas duas execuções.
TMC-05 | Mudança de versão da base. | Resultado grava a nova versão e o anterior permanece consultável.
TMC-06 | CF-01 com período concomitante. | Total desconta a sobreposição e a memória lista os períodos descontados.
TMC-07 | CF-02 com competência sem recolhimento. | Competência aparece na lista de faltantes.
TMC-08 | CF-03. | Situação em texto, com data de referência, sem prognóstico.
TMC-09 | CF-04 com vínculo aberto. | Estado divergente e pendência de comprovação.
TMC-10 | CF-07 com PPP incompleto. | Não resulta comprovado, e a pendência indica o ponto faltante.
TMC-11 | CF-08. | As duas origens aparecem com página e trecho distintos.
TMC-12 | RV-01. | Período não computado aparece com a página do CNIS e a página da concessão.
TMC-13 | RV-08. | Reajuste não aplicado aparece por competência, sem total agregado.
TMC-14 | PG-03. | Situação por competência, sem total.
TMC-15 | PG-07. | Competência sem dado resulta sem_informacao e nunca nao_pago.
TMC-16 | PG-04. | Duplicidade lista os dois pagamentos com data e valor.
TMC-17 | Varredura de proibições no texto de saída. | Zero ocorrências de percentual, de chance e de valor de benefício.
TMC-18 | Âncora com trecho acima de duzentos caracteres. | O trecho é cortado em duzentos, preservando o início.
TMC-19 | Pendência dispensada. | Exige motivo escrito e preserva o histórico.
TMC-20 | Relatório gerado. | Carimbo com versão do motor e versão da base presente no pé.