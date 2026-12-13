"""Documentos já enviados e analisados: o relatório não pede de novo o mesmo documento. Os enviados ficam na pasta do
cliente e aparecem no relatório como "já na pasta"; os pedidos de confirmação/correção passam a ser documentos diferentes."""
import re

# tipo -> (nome, padrão que reconhece o documento no texto do relatório)
TIPOS = {
    "cnis": ("CNIS (extrato do INSS)", r"\bcnis\b|extrato (previdenci[aá]rio|do inss)"),
    "ctps": ("Carteira de Trabalho", r"\bctps\b|carteira de trabalho|\bcarteira\b"),
    "ppp": ("PPP", r"\bppp\b|perfil profissiogr[aá]fico"),
    "ltcat": ("LTCAT", r"\bltcat\b|laudo t[eé]cnico das condi"),
    "holerite": ("Holerites", r"holerite|contracheque"),
    "carta_inss": ("Carta do INSS", r"carta de concess[aã]o|carta do inss"),
    "guia_inss": ("Guias de pagamento (GPS/carnê)", r"\bgps\b|carn[eê]|guias? de pagamento"),
    "extrato_pagamento": ("Extrato de pagamento do benefício", r"extrato de pagamento|hiscre"),
    "rg": ("Documento de identidade", r"documento (de identidade|com foto)|\brg\b"),
}
# no lugar do documento já enviado, o que serve para confirmar ou corrigir o dado
ALTERNATIVA = {
    "ctps": "termo de rescisão, extrato do FGTS ou ficha de registro do empregado",
    "cnis": "pedido de acerto no Meu INSS com os comprovantes do período",
    "ppp": "LTCAT, laudo ambiental (PPRA/PGR/PCMSO) ou declaração da empresa",
    "ltcat": "laudo ambiental da empresa (PPRA/PGR) ou PPP atualizado",
    "holerite": "relação de salários de contribuição (RSC) emitida pela empresa",
}


def _rx(k):
    return re.compile(TIPOS[k][1], re.I)


def nomes(kinds) -> list:
    return [TIPOS[k][0] for k in TIPOS if k in set(kinds or ())]


def instrucao_ia(kinds) -> str:
    """Texto para os prompts: não pedir de novo o que já foi enviado."""
    n = nomes(kinds)
    if not n:
        return ""
    return ("\n\nDOCUMENTOS JÁ ENVIADOS E ANALISADOS (estão na pasta do cliente): " + ", ".join(n) + ". "
            "Nos pedidos, próximos passos e critérios, NUNCA peça de novo esses documentos. Para confirmar ou corrigir um dado, peça só documentos DIFERENTES "
            "(ex.: termo de rescisão, extrato do FGTS, ficha de registro, relação de salários, LTCAT ou laudo ambiental, se ainda não enviados) ou o acerto no órgão.")


def _troca(txt: str, kinds) -> str | None:
    """Pedido de documento já enviado: troca pela alternativa ou some (None)."""
    for k in kinds:
        if k in TIPOS and _rx(k).search(txt):
            return f"{txt.split(':')[0]}: {ALTERNATIVA[k]}" if k in ALTERNATIVA and ":" in txt else None
    return txt


def ajustar(r: dict, kinds) -> dict:
    """Relatório dos motores: tira os pedidos de documentos já enviados e informa que estão na pasta do cliente."""
    kinds = [k for k in (kinds or ()) if k in TIPOS]
    if not kinds:
        return r
    docs = r.get("documentos") or []
    r["documentos"] = [d for d in docs if d.get("kind") not in kinds]
    r["documentos_enviados"] = nomes(kinds)
    ach = []
    for a in r.get("achados") or []:
        t = str(a.get("texto") or "")
        if t.startswith("Separe:"):
            novo = _troca(t, kinds)
            if novo is None:
                continue
            a = {**a, "texto": novo if novo.endswith(".") else novo + "."}
        ach.append(a)
    ach.append({"nivel": "ok", "texto": "Já estão na pasta do cliente e foram usados nesta análise: " + ", ".join(nomes(kinds)) + ". Não precisa enviar de novo."})
    r["achados"] = ach
    return r


def acoes(lista: list, kinds) -> list:
    """Ações da ficha do cliente: 'Anexar a CTPS' vira o documento diferente que confirma o dado."""
    out = []
    for a in lista or []:
        k = next((k for k in kinds or () if k in TIPOS and a.lower().startswith("anexar") and _rx(k).search(a)), None)
        out.append(a if not k else (f"Anexar {ALTERNATIVA[k]} ({TIPOS[k][0]} já está na pasta do cliente)" if k in ALTERNATIVA else None))
    return list(dict.fromkeys(x for x in out if x))
