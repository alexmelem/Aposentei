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


# Teto do salário de contribuição desde o Plano Real (início da vigência -> valor), pelas portarias anuais do MPS.
# Os anos que estão na base de normas (série teto_contribuicao) prevalecem sobre esta tabela.
TETO_HIST = [((1994, 7), 582.86), ((1995, 5), 832.66), ((1996, 5), 957.56), ((1997, 6), 1031.87), ((1998, 6), 1081.50), ((1998, 12), 1200.00),
             ((1999, 6), 1255.32), ((2000, 6), 1328.25), ((2001, 6), 1430.00), ((2002, 6), 1561.56), ((2003, 6), 1869.34), ((2004, 1), 2400.00),
             ((2004, 5), 2508.72), ((2005, 5), 2668.15), ((2006, 4), 2801.56), ((2006, 8), 2801.82), ((2007, 4), 2894.28), ((2008, 3), 3038.99),
             ((2009, 2), 3218.90), ((2010, 1), 3416.54), ((2010, 6), 3467.40), ((2011, 1), 3689.66), ((2012, 1), 3916.20), ((2013, 1), 4159.00),
             ((2014, 1), 4390.24), ((2015, 1), 4663.75), ((2016, 1), 5189.82), ((2017, 1), 5531.31), ((2018, 1), 5645.80), ((2019, 1), 5839.45),
             ((2020, 1), 6101.06), ((2020, 2), 6106.06), ((2021, 1), 6433.57), ((2022, 1), 7087.22), ((2023, 1), 7507.49), ((2024, 1), 7786.02), ((2025, 1), 8157.41), ((2026, 1), 8475.55)]


def teto(k: tuple, base: list | None = None) -> float | None:
    """Teto vigente na competência k; base = [((ano, mes), valor)] da base de normas, que prevalece."""
    d = dict(TETO_HIST)
    d.update(dict(base or []))  # a base de normas prevalece no mesmo mês
    v = None
    for ini, val in sorted(d.items()):
        if ini <= k:
            v = val
    return v


def media_corrigida(rem: list, inpc: dict, hoje: date, tetos: list | None = None) -> dict:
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
    vals, nom, limitados = [], [], 0
    for r in rem:
        c = r.get("competencia") or ""
        if len(c) != 7:
            continue
        k = (int(c[3:]), int(c[:2]))
        if k < (1994, 7) or float(r.get("valor") or 0) <= 0:
            continue
        t = teto(k, tetos)
        v = float(r["valor"])
        if t and v > t:  # o INSS não considera o que passou do teto da época
            v, limitados = t, limitados + 1
        vals.append(v * fator.get(k, 1.0))
        nom.append(v)
    m80 = sorted(vals, reverse=True)[:max(1, int(len(vals) * 0.8))] if vals else []  # regra antiga (direito adquirido): 80% maiores salários (Lei 9.876/99)
    return {"media_centavos": int(round(sum(vals) / len(vals) * 100)) if vals else None, "competencias": len(vals), "limitados_ao_teto": limitados,
            "media_80_centavos": int(round(sum(m80) / len(m80) * 100)) if m80 else None,
            "media_nominal_centavos": int(round(sum(nom) / len(nom) * 100)) if nom else None,
            "corrigido_ate": f"{ult[1]:02d}/{ult[0]}", "sem_indice": False}
