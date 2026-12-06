"""Correção monetária dos salários de contribuição pelo INPC (IBGE), mês a mês, como o INSS faz no cálculo da média
(Lei 8.213/1991, art. 29-B). A série vem da API oficial do IBGE (SIDRA, tabela 1736, variável 44) e fica no banco."""
from datetime import date

URL = "https://apisidra.ibge.gov.br/values/t/1736/n1/all/v/44/p/all"


def ler_sidra(rows: list) -> dict:
    """{(ano, mes): variação %}"""
    out = {}
    for r in rows[1:]:
        p, v = str(r.get("D3C") or ""), str(r.get("V") or "")
        try:
            out[(int(p[:4]), int(p[4:]))] = float(v)
        except ValueError:
            continue
    return out


def media_corrigida(rem: list, inpc: dict, hoje: date) -> dict:
    """rem: [{"competencia": "MM/AAAA", "valor": float}]. Cada salário é corrigido do mês seguinte à competência até o último INPC
    publicado; média de 100% dos salários desde 07/1994 (EC 103/2019, art. 26)."""
    if not inpc:
        return {"media_centavos": None, "sem_indice": True}
    ult = max(inpc)
    # fator acumulado de trás para frente: f[c] = produto de (1 + inpc) dos meses depois de c até o último publicado
    meses = sorted(k for k in inpc if k >= (1994, 7))
    fator, acc = {}, 1.0
    for k in reversed(meses):
        fator[k] = acc
        acc *= 1 + inpc[k] / 100
    vals = []
    for r in rem:
        c = r.get("competencia") or ""
        if len(c) != 7:
            continue
        k = (int(c[3:]), int(c[:2]))
        if k < (1994, 7) or float(r.get("valor") or 0) <= 0:
            continue
        vals.append(float(r["valor"]) * fator.get(k, 1.0))
    return {"media_centavos": int(round(sum(vals) / len(vals) * 100)) if vals else None, "competencias": len(vals),
            "corrigido_ate": f"{ult[1]:02d}/{ult[0]}", "sem_indice": False}
