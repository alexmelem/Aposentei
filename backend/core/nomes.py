"""Nome (gancho — serviço) e descrição de uma linha de cada serviço, por perfil (Correção v3.0, dez/2026).
A descrição responde "o que eu recebo se clicar aqui". Slug nunca muda; só o texto da tela."""
from __future__ import annotations

_FISCAIS = {
    "emissao-nfse": ("Emissão de NFS-e — nota do serviço prestado", "Emite a nota do serviço com os dados do tomador já cadastrados."),
    "consulta-receita": ("Consulta Receita — situação fiscal do CNPJ", "Mostra a situação fiscal do CNPJ antes de emitir ou contratar."),
    "integra-contador": ("Integra Contador — consulta e transmissão de obrigações", "Consulta o que a Receita já tem e evita redigitar."),
    "honorarios": ("Honorários — contrato, êxito e parcelamento", "Define o modelo de honorário e gera o parcelamento."),
    "gestao-caixa": ("Caixa e a receber — controle do mês", "Mostra o que entrou, o que falta receber e o que está atrasado."),
}
# serviços que o app oferece além da lista da v3.0 (mantidos por decisão do dono): mesmo padrão de nome e descrição
_EXTRAS = {
    "mapa-auto-infracao": ("Leitura do auto de infração — o que a fiscalização apontou", "Lê o auto e separa o que é vício formal do que é mérito."),
    "planejamento-empresario": ("Planejamento do sócio — pró-labore e contribuição ideais", "Calcula o pró-labore que gera o melhor benefício sem aumentar o custo."),
    "guia-contribuicao-atraso": ("Contribuições em atraso — guia calculada para não perder tempo", "Calcula o atraso e gera a guia pronta para pagar."),
    "peticao-revisao": ("Petição de revisão — pedido para aumentar o benefício", "Monta o pedido de revisão com a tese e o cálculo do caso."),
    "requerimento-beneficio-cliente": ("Pedido de benefício do cliente — requerimento pronto", "Monta o requerimento do cliente com os documentos certos."),
    "isencao-ir-doenca-grave": ("Isenção de IR por doença grave — pedido e restituição", "Verifica o direito à isenção e pede a devolução do que foi pago."),
    "restituicao-teto": ("Restituição acima do teto — cálculo e pedido", "Calcula o que foi pago acima do teto e prepara o pedido de devolução."),
    "mapa-envelhecimento": ("Mapa de envelhecimento — quem se aposenta e quando", "Mostra quem da equipe se aposenta primeiro e o impacto na folha."),
    "peca-judicial-recurso": ("Peça judicial — a partir do recurso administrativo", "Transforma o recurso em peça judicial com a mesma base fática."),
}

NOMES = {
    "consumidor": {
        "diagnostico-caso": ("Descobrir o meu direito — análise inicial grátis do caso", "Responde se o seu caso tem caminho e o que falta para começar. Não gasta crédito."),
        "relatorio-caso": ("Raio-X do meu CNIS e da carteira — o que conta e o que falta", "Lê o extrato do INSS e a carteira de trabalho e aponta o que já conta, o que está errado e o que falta."),
        "relatorio-caso-especial": ("Raio-X com tempo especial — CNIS, carteira e PPP em um relatório", "Inclui o PPP da empresa e mostra o tempo com risco, que pode antecipar a aposentadoria."),
        "revisao-beneficio": ("Conferir o valor do meu benefício — revisão da carta de concessão", "Compara o valor que o INSS pagou com o que a regra manda pagar."),
        "pagamento-nao-recebido": ("Meu pagamento não caiu — o que aconteceu e como receber", "Verifica o motivo do não pagamento e indica o caminho para receber."),
        "simulacao-beneficio": ("Quando e com quanto me aposento — simulação por todas as regras", "Mostra a data e o valor em cada regra aplicável, lado a lado. Não gasta crédito."),
        "planejamento-empresario": ("Planejar a aposentadoria do sócio — pró-labore e contribuição ideais", "Calcula o pró-labore que gera o melhor benefício sem aumentar o custo."),
        "guia-contribuicao-atraso": ("Pagar contribuições atrasadas — guia calculada para não perder tempo", "Calcula o atraso e gera a guia pronta para pagar."),
        "requerimento-beneficio": ("Pedir o meu benefício ao INSS — requerimento pronto", "Monta o requerimento com os documentos certos para você protocolar."),
        "recurso-negativa": ("Recorrer da negativa do INSS — recurso guiado, pronto para enviar", "Prepara o recurso administrativo com os argumentos do seu caso."),
        "preparacao-pericia": ("Me preparar para a perícia médica — roteiro e documentos certos", "Diz o que levar, o que dizer e o que não dizer na perícia."),
        "bpc-loas": ("BPC/LOAS — benefício assistencial para quem não contribuiu", "Explica o requisito de renda e prepara o pedido."),
        "auxilio-acidente": ("Auxílio-acidente — indenização por sequela de acidente", "Verifica se a sequela dá direito e prepara o pedido."),
        "acompanhamento-caso": ("Acompanhar o meu pedido no INSS — prazos e próximos passos", "Mostra em que pé está o pedido e o que fazer em seguida."),
        "isencao-ir-doenca-grave": ("Parar de pagar IR por doença grave — pedido de isenção e restituição", "Verifica o direito à isenção e pede a devolução do que foi pago."),
        "restituicao-teto": ("Receber de volta o INSS pago acima do teto — cálculo e pedido", "Calcula o que foi pago acima do teto e prepara o pedido de devolução."),
    },
    "escritorio": {
        "diagnostico-caso": ("Triagem do caso — direito, caminho e documentos que faltam", "Diz se o caso tem direito, qual o caminho e o que pedir ao cliente."),
        "leitura-cnis": ("Raio-X do CNIS — leitura e conferência do extrato", "Lê o CNIS e aponta vínculo faltante, divergência e tempo não computado, com página e trecho."),
        "leitura-cnis-ppp": ("Raio-X do CNIS e do PPP — tempo comum e especial conferidos", "Inclui o PPP e separa tempo comum de especial, com a prova de cada período."),
        "conferencia-carta": ("Conferência da carta de concessão — erros de cálculo apontados", "Compara a carta com a regra aplicável e aponta o erro com a norma."),
        "conferencia-pagamento": ("Conferência dos pagamentos — atraso, valor e correção", "Confere o extrato de pagamento e aponta atraso, valor errado e correção devida."),
        "correcao-vinculos": ("Correção de vínculos — o que incluir, corrigir ou excluir do CNIS", "Lista cada correção necessária e o documento que a sustenta."),
        "simulacao-aposentadoria": ("Simulação de aposentadoria — todas as regras, lado a lado", "Compara todas as regras aplicáveis e mostra a melhor data e o melhor valor."),
        "analise-revisao": ("Revisão do benefício — conferência da carta de concessão", "Analisa se a revisão é viável e qual tese sustenta o pedido."),
        "recurso-indeferimento": ("Recurso administrativo — recurso guiado, pronto para enviar", "Monta o recurso com a tese escolhida e os documentos do caso."),
        "peca-judicial-recurso": ("Peça judicial — a partir do recurso administrativo", "Transforma o recurso em peça judicial com a mesma base fática."),
        "acao-justica": ("Petição inicial — com base no CNIS e na carta", "Monta a inicial com a prova documental já organizada."),
        "requerimento-pagamento": ("Meses não pagos — pedido e cálculo do retroativo", "Calcula o retroativo e prepara o pedido dos meses não pagos."),
        "cumprimento-sentenca": ("Cumprimento de sentença — valor atualizado e memória de cálculo", "Lê a sentença e os documentos do processo e calcula o valor atualizado pelo Manual de Cálculos da Justiça Federal e pelo CPC."),
        "preparacao-pericia": ("Preparação do cliente para a perícia — roteiro e documentos", "Entrega o roteiro da perícia e a lista de documentos por doença."),
        "acompanhamento-caso": ("Acompanhamento dos casos — prazos, exigências e andamento", "Reúne prazos, exigências do INSS e andamento em uma tela."),
        "relatorio-pendencias": ("Relatório de pendências — o que falta para o caso andar", "Lista o que está travando cada caso da carteira."),
        "procuracao": ("Procuração e contrato — geração e assinatura", "Gera procuração e contrato de honorários prontos para assinar."),
    },
    "contabil": {
        "conferencia-evento-folha": ("Conferência do eSocial — eventos da folha enviados e divergências", "Confere o que foi enviado ao eSocial e aponta divergência com a folha."),
        "auditoria-exposicao": ("Tempo especial por função — mapa de risco do quadro de pessoal", "Mostra quais funções têm risco e quanto tempo especial cada uma gera."),
        "mapa-tecnico-tempo-especial": ("Mapa de tempo especial — base para PPP e aposentadoria especial", "Monta a base do PPP e o tempo especial por trabalhador."),
        "diagnostico-passivo": ("Passivo previdenciário — contingência oculta da carteira", "Estima a exposição previdenciária escondida na carteira."),
        "conferencia-retencao": ("Retenção de 11 por cento — conferência sobre serviços tomados", "Confere a retenção sobre serviços tomados e aponta o que não foi retido."),
        "simulacao-desoneracao": ("Desoneração da folha — enquadramento e cálculo da contribuição", "Verifica se a empresa pode desonerar e calcula a contribuição."),
        "conferencia-compensacao": ("Compensação previdenciária — cruzamento RPPS e INSS", "Cruza o tempo no RPPS com o INSS e aponta o que compensa."),
        "conferencia-enquadramento": ("Enquadramento tributário — conferência da classificação da empresa", "Confere se o enquadramento declarado é o correto para a atividade."),
        "simulacao-aposentadoria-trabalhador": ("Simulação de aposentadoria do funcionário — todas as regras", "Simula a data e o valor do funcionário em cada regra aplicável."),
        "revisao-beneficio-trabalhador": ("Revisão do benefício do funcionário — o valor pode aumentar?", "Analisa se o benefício do funcionário comporta revisão."),
        "folha-pagamento": ("Folha de pagamento — cadastro, cálculo e documentos", "Calcula a folha e gera os documentos do mês."),
        "tese-defensiva-auto": ("Tese de defesa do auto — a mais forte para o caso", "Escolhe a tese com maior chance e explica por quê."),
        "guia-defesa-administrativa": ("Defesa administrativa do auto — pronta para protocolar", "Monta a defesa com a tese escolhida e a prova."),
        "requerimento-beneficio-trabalhador": ("Pedido de benefício do funcionário — requerimento pronto", "Monta o requerimento do funcionário com os documentos certos."),
        "recurso-indeferimento-trabalhador": ("Recurso da negativa do funcionário — administrativo, pronto", "Prepara o recurso da negativa com os argumentos do caso."),
        "preparacao-pericia-trabalhador": ("Preparação do funcionário para a perícia — roteiro e documentos", "Entrega o roteiro da perícia e a lista de documentos."),
    },
    "empresa": {
        "conferencia-evento-folha": ("Conferência do eSocial — eventos da folha enviados e divergências", "Confere o que foi enviado ao eSocial e aponta divergência com a folha."),
        "auditoria-exposicao": ("Tempo especial por função — mapa de risco do quadro de pessoal", "Mostra quais funções têm risco e quanto tempo especial cada uma gera."),
        "diagnostico-passivo": ("Passivo previdenciário — contingência oculta da folha", "Estima a exposição previdenciária escondida na folha."),
        "conferencia-enquadramento": ("Enquadramento tributário — conferência da classificação da empresa", "Confere se o enquadramento declarado é o correto para a atividade."),
        "folha-pagamento": ("Folha de pagamento — cadastro, cálculo e documentos", "Calcula a folha e gera os documentos do mês."),
        "guia-orientacao-defesa": ("Defesa administrativa do auto — pronta para protocolar", "Monta a defesa com a tese escolhida e a prova."),
    },
}


def texto(perfil: str, slug: str):
    """(nome, descrição) do serviço no perfil, ou None quando o slug não tem texto novo."""
    return NOMES.get(perfil, {}).get(slug) or (perfil != "consumidor" and (_FISCAIS.get(slug) or _EXTRAS.get(slug))) or None
