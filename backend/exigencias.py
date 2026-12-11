"""Documento exigido por serviço: depois do pagamento (consumidor) ou do consumo de crédito (escritório, contábil e
empresa), a página do serviço mostra o que precisa ser enviado. Os tipos usam os mesmos códigos de Meus documentos."""

D = {
    "cnis": ("CNIS com remunerações (extrato do INSS)", "PDF do Meu INSS: Extrato de contribuição > Relações Previdenciárias e Remunerações"),
    "ppp": ("PPP (formulário da empresa sobre os riscos do trabalho)", "PDF ou foto de todas as páginas, com assinatura"),
    "ctps": ("Carteira de Trabalho", "Foto das páginas de contrato (modelo de papel) ou PDF exportado do app Carteira de Trabalho Digital"),
    "carta_inss": ("Carta do INSS (concessão ou negativa)", "PDF do Meu INSS ou foto da carta inteira"),
    "extrato_pagamento": ("Extrato de pagamento do benefício", "PDF do Meu INSS (extrato de pagamento)"),
    "laudo": ("Laudo médico", "Foto ou PDF com CID, data, assinatura e CRM"),
    "exame": ("Exames", "Foto ou PDF dos exames mais recentes"),
    "atestado": ("Atestado médico", "Foto ou PDF"),
    "folha": ("Folha de pagamento", "Arquivo da folha do período (PDF ou planilha)"),
    "esocial": ("Informações da folha enviadas ao eSocial", "Relatório dos eventos do período"),
    "guias": ("Guias de recolhimento", "PDF das guias pagas do período"),
    "auto_infracao": ("Auto de infração", "PDF ou foto do auto completo"),
    "ltcat": ("LTCAT (laudo das condições do ambiente de trabalho)", "PDF do laudo da empresa vigente no período; peça ao RH junto com o PPP"),
    "lista_funcoes": ("Lista de funções e setores", "Planilha com função, setor e quantidade de pessoas"),
    "informe_rendimentos": ("Informe de rendimentos", "PDF do Meu INSS ou da fonte pagadora, um por ano"),
    "declaracao_ir": ("Declarações do Imposto de Renda", "PDF da declaração e do recibo de cada ano"),
    "contracheques": ("Contracheques de cada emprego", "PDF ou foto de cada mês, de todos os empregos"),
    "nf": ("Notas fiscais emitidas", "XML ou PDF das notas do mês (ou do período a conferir)"),
    "pgdas": ("Extrato do Simples (PGDAS-D ou DAS)", "PDF do extrato do Simples do último mês, com o RBT12"),
    "cartao_cnpj": ("Cartão CNPJ", "PDF do comprovante de inscrição (Receita Federal)"),
    "dtc": ("DTC e DTS, se trabalhou em prefeitura ou órgão público", "PDF ou foto das declarações assinadas pelo RH do órgão"),
    "ctc": ("CTC do regime próprio, se foi servidor concursado", "PDF da certidão emitida pelo instituto de previdência"),
}
_O, _F = True, False
MAPA = {
    "relatorio-caso": [("cnis", _O), ("ctps", _O), ("dtc", _F), ("ctc", _F)],
    "relatorio-caso-especial": [("cnis", _O), ("ppp", _O), ("ctps", _O), ("ltcat", _F)],
    "revisao-beneficio": [("carta_inss", _O), ("cnis", _O), ("extrato_pagamento", _F), ("ppp", _F)],
    "pagamento-nao-recebido": [("extrato_pagamento", _O), ("carta_inss", _O)],
    "simulacao-beneficio": [("cnis", _O), ("ctps", _O), ("ppp", _F), ("ltcat", _F), ("dtc", _F), ("ctc", _F)],
    "recurso-negativa": [("carta_inss", _O), ("cnis", _O), ("laudo", _F)],
    "preparacao-pericia": [("laudo", _O), ("exame", _F), ("atestado", _F)],
    "leitura-cnis": [("cnis", _O), ("ctps", _O)],
    "leitura-cnis-ppp": [("cnis", _O), ("ppp", _O), ("ctps", _O), ("ltcat", _F)],
    "correcao-vinculos": [("cnis", _O), ("ctps", _O), ("dtc", _F), ("ctc", _F)],
    "simulacao-aposentadoria": [("cnis", _O), ("ctps", _O), ("ppp", _F), ("ltcat", _F), ("dtc", _F), ("ctc", _F)],
    "recurso-indeferimento": [("carta_inss", _O), ("cnis", _O)],
    "peca-judicial-recurso": [("carta_inss", _O), ("cnis", _O)],
    "acao-justica": [("carta_inss", _O), ("cnis", _O), ("ppp", _F)],
    "conferencia-carta": [("carta_inss", _O)],
    "conferencia-pagamento": [("extrato_pagamento", _O), ("carta_inss", _O)],
    "requerimento-pagamento": [("extrato_pagamento", _O)],
    "analise-revisao": [("carta_inss", _O), ("cnis", _O), ("ppp", _F)],
    "peticao-revisao": [("carta_inss", _O), ("cnis", _O)],
    "auditoria-exposicao": [("ltcat", _O), ("lista_funcoes", _O), ("ppp", _F)],
    "mapa-auto-infracao": [("auto_infracao", _O)],
    "guia-orientacao-defesa": [("auto_infracao", _O)],
    "guia-defesa-administrativa": [("auto_infracao", _O)],
    "tese-defensiva-auto": [("auto_infracao", _O)],
    "conferencia-evento-folha": [("folha", _O), ("esocial", _O)],
    "conferencia-retencao": [("folha", _O), ("guias", _O)],
    "simulacao-desoneracao": [("folha", _O)],
    "conferencia-compensacao": [("guias", _O), ("esocial", _O)],
    "diagnostico-passivo": [("folha", _O), ("guias", _O), ("ltcat", _F)],
    "mapa-envelhecimento": [("lista_funcoes", _O), ("ltcat", _F)],
    "mapa-tecnico-tempo-especial": [("cnis", _O), ("ppp", _O), ("ctps", _O), ("ltcat", _F)],
    "isencao-ir-doenca-grave": [("laudo", _O), ("informe_rendimentos", _O), ("declaracao_ir", _F)],
    "restituicao-teto": [("contracheques", _O), ("guias", _F), ("cnis", _F)],
    "guia-contribuicao-atraso": [("cnis", _F), ("guias", _F)],
    "planejamento-empresario": [("cnis", _O), ("ctps", _F), ("dtc", _F), ("ctc", _F)],
    "conferencia-enquadramento": [("nf", _O), ("pgdas", _O), ("cartao_cnpj", _F)],
    "requerimento-beneficio-trabalhador": [("cnis", _O), ("ctps", _F), ("dtc", _F), ("ctc", _F)],
    "revisao-beneficio-trabalhador": [("carta_inss", _O), ("cnis", _O)],
    "recurso-indeferimento-trabalhador": [("carta_inss", _O), ("cnis", _O)],
    "simulacao-aposentadoria-trabalhador": [("cnis", _O), ("ctps", _O), ("ppp", _F), ("ltcat", _F), ("dtc", _F), ("ctc", _F)],
    "preparacao-pericia-trabalhador": [("laudo", _O), ("exame", _F)],
}


# Documento essencial: é o próprio objeto do serviço (sem ele não há o que ler ou conferir). Os demais "obrigatórios" não travam:
# o cliente pode seguir sem eles, aceitando que o resultado fica menos preciso e que vai precisar comprovar depois.
ESSENCIAL = {
    "relatorio-caso": {"cnis"}, "relatorio-caso-especial": {"cnis"}, "leitura-cnis": {"cnis"}, "leitura-cnis-ppp": {"cnis"},
    "revisao-beneficio": {"carta_inss"}, "analise-revisao": {"carta_inss"}, "peticao-revisao": {"carta_inss"}, "revisao-beneficio-trabalhador": {"carta_inss"},
    "recurso-negativa": {"carta_inss"}, "recurso-indeferimento": {"carta_inss"}, "peca-judicial-recurso": {"carta_inss"}, "recurso-indeferimento-trabalhador": {"carta_inss"},
    "acao-justica": {"carta_inss"}, "conferencia-carta": {"carta_inss"},
    "pagamento-nao-recebido": {"extrato_pagamento"}, "conferencia-pagamento": {"extrato_pagamento"}, "requerimento-pagamento": {"extrato_pagamento"},
    "correcao-vinculos": {"ctps"}, "preparacao-pericia": {"laudo"}, "preparacao-pericia-trabalhador": {"laudo"}, "isencao-ir-doenca-grave": {"laudo"},
    "auditoria-exposicao": {"ltcat"}, "mapa-tecnico-tempo-especial": {"ppp"}, "mapa-envelhecimento": {"lista_funcoes"},
    "mapa-auto-infracao": {"auto_infracao"}, "guia-orientacao-defesa": {"auto_infracao"}, "guia-defesa-administrativa": {"auto_infracao"}, "tese-defensiva-auto": {"auto_infracao"},
    "conferencia-evento-folha": {"folha"}, "conferencia-retencao": {"folha"}, "simulacao-desoneracao": {"folha"}, "diagnostico-passivo": {"folha"},
    "conferencia-compensacao": {"guias"}, "restituicao-teto": {"contracheques"}, "conferencia-enquadramento": {"nf"},
}
AVISO_SEM_DOC = ("Sem esses documentos o resultado pode ficar diferente do real (distorcido), e o que não foi conferido vai precisar ser comprovado depois, "
                 "no Meu INSS, na Receita ou na Justiça. Você pode enviar a qualquer momento nesta mesma tela para refazer o resultado.")


def exigencias(slug: str, enviados: set | None = None) -> list:
    """Lista fechada por serviço; serviço sem exigência (diagnóstico, acompanhamento) devolve lista vazia."""
    enviados, ess = enviados or set(), ESSENCIAL.get(slug, set())
    return [{"kind": k, "label": D[k][0], "formato": D[k][1], "obrigatorio": o, "essencial": k in ess, "enviado": k in enviados} for k, o in MAPA.get(slug, [])]


def pronto(lista: list, aceite: bool = False) -> bool:
    """Só o documento essencial trava. Os outros obrigatórios travam até o cliente aceitar seguir sem eles."""
    return all(x["enviado"] for x in lista if x["essencial"]) and (aceite or all(x["enviado"] for x in lista if x["obrigatorio"]))
