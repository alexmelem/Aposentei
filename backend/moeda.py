"""Moedas do Brasil por competência e conversão para o Real (padrão monetário atual).

Regra: vale a moeda em vigor no último dia do mês da competência (quando a troca foi no meio do mês,
a remuneração já foi paga na moeda nova). Divisor = quantas unidades da moeda da época valem R$ 1,00.
Conversão nominal (troca de padrão monetário); a correção pela inflação até a DIB é feita à parte.
"""
import re

# (primeira competência aaaa-mm em que vale, nome, sigla, divisor para chegar ao Real)
_MOEDAS = [
    ("0000-01", "Cruzeiro", "Cr$", 2750 * 1000 ** 4),          # até 01/1967
    ("1967-02", "Cruzeiro Novo", "NCr$", 2750 * 1000 ** 3),     # 13/02/1967: 1.000 Cr$ = 1 NCr$
    ("1970-05", "Cruzeiro", "Cr$", 2750 * 1000 ** 3),           # 15/05/1970: 1 NCr$ = 1 Cr$
    ("1986-02", "Cruzado", "Cz$", 2750 * 1000 ** 2),            # 28/02/1986: 1.000 Cr$ = 1 Cz$
    ("1989-01", "Cruzado Novo", "NCz$", 2750 * 1000),           # 16/01/1989: 1.000 Cz$ = 1 NCz$
    ("1990-03", "Cruzeiro", "Cr$", 2750 * 1000),                # 16/03/1990: 1 NCz$ = 1 Cr$
    ("1993-08", "Cruzeiro Real", "CR$", 2750),                  # 01/08/1993: 1.000 Cr$ = 1 CR$
    ("1994-07", "Real", "R$", 1),                               # 01/07/1994: 2.750 CR$ = 1 R$
]


def moeda_da(comp: str) -> tuple:
    """comp em 'mm/aaaa' ou 'aaaa-mm' -> (nome, sigla, divisor)."""
    s = str(comp or "")
    m = re.match(r"^(\d{2})/(\d{4})", s)
    chave = f"{m[2]}-{m[1]}" if m else s[:7]
    atual = _MOEDAS[-1]
    for x in _MOEDAS:
        if chave >= x[0]:
            atual = x
    return atual[1], atual[2], atual[3]


def converter_rem(r: dict) -> dict:
    """Remuneração lida: guarda o valor original e a moeda da época e deixa `valor` em Real. Idempotente."""
    if not isinstance(r, dict) or "moeda" in r or not r.get("competencia"):
        return r
    nome, sigla, div = moeda_da(r["competencia"])
    try:
        v = float(r.get("valor") or 0)
    except (TypeError, ValueError):
        return r
    out = {**r, "moeda": nome, "moeda_sigla": sigla}
    if div != 1:
        out.update(valor_original=v, valor=round(v / div, 8))  # precisão alta: a correção até a DIB multiplica valores bem pequenos
    return out


def converter_leitura(lt: dict) -> dict:
    """Aplica a conversão em todas as remunerações de uma leitura de CNIS (vínculos e soltas)."""
    if not isinstance(lt, dict):
        return lt
    out = dict(lt)
    if isinstance(lt.get("vinculos"), list):
        out["vinculos"] = [{**v, "remuneracoes": [converter_rem(r) for r in v.get("remuneracoes") or []]} if isinstance(v, dict) else v for v in lt["vinculos"]]
    if isinstance(lt.get("remuneracoes"), list):
        out["remuneracoes"] = [converter_rem(r) for r in lt["remuneracoes"]]
    return out
