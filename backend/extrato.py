"""Pagamento não recebido: confere o extrato de pagamento do benefício (HISCRE) mês a mês. Aponta meses sem pagamento,
pagos a menor, pagos em dobro e descontos que precisam de autorização do beneficiário. Regras determinísticas sobre a
leitura do extrato; a IA só lê o documento."""
import re
import unicodedata
from datetime import date
from statistics import median

# descontos que só podem ser feitos com autorização expressa do beneficiário (Lei 8.213/1991, art. 115, V e VI)
AUTORIZACAO = ("assoc", "sindic", "contrib", "mensalidade", "seguro", "rmc", "rcc", "cartao", "consig", "emprest", "clube", "confeder")
LEGAIS = ("imposto", "irrf", "pensao alimenticia", "consignacao judicial", "complemento negativo", "beneficio pago", "inss")


def _n(t: str) -> str:
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()


def _comp(c: str):
    m = re.fullmatch(r"(\d{1,2})/(\d{4})", (c or "").strip())
    return (int(m[2]), int(m[1])) if m and 1 <= int(m[1]) <= 12 else None


def _brl(v: float) -> str:
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _txt(c) -> str:
    return f"{c[1]:02d}/{c[0]}"


def _v(x) -> float:
    try:
        return round(float(x or 0), 2)
    except (TypeError, ValueError):
        return 0.0


def analisar(meses: list, hoje: date, inicio: str | None = None) -> dict:
    """meses: [{"competencia": "MM/AAAA", "bruto": 0, "liquido": 0, "descontos": [{"rubrica": "", "valor": 0}]}]."""
    por, achados = {}, []
    for m in meses:
        c = _comp(m.get("competencia"))
        if c:
            por.setdefault(c, []).append(m)
    if not por:
        return {"meses_lidos": 0, "achados": [], "inconclusivo": True, "resumo": "Não conseguimos ler os meses do extrato."}
    cs = sorted(por)
    ini = _comp(inicio) or cs[0]
    fim = min(cs[-1], (hoje.year, hoje.month))
    y, mo, faltam = ini[0], ini[1], []
    while (y, mo) <= fim:
        if (y, mo) not in por:
            faltam.append((y, mo))
        y, mo = (y + 1, 1) if mo == 12 else (y, mo + 1)
    for c in faltam:
        achados.append({"tipo": "sem_pagamento", "competencia": _txt(c), "texto": f"Não aparece pagamento em {_txt(c)}.", "valor": None})
    brutos = [_v(por[c][0].get("bruto")) for c in cs if _v(por[c][0].get("bruto")) > 0]
    ref = median(brutos) if brutos else 0
    for c in cs:
        rows = por[c]
        if len(rows) > 1:
            achados.append({"tipo": "em_dobro", "competencia": _txt(c), "texto": f"{_txt(c)} aparece {len(rows)} vezes no extrato: confira se houve pagamento em dobro ou crédito de atrasados.", "valor": None})
        b = _v(rows[0].get("bruto"))
        # reajuste anual: compara com a mediana do mesmo ano para não confundir reajuste com redução
        ano = [_v(por[k][0].get("bruto")) for k in cs if k[0] == c[0] and _v(por[k][0].get("bruto")) > 0]
        base = median(ano) if ano else ref
        if b and base and b < base * 0.9:
            achados.append({"tipo": "a_menor", "competencia": _txt(c), "texto": f"Em {_txt(c)} o valor bruto ({_brl(b)}) ficou mais de 10% abaixo do normal do ano ({_brl(base)}).",
                            "valor": round(base - b, 2)})
        for d in rows[0].get("descontos") or []:
            r = _n(d.get("rubrica"))
            if any(k in r for k in AUTORIZACAO) and not any(k in r for k in LEGAIS):
                achados.append({"tipo": "desconto", "competencia": _txt(c), "texto": f"Desconto “{d.get('rubrica')}” de {_brl(_v(d.get('valor')))} em {_txt(c)}: só pode ser feito com a sua autorização.",
                                "valor": _v(d.get("valor")), "rubrica": d.get("rubrica")})
    descontos = {}
    for a in achados:
        if a["tipo"] == "desconto":
            descontos.setdefault(a["rubrica"], []).append(a)
    resumo_desc = [{"rubrica": k, "meses": len(v), "total": round(sum(x["valor"] for x in v), 2)} for k, v in descontos.items()]
    n = {t: sum(1 for a in achados if a["tipo"] == t) for t in ("sem_pagamento", "a_menor", "em_dobro", "desconto")}
    partes = [f"{n['sem_pagamento']} mês(es) sem pagamento" if n["sem_pagamento"] else "", f"{n['a_menor']} pago(s) a menor" if n["a_menor"] else "",
              f"{n['em_dobro']} repetido(s)" if n["em_dobro"] else "", f"{len(resumo_desc)} desconto(s) para conferir a autorização" if resumo_desc else ""]
    partes = [p for p in partes if p]
    return {"meses_lidos": len(cs), "periodo": f"{_txt(ini)} a {_txt(fim)}", "achados": achados, "descontos": resumo_desc, "contagem": n,
            "inconclusivo": False, "sem_achados": not achados,
            "resumo": ("Encontramos: " + ", ".join(partes) + ".") if partes else "Nenhuma falta, redução ou desconto suspeito no período lido.",
            "como_pedir": ["Desconto sem autorização: no Meu INSS, “Novo pedido” > “Excluir mensalidade de associação” (ou “Bloquear/desbloquear benefício para empréstimo”) e peça a devolução dos valores. Também pode reclamar no 135 ou na Ouvidoria.",
                           "Mês sem pagamento ou pago a menor: no Meu INSS, “Novo pedido” > “Solicitar pagamento não recebido” (ou “Revisão”), anexando o extrato e a carta de concessão.",
                           "Guarde o número do protocolo. Se o INSS não resolver, um advogado pode cobrar os valores na Justiça (Juizado Especial Federal)."]}
