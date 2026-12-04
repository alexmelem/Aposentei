CONFIDENCIAL
Fechamento Técnico do Produto Aposentei
Matriz corrigida com leitor limitado ao próprio caso, motor de leitura do CNIS e do PPP, modelo de documento, leitura, achado, pendência e entrega, espaço de pessoa jurídica gerido por escritório, modo aplicativo, convite de cliente, painel contábil de divergências, acompanhamento do consumidor e telas de plano corrigidas

Versão: 3.0
Data: 3 de dezembro de 2026
Autoria: Alex Albuquerque Jorge Melem, advogado
Classificação: Confidencial

Sumário
Sumário: atualize o campo no Word para gerar os títulos e as páginas.

1. ESCOPO E NATUREZA
Este documento fecha um vazamento e completa quatro motores que faltavam. O vazamento estava na definição anterior de leitor, que dava a esse papel acesso às rotas de listar clientes e listar casos do espaço. Como ficou decidido que leitor é o cliente do escritório, essa definição permitia que o cliente de um escritório enxergasse o nome dos outros clientes. A correção está na seção 2 e é a peça mais importante do arquivo.
Sobre os motores: o produto tinha tela, rota e texto, e não tinha o que produz a entrega. Leitura do CNIS e do PPP, modelo de achado com âncora de página, conferência e entrega são os quatro motores que faltavam, e estão nas seções 3, 4 e 5. O restante do documento fecha as peças de espaço de pessoa jurídica, de interface, de painel contábil, de acompanhamento e de plano, sempre na mesma lógica: cada afirmação do produto precisa de uma origem verificável.
A numeração de rotas usada em todo o arquivo é fechada: noventa rotas totais, sendo setenta e nove da versão anterior, seis novas de acesso do cliente, quatro do espaço de pessoa jurídica gerida e uma de divergência contábil. Cinco papéis de espaço (administrador, responsável técnico, assistente, financeiro e leitor), dois escopos de leitor (caso único e espaço de pessoa jurídica) e quatro tipos de espaço (consumidor, escritório, contábil e empresa), mais o subtipo empresa gerida. O catálogo tem quarenta e sete serviços.
O QUE ESTE DOCUMENTO NÃO É
Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada, não existe repositório em execução e nada foi executado. Nenhuma tela descrita aqui foi construída, nenhuma rota foi implementada e nenhum teste foi rodado. O protótipo visual existente é conceito navegável com dados fixos e não representa sistema em operação.
2. MATRIZ CORRIGIDA: LEITOR LIMITADO AO PRÓPRIO CASO
A correção tem uma causa e três consequências. A causa é que leitor deixou de ser um papel interno e passou a representar o cliente do escritório. As consequências são: o leitor perde todas as rotas de escopo de espaço, ganha um conjunto próprio de rotas de escopo de caso, e a resolução de espaço passa a exigir escopo declarado no vínculo.
O que muda na definição do papel

Rotas que perdem o leitor

São onze rotas de escopo de espaço que deixam de responder ao leitor. A negação é a mesma em todos os casos, com resposta idêntica à de recurso inexistente, para que a negativa não vire sinal de que o recurso existe em outro lugar.
As seis rotas novas do cliente

A REGRA QUE FECHA O VAZAMENTO
Nenhuma rota de escopo de cliente carrega identificador de caso, de cliente ou de espaço no caminho. O vínculo entre conta e caso é resolvido na autoridade, a partir da sessão, e o cliente recebe exatamente uma resposta. Se a rota aceitasse identificador, bastaria trocar um número para ler o caso de outro cliente, que é o vazamento que esta seção existe para impedir.
autoridade/resolver-escopo.ts
export function resolverEscopo(sessao, recurso) {
  if (sessao.papel === "leitor") {
    const vinculo = vinculoDaSessao(sessao);        // nunca da rota
    if (!vinculo) return negar("inexistente");
    if (vinculo.escopo === "caso")  return casoUnico(vinculo, recurso);
    if (vinculo.escopo === "espaco") return espacoDoCliente(vinculo, recurso);
    return negar("inexistente");
  }
  return escopoDoPapelInterno(sessao, recurso);
}

// nenhuma rota /cliente/* le parametro de caso, cliente ou espaco
Os dois escopos de leitor

Os quatro testes novos de isolamento

Os quatro testes novos somam vinte testes de isolamento no total, dos quais quatro são de escopo de leitor.
TEXTO LITERAL DA VISÃO DO CLIENTE
Título: Seu caso
Etapa: Etapa 2 de 4: Análise
Prazo: Sem prazo pendente
Bloco 1: Documentos enviados
Bloco 2: Entregas
Ação primária: Enviar documento
Apoio no rodapé: Você vê apenas o seu caso. A carteira do escritório não fica visível.
Com as seis rotas de cliente, a matriz sobe para oitenta e cinco rotas. As quatro rotas do espaço de pessoa jurídica, na seção 6, levam a oitenta e nove. A rota de divergência contábil, na seção 8, leva a noventa rotas totais.
3. MOTOR DE LEITURA DO CNIS E DO PPP
A leitura é o que transforma arquivo em dado conferível. Ela é determinística, versionada e rastreável. Cada campo extraído carrega página, confiança e trecho de origem, porque sem isso o relatório não pode apontar onde está o achado. O motor lê o CNIS e o PPP, que são os dois documentos que sustentam a conferência de tempo de contribuição e de exposição a agente nocivo no contexto de produto da Lei 8.213/91.
Campos extraídos do CNIS

Os seis grupos de pontos do PPP, cinquenta e oito pontos

Regras do motor de leitura

motor/leitura-cnis.ts
campo = { valor, pagina, trecho, posicao, confianca, motor, base }

if (!campo.pagina || !campo.trecho) {
  descartar(campo);                       // achado sem ancora nao entra
}
if (campo.confianca < 0.70) {
  abrirPendencia("conferencia_humana", campo);
}
if (campo.ausenteNoDocumento) {
  registrarAchado({ tipo: campo.tipo, estado: "ausente", ancora: pagina });
}
Tratamento de página ilegível

A REGRA QUE EVITA COBRANÇA DUPLA
A recaptura de página nunca gera cobrança nova, e a terceira tentativa na mesma página libera a devolução integral. Cobrar de novo por página ilegível é o defeito que produz reclamação com fundamento, porque a ilegibilidade não é culpa demonstrável do titular.
Os seis estados de leitura, revisados

4. MODELO DE DOCUMENTO, LEITURA, ACHADO, PENDÊNCIA E ENTREGA
Faltava o modelo que sustenta a promessa central do produto, que é mostrar o que está comprovado, onde está e o que falta. Cada entidade abaixo existe para que uma frase do relatório possa ser rastreada até uma página do documento original.
As cinco entidades

Listas fechadas do modelo

Regra da âncora de página

O modelo é também o limite de exposição de dado pessoal: o relatório mostra o trecho necessário para conferir o item, com identificação mascarada, e essa decisão de produto segue o que a Lei 13.709/2018 exige de finalidade e de minimização, sem que este documento faça análise jurídica do tema.
TEXTO LITERAL DO ACHADO NO RELATÓRIO
Item: Vínculo com a empresa X
Estado: Comprovado
Origem: página 3 do CNIS
Trecho: matrícula 12345, admissão 02/2015
Apoio: toque para ver no documento
O QUE A ÂNCORA MUDA NO PRODUTO
Sem âncora, o relatório é opinião. Com âncora, o relatório é conferência, porque cada afirmação aponta a página e o trecho, e o titular pode verificar sozinho. É a diferença entre um produto que se acredita e um produto que se confere.
5. A CONFERÊNCIA E A ENTREGA
A conferência transforma achado em afirmação. Ela aplica regras com identificador sobre o dado extraído, e cada regra produz um resultado em três valores: comprovado, divergente ou ausente. Nunca produz percentual e nunca produz prognóstico.
Regras de conferência do núcleo

O que a conferência nunca faz

Composição da entrega

6. ESPAÇO DE PESSOA JURÍDICA GERIDO POR ESCRITÓRIO
A decisão foi permitir que o escritório abra espaço para cliente pessoa jurídica. Isso cria um subtipo de espaço, e o subtipo precisa de regra de plano, de fatura e de papel, senão o escritório passa a pagar por algo que não controla, ou o cliente passa a ver o que não deve. O contexto de produto é o da sociedade de advogados descrita na Lei 8.906/1994, sem que este documento trate de aspecto disciplinar ou de honorário.
O subtipo empresa gerida

As quatro rotas novas

A DECISÃO QUE NÃO PODE SER AMBÍGUA
Quem paga o espaço gerido é o escritório, e quem é dono do dado é o cliente. Se essa separação não estiver escrita, o escritório cancela o plano e o cliente perde o histórico, ou o cliente sai e leva a fatura do escritório junto. Está escrito aqui, e vale para toda a construção.
espacos/empresa-gerida.ts
espacoGerido = {
  tipo: "empresa",
  subtipo: "gerida",
  gestor: escritorio.id,          // quem paga
  titular: clientePj.id,          // quem e dono do dado
  plano: escritorio.plano,        // assento consumido no escritorio
  fatura: escritorio.fatura,
}

if (assinaturaDoClienteGerido) recusar("contratar plano");
7. MODO APLICATIVO NO PROTÓTIPO E CONVITE DE CLIENTE
Estas duas peças são de interface. A primeira é comportamento do protótipo existente, e a segunda é tela nova. Nenhuma das duas foi implementada no protótipo, porque o protótipo é conceito navegável e a alteração exige nova rodada de construção.
Modo aplicativo: o que muda

Regras do modo aplicativo

Tela de convite de cliente: as três telas

Regras do convite de cliente

As duas peças usam o sistema visual do produto: papel #FFFFFF, tinta #1F1F1F, apoio #7C8583, régua #E8E3D9, destaque #D0613A, âmbar #F2A65A.
8. PAINEL CONTÁBIL COM DOZE LINHAS DE DIVERGÊNCIA
O painel contábil existia como desenho e não tinha fonte. Ele passa a ter a rota de divergência, com sete tipos, doze linhas na primeira dobra e prazo em texto.
Os sete tipos de divergência

Rota do painel contábil

As doze linhas do painel

A REGRA QUE O PAINEL NÃO PODE QUEBRAR
O painel mostra divergência, e não valor agregado. Sem total, sem média e sem gráfico. O contador não precisa de indicador de vaidade no painel, precisa saber qual empresa tem prazo hoje e qual competência está sem guia.
9. ACOMPANHAMENTO DO MEU CASO E OS SETE AVISOS
O acompanhamento do consumidor é assinatura mensal, sem crédito, e o que ele entrega é aviso e continuidade. Ele não gera relatório novo. Os sete avisos abaixo são o produto inteiro do acompanhamento, e sem eles a assinatura não tem o que entregar. A relação de consumo do produto é tratada no contexto da Lei 8.078/1990, no que ela exige de informação clara antes da contratação.
Os sete avisos do acompanhamento

Regras do acompanhamento

10. TELAS DE PLANO CORRIGIDAS
A revisão anterior achou sete problemas na tela de plano. Os sete estão corrigidos abaixo, e a correção do benefício anual segue a decisão registrada: quinze por cento a mais de crédito no plano anual, e não desconto no preço.
Os sete achados e a correção

O benefício anual

REGRA DE ARREDONDAMENTO DO BENEFÍCIO ANUAL
O benefício de quinze por cento é concedido em crédito, e o crédito é a única unidade que aceita fração. As sete regras abaixo existem para que o arredondamento não vire promessa descumprida nem fração de caso na tela.
As sete regras de arredondamento

A decisão de arredondar para cima tem custo declarado e conhecido. Arredondar para baixo descumpriria o percentual prometido, e arredondar para o mais próximo geraria caso em que o cliente recebe menos do que o anunciado. O custo do arredondamento para cima fica registrado como custo de aquisição, e não como perda.
TEXTO LITERAL DA TELA DE PLANO CORRIGIDA
Título: Escolha seu plano
Apoio: Capacidade em casos completos. A cobrança pode ser mensal ou anual.
Controle: Mensal | Anual
Apoio no anual: No plano anual você recebe 15% a mais de crédito por mês.
Plano Escritório: 5 casos completos. R$ 349 por mês.
Plano Pro: 11 casos completos mais crédito equivalente a 50 por cento de um caso. R$ 649 por mês. Etiqueta: Mais escolhido.
Plano Multi: 20 casos completos. R$ 1.149 por mês.
Apoio de troca: Mudar de plano no meio do ciclo cobra a diferença dos dias restantes.
Apoio de espaços: A quantidade de espaços de trabalho da sua conta depende do plano contratado.
Ação primária: Escolher este plano
Ação secundária: Voltar
11. LIMITE DESTA ENTREGA
Este documento é especificação de produto e não é parecer jurídico. A aplicação foi zerada e não existe repositório em execução, e nada foi executado. As noventa rotas, os seis estados de leitura, as cinco entidades, os cinquenta e oito pontos do PPP, os sete avisos e as telas corrigidas são especificação e não foram implementados nem testados. O modo aplicativo e a tela de convite de cliente estão especificados e não foram implementados no protótipo existente, que é conceito navegável com dados fixos. As referências legais aparecem em contexto de produto e não constituem conclusão jurídica.
A ausência de execução é parte do registro: nenhum teste de isolamento foi rodado, nenhuma leitura de CNIS ou de PPP foi disparada e nenhuma entrega foi gerada. O que existe é a matriz de decisão que a construção deverá seguir, com os números fechados que a revisão anterior cobrava.

ANEXO A. CHECKLIST DE FECHAMENTO
1. leitor perdeu as onze rotas de escopo de espaço;
2. as seis rotas de cliente resolvem o vínculo pela sessão e não aceitam identificador no caminho;
3. os dois escopos de leitor estão implementados, caso único e espaço de pessoa jurídica;
4. os quatro testes novos de isolamento passam;
5. o motor de leitura extrai os dezenove campos do CNIS com âncora e confiança;
6. os cinquenta e oito pontos do PPP estão cobertos em seis grupos;
7. página ilegível gera pendência de página e recaptura sem cobrança;
8. a terceira tentativa libera estorno;
9. as cinco entidades existem com as listas fechadas;
10. nenhum achado é gravado sem âncora de página;
11. a entrega grava versão do motor e versão da base normativa;
12. o espaço gerido tem plano e fatura no escritório e dado do cliente;
13. a transferência de titularidade preserva histórico;
14. o modo aplicativo troca navegação, tabelas e densidade sem rolagem horizontal;
15. o convite de cliente tem escopo de uma ação e revelação tardia;
16. o painel contábil mostra doze linhas por tipo de divergência com prazo em texto;
17. os sete avisos do acompanhamento têm canal, gatilho e texto;
18. os sete achados da tela de plano estão corrigidos e o anual dá quinze por cento de crédito.
Um produto que promete mostrar onde está o problema precisa saber apontar a página, e um papel que representa o cliente não pode enxergar a carteira.
### Tabela 0
Ponto | Definição anterior | Definição vigente
Natureza | Papel interno de leitura, para estagiário, sócio em leitura e auditor. | Papel de cliente, externo, vinculado a um caso ou a um espaço de pessoa jurídica.
Escopo | Espaço inteiro, com acesso a carteira, clientes e casos. | Caso único, ou espaço da própria empresa quando o cliente é pessoa jurídica.
Rotas de lista | Permitidas em clientes, casos, entregas e serviços. | Negadas em todas.
Origem do vínculo | Convite de equipe. | Convite de cliente, com escopo de caso.
Download | Condicionado à permissão do administrador. | Condicionado à autorização registrada no próprio caso.
Presença no site | Aparecia na aba Equipe como membro. | Não aparece na Equipe. Aparece apenas como contraparte do caso.
### Tabela 1
Rota | Permissão anterior | Permissão vigente
GET /painel | Permitido | Negado
GET /espacos/:id/entregas | Permitido | Negado
GET /espacos/:id/exposicao | Permitido | Negado
GET /espacos/:id/clientes | Permitido | Negado
GET /espacos/:id/casos | Permitido | Negado
GET /espacos/:id/servicos | Permitido | Negado
GET /casos/:id/documentos | Permitido | Negado
GET /casos/:id/servicos | Permitido | Negado
GET /casos/:id/entregas | Permitido | Negado
POST /casos/:id/entregas/:id/baixar | Condicionado | Negado
GET /base-normativa | Permitido | Negado
### Tabela 2
Código | Método e rota | O que devolve | Papel | Regra
L-01 | GET /cliente/caso | O caso vinculado à sessão de cliente, com etapa, prazo em texto e responsável. | Leitor | Uma única resposta. A rota não aceita identificador de caso no caminho, e o vínculo é resolvido pela sessão.
L-02 | GET /cliente/caso/etapa | A etapa atual e o prazo em texto, para a barra de etapa. | Leitor | Sempre em texto, nunca em data absoluta.
L-03 | GET /cliente/caso/documentos | Documentos do caso vinculado, com estado de leitura e data. | Leitor | Apenas do caso vinculado.
L-04 | POST /cliente/caso/documentos | Envio de documento pelo próprio cliente. | Leitor | Mesmos limites do aplicativo: cinco arquivos, vinte páginas e vinte megabytes por arquivo.
L-05 | GET /cliente/caso/entregas | Entregas do caso vinculado, com nível e data. | Leitor | Nível completo ou subsídio, sempre declarado.
L-06 | POST /cliente/caso/entregas/:id/baixar | Autoriza o download da entrega. | Leitor | Registra data, hora e dispositivo, e exige autorização registrada no caso.
### Tabela 3
Escopo | Quando se aplica | O que alcança | O que nunca alcança
Caso único | Cliente pessoa física com um caso no escritório. | Um caso, seus documentos e suas entregas. | Carteira, outros clientes, outros casos e catálogo do espaço.
Espaço de pessoa jurídica | Cliente pessoa jurídica com espaço próprio gerido pelo escritório. | Todos os casos e entregas da própria empresa. | Casos de outros clientes do escritório e a carteira do escritório.
### Tabela 4
ID | O que verifica | Critério
TISO-21 | Cliente de um escritório tentando ler caso de outro cliente. | Recusa, e nenhum campo do caso aparece na resposta.
TISO-22 | Rota de cliente com identificador de caso no caminho. | A rota não existe, e a varredura de contrato retorna zero ocorrências.
TISO-23 | Cliente pessoa física chamando rota de lista do espaço. | Recusa idêntica à de espaço inexistente.
TISO-24 | Cliente pessoa jurídica acessando caso de outro cliente do mesmo escritório. | Recusa, com escopo limitado ao espaço da própria empresa.
### Tabela 5
Grupo | Campo | Tipo | Obrigatório
Identificação | Nome do titular | Texto | Sim
Identificação | NIT ou CPF, sempre mascarado | Texto | Sim
Identificação | Data de nascimento | Data | Sim
Vínculo | Razão social do empregador | Texto | Sim
Vínculo | CNPJ ou CEI do empregador | Texto | Sim
Vínculo | Tipo de vínculo | Lista fechada | Sim
Vínculo | Data de início | Data | Sim
Vínculo | Data de fim | Data | Não, e a ausência é um achado
Vínculo | Indicador de vínculo ativo | Booleano | Sim
Período | Competência | Mês e ano | Sim
Período | Remuneração | Valor | Sim
Período | Indicador de período concomitante | Booleano | Não
Contribuição | Competência recolhida | Mês e ano | Sim
Contribuição | Valor recolhido | Valor | Sim
Contribuição | Tipo de recolhimento | Lista fechada | Sim
Resumo | Primeiro vínculo | Data | Sim
Resumo | Último vínculo | Data | Sim
Resumo | Total de competências com recolhimento | Número | Sim
Resumo | Total de competências sem recolhimento | Número | Sim
### Tabela 6
Grupo | Quantidade | O que cobre
Identificação da empresa | 6 | Razão social, CNPJ, estabelecimento, período, responsável pelo preenchimento e data.
Identificação do trabalhador | 7 | Nome, documento, matrícula, admissão, demissão, função e setor.
Descrição da atividade | 12 | Atividade exercida, local, período, jornada, condições e medidas de controle.
Agentes nocivos | 18 | Código, descrição, intensidade, limite de tolerância, técnica empregada, EPC e EPI, com eficácia declarada.
Responsabilidade técnica | 8 | Nome do responsável, registro profissional, número do documento técnico, data e assinatura.
Conclusão e anexos | 7 | Enquadramento declarado, período sugerido, anexos e observações.
### Tabela 7
Regra | Enunciado | Motivo
Versão obrigatória | Toda leitura grava a versão do motor e a versão da base normativa. | Sem versão, o resultado não se sustenta depois.
Determinismo | A mesma entrada com a mesma versão produz o mesmo resultado. | Reprocessamento não pode mudar o passado.
Confiança por campo | Todo campo extraído grava confiança entre zero e um. | Campo de baixa confiança vira pendência de conferência.
Âncora obrigatória | Todo campo extraído grava página, trecho e posição. | Sem âncora, o achado não entra na entrega.
Nada de inferência silenciosa | Campo ausente no documento não é preenchido por estimativa. | A ausência é achado.
Foto e arquivo | Leitura de arquivo digital e de foto usam o mesmo motor, com confiança menor para foto. | A foto não pode virar segunda classe de resultado.
### Tabela 8
Situação | O que o motor faz | O que o app mostra | O que o caso registra
Página com corte ou brilho | Marca a página como ilegível e segue nas demais. | Pendência de página, com pedido de recaptura daquela página. | Pendência aberta, sem cobrança nova.
Página em branco | Marca como ausente e segue. | Pendência de página ausente. | Pendência aberta.
Documento protegido por senha | Interrompe o documento inteiro. | Estado interrompido, com explicação. | Nenhuma cobrança nova até novo envio.
Terceira tentativa na mesma página | Marca o documento como não verificável. | Estado não verificável, com oferta de novo envio sem cobrança ou devolução do valor. | Estorno disponível pela regra do módulo de estorno.
Falha do provedor de leitura | Marca o documento como falhou. | Estado falhou, com aviso de devolução. | Estorno automático por falha técnica.
### Tabela 9
Estado | Palavra na tela | Efeito
recebido | Documento recebido | Aguarda disparo, não bloqueia nada.
em_leitura | Lendo o documento | Bloqueia novo disparo, com tempo estimado declarado.
lido | Leitura concluída | Libera a conferência e a entrega.
interrompido | Documento interrompido | Pede documento novo ou página nova, sem cobrança.
nao_verificavel | Não deu para ler | Explica o motivo, oferece novo envio sem cobrança e libera estorno.
falhou | A leitura não foi concluída | Dispara estorno pela regra de falha técnica.
### Tabela 10
Entidade | Campos | Relação | Regra
documento | Identificador, caso, espaço, tipo em lista fechada, estado geral, resumo de integridade, páginas, origem do envio, enviado por, data. | Pertence a um caso. | O espaço é gravado no documento e nunca deduzido do caso em consulta.
pagina | Número, referência de imagem, estado em lista fechada, confiança de legibilidade, versão. | Pertence a um documento. | A mesma página pode ter versões, e a anterior é preservada para auditoria.
leitura | Identificador, documento, versão do motor, versão da base normativa, estado, páginas lidas, páginas com falha, iniciada em, concluída em. | Pertence a um documento. | Uma leitura por disparo, e o reprocessamento cria nova leitura e nunca sobrescreve a anterior.
achado | Identificador, leitura, tipo em lista fechada, âncora de página, trecho de origem, estado, pendência. | Pertence a uma leitura. | Achado sem âncora não pode ser gravado. É a regra que impede relatório sem prova.
pendencia | Identificador, caso, achado, tipo em lista fechada, texto, ação esperada, situação, prazo. | Pertence a um caso. | Pendência fechada preserva o histórico e não é apagada.
entrega | Identificador, caso, versão normativa, versão do motor, nível, gerada em, páginas, arquivo. | Pertence a um caso. | A entrega grava as duas versões, do motor e da base, para ser reproduzível.
### Tabela 11
Lista | Valores | Uso
Tipo de documento | cnis, ppp, carta de concessao, comprovante, outro | Define o motor de extração aplicado.
Estado de página | legivel, ilegivel, ausente, duplicada | Governa a pendência de página.
Tipo de achado | vinculo, periodo, remuneracao, agente_nocivo, enquadramento, divergencia_documental | Define o bloco do relatório.
Estado de achado | comprovado, divergente, ausente | É o que o relatório afirma sobre cada item.
Tipo de pendência | documento_faltante, pagina_ilegivel, divergencia, conferencia_humana | Define a ação oferecida ao titular.
Situação de pendência | aberta, em_andamento, resolvida, dispensada | Dispensada exige motivo escrito.
### Tabela 12
Elemento | Definição | Motivo
Página | Número da página no documento original. | Sem número, o titular não consegue conferir.
Trecho | Texto literal extraído, com até 200 caracteres. | É o que aparece citado no relatório.
Posição | Coordenada do trecho na página. | Permite destacar no visualizador.
Confiança | Valor entre zero e um. | Achado de baixa confiança vira conferência humana.
Obrigatoriedade | Todo achado tem âncora, sem exceção. | Achado sem âncora não entra na entrega.
### Tabela 13
Código | Regra | Entrada | Saída
CF-01 | Tempo total de contribuição | Períodos do CNIS sem sobreposição. | Total em anos, meses e dias, com a memória de cálculo.
CF-02 | Carência | Competências com recolhimento. | Total de competências, com a lista das que faltam.
CF-03 | Qualidade de segurado | Último vínculo e período de graça. | Situação em texto, sem prognóstico.
CF-04 | Vínculo sem data de fim | Vínculos abertos. | Divergência com pedido de comprovação.
CF-05 | Período concomitante | Competências sobrepostas. | Divergência com memória de cálculo.
CF-06 | Remuneração ausente | Competências sem valor. | Pendência de documento.
CF-07 | Tempo especial | PPP com agente nocivo e EPC. | Enquadramento declarado, com a ressalva de que não conclui o direito.
CF-08 | Divergência entre CNIS e PPP | Períodos e empregadores. | Divergência com as duas origens citadas.
### Tabela 14
Proibição | Motivo
Calcular valor de benefício | Valor depende de decisão do órgão e não é conferência de documento.
Afirmar direito | O produto orienta e não conclui.
Atribuir percentual de chance | Percentual não é conferível.
Estimar tempo que falta sem declarar a regra | Estimativa sem regra é opinião disfarçada.
Arredondar tempo a favor | Arredondamento esconde divergência.
### Tabela 15
Bloco | Conteúdo | Fonte
Resumo | Documento, período e data da leitura. | Metadados do documento e da leitura.
Achados comprovados | Lista com estado, página e trecho. | Entidade achado com âncora.
Divergências | Lista com as duas origens citadas. | Regras CF-04, CF-05 e CF-08.
Pendências abertas | Lista com a ação esperada em cada uma. | Entidade pendência.
Carimbo | Versão do motor, versão da base normativa e data de geração. | Entidade entrega.
Aviso de escopo | Texto fixo antes de qualquer bloco. | Texto do banco de textos.
### Tabela 16
Ponto | Regra | Motivo
Criação | Só o escritório abre, a partir de um caso com cliente pessoa jurídica, e o espaço nasce vinculado ao espaço do escritório como gestor. | Espaço de empresa comum é da própria empresa e não tem gestor.
Plano | O plano fica no espaço do escritório, como assentos e consumo do escritório. | O cliente gerido não contrata plano enquanto for gerido.
Fatura | A fatura é emitida no espaço do escritório, e o consumo do espaço gerido aparece identificado por cliente. | Uma cobrança, um responsável.
Assentos | O espaço gerido consome assento do plano do escritório. | Evita assento gratuito por criação de espaço.
Papéis do escritório | Administrador e responsável técnico do escritório atuam no espaço gerido com os mesmos poderes. | O escritório administra o que abriu.
Papel do cliente | O cliente pessoa jurídica entra como leitor de escopo de espaço, e vê apenas os casos e entregas da própria empresa. | Não vê a carteira do escritório nem outros clientes.
Dados | O dado do espaço gerido é gravado com o espaço de origem e com o gestor. | Permite separar e permite transferir depois.
Encerramento | O escritório encerra o espaço gerido, e o cliente recebe a exportação dos próprios dados. | A saída não pode reter dado do cliente.
### Tabela 17
Código | Método e rota | O que faz | Papel | Regra
E-01 | POST /espacos/:id/clientes-pj | Abre o espaço de pessoa jurídica gerido. | Administrador | Exige caso com cliente pessoa jurídica, CNPJ válido e assento disponível. Idempotente por CNPJ e por espaço gestor.
E-02 | GET /espacos/:id/clientes-pj | Lista os espaços geridos pelo escritório, com situação e consumo. | Administrador e financeiro | Vinte por vez, com contagem do restante.
E-03 | PATCH /espacos/pj/:id/vinculo | Altera o papel de uma pessoa no espaço gerido. | Administrador do escritório | Não remove o último administrador do escritório, e não concede papel acima do próprio.
E-04 | POST /espacos/pj/:id/transferencia-titularidade | Transfere a titularidade do espaço gerido para o cliente. | Administrador do escritório | Exige plano próprio contratado pelo cliente, preserva todo o histórico e encerra o vínculo de gestão.
### Tabela 18
Elemento | No desktop | No aplicativo
Largura | Coluna fluida de até 1.200 pontos. | Moldura fixa de 390 pontos, centralizada.
Navegação | Linha de abas no topo, com sublinhado. | Barra inferior com quatro itens e marcador do ativo no topo do ícone.
Espaço de trabalho | Seletor no cabeçalho, em lista. | Seletor no cabeçalho, abrindo folha inferior.
Tabelas | Tabela de cinco colunas. | Lista de duas linhas por item, com o prazo à direita.
Conta e Planos | Abas com conteúdo em duas colunas. | Telas empilhadas, uma coluna.
Busca | Campo no topo, sempre visível. | Ícone que abre campo sobre a lista.
Densidade | Doze linhas visíveis. | Oito itens por vez, com contagem do restante.
### Tabela 19
Regra | Enunciado | Motivo
Alternância | Um controle no cabeçalho alterna entre desktop e aplicativo, e a escolha é lembrada no dispositivo. | Testar a versão pequena é rotina de revisão.
Sem rolagem horizontal | Em modo aplicativo nenhuma tela rola na horizontal. | Regra de densidade vale nas duas superfícies.
Alvo de toque | Nenhum alvo menor que 44 pontos no modo aplicativo. | O público profissional usa o celular em pé.
Fonte | Nenhuma fonte reduzida no modo aplicativo. | Reduzir para caber quebra a regra de densidade.
Sem menu lateral | A navegação continua sendo por abas, agora na barra inferior. | Menu lateral não existe em nenhuma superfície.
### Tabela 20
Tela | Quem usa | O que mostra | Ação primária
Emissão | Profissional, no detalhe do caso. | Nome do cliente, caso, canal de envio e validade de sete dias. | Gerar convite
Aceite | Cliente convidado, pelo link. | Escritório, número do caso e o que será enviado, revelados só depois de validar o token. | Aceitar convite
Envio | Cliente, já aceito. | Campo de foto ou arquivo, com limite de cinco arquivos, vinte páginas e vinte megabytes. | Enviar documento
### Tabela 21
Regra | Enunciado | Motivo
Escopo | O token carrega espaço, caso e a ação de enviar documento. | Nenhuma outra rota responde ao token.
Uso único | Vale para um aceite e um envio. | Segundo uso recusado.
Revelação tardia | Nome do escritório e número do caso só aparecem após validar o token. | Token inválido não revela nada.
Sem carteira | O convite abre o caso, nunca a área de trabalho. | Encerramento. Após o envio, o acesso se encerra.
Revogação | O profissional revoga a qualquer momento, com efeito imediato. | Acesso de cliente precisa de saída rápida.
### Tabela 22
Código | Divergência | O que significa
DV-01 | Evento declarado sem folha | Existe declaração e falta folha na competência.
DV-02 | Folha sem evento declarado | Existe folha e falta declaração.
DV-03 | Base de cálculo divergente | Valor declarado difere da soma da folha.
DV-04 | Retenção não recolhida | Retenção apurada e sem guia paga.
DV-05 | Período sem guia | Competência sem documento de arrecadação.
DV-06 | Competência duplicada | Duas declarações para a mesma competência.
DV-07 | Alíquota incorreta | Alíquota aplicada difere da vigente na competência.
### Tabela 23
Código | Método e rota | O que devolve | Papel | Regra
D-01 | GET /espacos/:id/divergencias | Divergências do espaço, agrupadas por empresa e competência. | Leitor interno, assistente ou superior | Doze linhas na primeira dobra, com contagem do restante. Prazo em texto, nunca data absoluta. Filtro por tipo e por competência.
### Tabela 24
Empresa | Competência | Divergência | Prazo | Valor
Alfa Comércio LTDA | 01/2026 | Evento declarado sem folha | Hoje | Vazio
Alfa Comércio LTDA | 02/2026 | Base de cálculo divergente | 3 dias | 4.218,55
Beta Serviços ME | 12/2025 | Retenção não recolhida | Vencido | 1.907,20
Beta Serviços ME | 01/2026 | Folha sem evento declarado | Hoje | Vazio
Gama Indústria SA | 11/2025 | Período sem guia | Vencido | 9.442,10
Gama Indústria SA | 01/2026 | Alíquota incorreta | 7 dias | 2.315,80
Delta Logística LTDA | 12/2025 | Competência duplicada | 7 dias | Vazio
Delta Logística LTDA | 02/2026 | Base de cálculo divergente | 7 dias | 6.780,00
Épsilon Comércio ME | 01/2026 | Evento declarado sem folha | 12 dias | Vazio
Zeta Alimentos SA | 11/2025 | Retenção não recolhida | 12 dias | 3.560,75
Zeta Alimentos SA | 12/2025 | Período sem guia | 20 dias | 5.120,00
Éta Serviços LTDA | 02/2026 | Folha sem evento declarado | 20 dias | Vazio
### Tabela 25
Código | Aviso | Canal | Quando dispara | Texto
AC-01 | Documento recebido | Aplicativo | No envio concluído. | Recebemos o seu documento. A leitura começa em instantes.
AC-02 | Leitura concluída | Aplicativo e e-mail | Quando a leitura termina. | A leitura do seu documento terminou. Veja o que foi comprovado.
AC-03 | Pendência aberta | Aplicativo e e-mail | Quando uma pendência é criada. | Falta um documento no seu caso. Veja o que enviar.
AC-04 | Prazo próximo | Aplicativo e WhatsApp | Três dias antes do prazo do caso. | O prazo do seu caso vence em 3 dias.
AC-05 | Entrega pronta | Aplicativo e e-mail | Quando a entrega é gerada. | Seu relatório está pronto para baixar.
AC-06 | Renovação da assinatura | Aplicativo e e-mail | Cinco dias antes da renovação. | Sua assinatura renova em 5 dias. Você pode cancelar até a data.
AC-07 | Falha ou estorno | Aplicativo e e-mail | Quando a leitura falha ou o estorno é concluído. | Não conseguimos ler o seu documento. O valor será devolvido.
### Tabela 26
Regra | Enunciado | Motivo
Valor declarado | O valor mensal aparece antes da ativação e na tela de conta. | Assinatura sem valor visível é o defeito que gera reclamação.
Cancelamento em um toque | Cancelar não exige contato com suporte e vale a partir do ciclo seguinte. | O período pago pertence ao titular.
Pausa | Pausar suspende a cobrança e preserva o caso. | Quem espera documento não precisa cancelar.
Aviso de renovação | Todo ciclo avisa cinco dias antes, com ação de cancelar na própria mensagem. | Aviso de renovação sem ação de cancelar é armadilha.
Silêncio | Caso encerrado e assinatura cancelada não recebem aviso. | Aviso de caso morto é ruído.
Janela | Nenhum aviso entre vinte e uma horas e oito horas. | Aviso noturno queima o canal.
Repetição | O mesmo aviso não dispara duas vezes no mesmo dia para o mesmo caso. | Repetição treina a ignorar aviso.
### Tabela 27
Achado | Correção | Efeito
Botão nomeava plano fixo sem seleção declarada | O cartão passa a ser selecionável, com borda de destaque e marca de seleção, e o botão lê o plano escolhido. | O botão nunca nomeia plano que não esteja selecionado.
Etiqueta Mais escolhido em planos diferentes no celular e no desktop | A etiqueta passa a apontar o mesmo plano nas duas superfícies, o Pro. | A recomendação é consistente.
Promessa de desconto anual sem controle de periodicidade | Entra o controle Mensal e Anual, que recalcula casos, crédito adicional e valor. | A promessa passa a ser executada.
Barra inferior sem item ativo no celular | O item Conta passa a ser o ativo na tela de plano. | A navegação informa onde a pessoa está.
Sem estado de carregamento e de falha | Entram três estados: carregando, lista carregada e falha com identificador. | A tela nunca fica em branco sem explicação.
Sem regra de troca de plano no meio do ciclo | Entra uma linha única, repetida nas duas superfícies, com a regra de proporcionalidade. | A pessoa sabe o que acontece antes de clicar.
Sem caminho de volta no celular | Entra a seta de retorno no cabeçalho, para Conta. | Ninguém fica preso na tela.
### Tabela 28
Plano | Casos no mensal | Casos no anual
Escritório | 5 | 0,75 de caso em crédito, exibido como 5 casos completos mais crédito equivalente a 75 por cento de um caso.
Pro | 10 | 1,5 de caso em crédito, exibido como 11 casos completos mais crédito equivalente a 50 por cento de um caso.
Multi | 20 | 3 casos em crédito, exibido como 23 casos completos.
Regra de exibição: o número inteiro de casos completos vem primeiro, e o excedente aparece na linha seguinte como crédito adicional. Fração de caso nunca aparece em tela, em fatura ou em contrato, porque caso completo é unidade indivisível. | Regra de exibição: o número inteiro de casos completos vem primeiro, e o excedente aparece na linha seguinte como crédito adicional. Fração de caso nunca aparece em tela, em fatura ou em contrato, porque caso completo é unidade indivisível. | Regra de exibição: o número inteiro de casos completos vem primeiro, e o excedente aparece na linha seguinte como crédito adicional. Fração de caso nunca aparece em tela, em fatura ou em contrato, porque caso completo é unidade indivisível.
### Tabela 29
Código | Regra | Enunciado
AR-01 | Unidade do benefício | O acréscimo de quinze por cento é calculado e concedido em crédito, nunca em fração de caso completo.
AR-02 | Direção do arredondamento | Quando o cálculo não resultar em crédito inteiro, arredonda-se para cima, na menor unidade de crédito, sempre em favor do cliente.
AR-03 | Excedente que não fecha caso | O crédito que não completa um caso permanece no saldo do espaço e acumula entre ciclos enquanto a assinatura estiver ativa.
AR-04 | Teto de acúmulo | O saldo acumulado nunca ultrapassa o crédito de um ciclo completo. Acima do teto, o excedente não é creditado no ciclo seguinte e a tela informa o limite.
AR-05 | Exibição na tela | A tela mostra sempre quatro linhas nesta ordem: casos completos, crédito adicional, preço por mês e total anual. Fração de caso é proibida em qualquer uma das quatro.
AR-06 | Consumidor | O plano do consumidor não tem crédito em nenhuma tela, por decisão registrada. O benefício anual do consumidor é desconto de quinze por cento sobre o valor anual, expresso em reais e centavos, que não exige arredondamento de unidade.
AR-07 | Mudança de plano no ciclo | O crédito adicional é proporcional aos dias restantes do ciclo e arredondado para cima, na menor unidade de crédito.