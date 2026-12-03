"""Etapa 5: motor de cálculo determinístico com memória reconstruível.

Juros por faixa da base (sem taxa escrita no código), reajuste no mês de aniversário do início do benefício
e teto aplicado por competência com o excedente registrado. Valores em Decimal; ausência nunca vira zero.
"""
from datetime import date
from decimal import ROUND_HALF_EVEN, Decimal

from normas import Base, Lacuna, comp, comp_add, comps

CENT = Decimal("0.01")


def _q(v: Decimal) -> Decimal:
    return v.quantize(CENT, rounding=ROUND_HALF_EVEN)


def media_com_teto(salarios: list, base: Base) -> dict:
    """salarios: [{"competencia": "AAAA-MM", "valor": "1234.56" | None}]. Teto por competência; excedente na memória."""
    faltam = [s["competencia"] for s in salarios if s.get("valor") in (None, "")]
    if faltam:
        raise Lacuna("salario_de_contribuicao", faltam)  # ausência não é zero
    tetos = {t["competencia"]: t for t in base.valores("teto_contribuicao", [s["competencia"] for s in salarios])}
    linhas, soma = [], Decimal(0)
    for s in salarios:
        v, t = Decimal(str(s["valor"])), tetos[comp(s["competencia"])]
        lim = min(v, t["valor"])
        linhas.append({"competencia": comp(s["competencia"]), "informado": str(v), "teto": str(t["valor"]), "norma_teto": t["norma"],
                       "considerado": str(lim), "excedente": str(v - lim)})
        soma += lim
    media = _q(soma / len(salarios)) if salarios else None
    if media is None:
        raise Lacuna("salario_de_contribuicao", ["nenhuma competência"])
    return {"regra": "media_com_teto_por_competencia", "entradas": {"salarios": salarios}, "linhas": linhas, "soma": str(soma),
            "quantidade": len(salarios), "resultado": str(media), "versao_base": base.versao}


def reajustar(valor: str, inicio: date, ate: date, base: Base) -> dict:
    """Reajuste no mês de aniversário do início (compara mês e ano; o dia não muda nada).
    O índice de cada aniversário vem da série 'reajuste' na competência do aniversário."""
    v, linhas = Decimal(str(valor)), []
    c_ini, c_ate = comp(inicio), comp(ate)
    aniv = comp_add(c_ini, 12)
    while aniv <= c_ate:
        idx = base.valor("reajuste", aniv)
        novo = _q(v * (Decimal(1) + idx["valor"]))
        linhas.append({"competencia": aniv, "indice": str(idx["valor"]), "norma": idx["norma"], "antes": str(v), "depois": str(novo)})
        v = novo
        aniv = comp_add(aniv, 12)
    serie, atual, k = [], Decimal(str(valor)), 0
    for c in comps(c_ini, c_ate):
        if k < len(linhas) and linhas[k]["competencia"] == c:
            atual = Decimal(linhas[k]["depois"])
            k += 1
        serie.append({"competencia": c, "valor": str(atual)})
    return {"regra": "reajuste_no_aniversario", "entradas": {"valor": str(valor), "inicio": inicio.isoformat(), "ate": ate.isoformat()},
            "reajustes": linhas, "serie": serie, "resultado": str(v), "versao_base": base.versao}


def juros(valor: str, inicio: str, fim: str, base: Base) -> dict:
    """Juros simples mês a mês pela taxa da faixa vigente em cada competência (série 'juros_mora' da base)."""
    periodo = comps(inicio, fim)
    if not periodo:
        raise ValueError("periodo_invalido")  # início depois do fim nunca vira juros zero
    taxas = base.valores("juros_mora", periodo)
    principal, acum, linhas = Decimal(str(valor)), Decimal(0), []
    for t in taxas:
        j = principal * t["valor"]
        acum += j
        linhas.append({"competencia": t["competencia"], "taxa": str(t["valor"]), "norma": t["norma"], "juros": str(j)})
    return {"regra": "juros_simples_por_faixa", "entradas": {"valor": str(valor), "inicio": comp(inicio), "fim": comp(fim)},
            "linhas": linhas, "juros": str(_q(acum)), "resultado": str(_q(principal + acum)), "versao_base": base.versao}


def comparar(resultados: dict) -> dict:
    """Comparação entre regras alcançáveis: destaca a mais vantajosa, sem descartar as outras."""
    ok = {k: v for k, v in resultados.items() if v.get("resultado") is not None}
    melhor = max(ok, key=lambda k: Decimal(ok[k]["resultado"])) if ok else None
    return {"regras": [{"regra": k, "resultado": v.get("resultado"), "mais_vantajosa": k == melhor} for k, v in resultados.items()], "mais_vantajosa": melhor}


def recalcular(memoria: dict, base: Base) -> dict:
    """Reconstrói o valor exibido a partir da memória (mesmas entradas, mesma versão de base)."""
    r, e = memoria["regra"], memoria["entradas"]
    if r == "media_com_teto_por_competencia":
        return media_com_teto(e["salarios"], base)
    if r == "reajuste_no_aniversario":
        return reajustar(e["valor"], date.fromisoformat(e["inicio"]), date.fromisoformat(e["ate"]), base)
    if r == "juros_simples_por_faixa":
        return juros(e["valor"], e["inicio"], e["fim"], base)
    raise ValueError("regra_desconhecida")
