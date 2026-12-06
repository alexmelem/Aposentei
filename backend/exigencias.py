"""Documento exigido por serviço: depois do pagamento (consumidor) ou do consumo de crédito (escritório, contábil e
empresa), a página do serviço mostra o que precisa ser enviado. Os tipos usam os mesmos códigos de Meus documentos."""

D = {
    "cnis": ("CNIS (extrato do INSS)", "PDF baixado do Meu INSS ou foto nítida de todas as páginas"),
    "ppp": ("PPP (da empresa)", "PDF ou foto de todas as páginas, com assinatura"),
    "ctps": ("Carteira de Trabalho", "Foto das páginas de contrato ou PDF da carteira digital"),
    "carta_inss": ("Carta do INSS (concessão ou negativa)", "PDF do Meu INSS ou foto da carta inteira"),
    "extrato_pagamento": ("Extrato de pagamento do benefício", "PDF do Meu INSS (extrato de pagamento)"),
    "laudo": ("Laudo médico", "Foto ou PDF com CID, data, assinatura e CRM"),
    "exame": ("Exames", "Foto ou PDF dos exames mais recentes"),
    "atestado": ("Atestado médico", "Foto ou PDF"),
    "folha": ("Folha de pagamento", "Arquivo da folha do período (PDF ou planilha)"),
    "esocial": ("Eventos declarados no eSocial", "Relatório dos eventos do período"),
    "guias": ("Guias de recolhimento", "PDF das guias pagas do período"),
    "auto_infracao": ("Auto de infração", "PDF ou foto do auto completo"),
    "ltcat": ("Laudos ambientais (LTCAT/PGR)", "PDF do laudo vigente no período"),
    "lista_funcoes": ("Lista de funções e setores", "Planilha com função, setor e quantidade de pessoas"),
    "informe_rendimentos": ("Informe de rendimentos", "PDF do Meu INSS ou da fonte pagadora, um por ano"),
    "declaracao_ir": ("Declarações do Imposto de Renda", "PDF da declaração e do recibo de cada ano"),
    "contracheques": ("Contracheques de cada emprego", "PDF ou foto de cada mês, de todos os empregos"),
}
_O, _F = True, False
MAPA = {
    "relatorio-caso": [("cnis", _O), ("ctps", _F)],
    "relatorio-caso-especial": [("cnis", _O), ("ppp", _O), ("ctps", _F)],
    "revisao-beneficio": [("carta_inss", _O), ("cnis", _O), ("extrato_pagamento", _F), ("ppp", _F)],
    "pagamento-nao-recebido": [("extrato_pagamento", _O), ("carta_inss", _O)],
    "simulacao-beneficio": [("cnis", _O), ("ppp", _F)],
    "recurso-negativa": [("carta_inss", _O), ("cnis", _O), ("laudo", _F)],
    "preparacao-pericia": [("laudo", _O), ("exame", _F), ("atestado", _F)],
    "leitura-cnis": [("cnis", _O)],
    "leitura-cnis-ppp": [("cnis", _O), ("ppp", _O)],
    "correcao-vinculos": [("cnis", _O), ("ctps", _O)],
    "simulacao-aposentadoria": [("cnis", _O), ("ppp", _F)],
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
    "mapa-tecnico-tempo-especial": [("ltcat", _O), ("ppp", _O)],
    "isencao-ir-doenca-grave": [("laudo", _O), ("informe_rendimentos", _O), ("declaracao_ir", _F)],
    "restituicao-teto": [("contracheques", _O), ("guias", _F), ("cnis", _F)],
    "guia-contribuicao-atraso": [("cnis", _F), ("guias", _F)],
    "planejamento-empresario": [("cnis", _O)],
    "requerimento-beneficio-trabalhador": [("cnis", _O), ("ctps", _F)],
    "revisao-beneficio-trabalhador": [("carta_inss", _O), ("cnis", _O)],
    "recurso-indeferimento-trabalhador": [("carta_inss", _O), ("cnis", _O)],
    "simulacao-aposentadoria-trabalhador": [("cnis", _O), ("ppp", _F)],
    "preparacao-pericia-trabalhador": [("laudo", _O), ("exame", _F)],
}


def exigencias(slug: str, enviados: set | None = None) -> list:
    """Lista fechada por serviço; serviço sem exigência (diagnóstico, acompanhamento) devolve lista vazia."""
    enviados = enviados or set()
    return [{"kind": k, "label": D[k][0], "formato": D[k][1], "obrigatorio": o, "enviado": k in enviados} for k, o in MAPA.get(slug, [])]


def pronto(lista: list) -> bool:
    return all(x["enviado"] for x in lista if x["obrigatorio"])
