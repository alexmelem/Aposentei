"""Etapa 12: pagamento não recebido. Apuração por competência, sete situações com precedência e prazo de recurso com memória.

Crédito ausente é ausência (nunca zero). Desconto declarado é separado antes da comparação e não gera diferença.
Prazo vencido não bloqueia e não promete aceitação. Resultado negativo é entrega.
"""
from datetime import date
from decimal import Decimal
from typing import Optional

import normas

SITUACOES = ("dados_insuficientes", "pagamento_apos_cessacao", "nunca_pago", "retroativo_ausente", "valor_menor", "valor_maior", "regular")
PRECEDENCIA = {s: i for i, s in enumerate(SITUACOES)}  # dados insuficientes e pagamento após a cessação vêm à frente
TERMOS_INICIAIS = ("ciencia_da_decisao", "recebimento_da_comunicacao", "publicacao", "credito_do_pagamento", "consulta_ao_extrato")


def _d(v) -> Optional[Decimal]:
    return None if v in (None, "") else Decimal(str(v))


def apurar(devido: dict, creditado: dict, descontos: Optional[dict] = None, fonte_completa: bool = False, cessacao: Optional[str] = None,
           retroativo: Optional[dict] = None) -> dict:
    """devido/creditado/descontos: {"AAAA-MM": "valor"}; competência sem chave em creditado = crédito ausente."""
    descontos = descontos or {}
    comps = sorted(set(devido) | set(creditado))
    linhas = []
    algum_credito = any(_d(v) is not None for v in creditado.values())
    for c in comps:
        dv, cr, ds = _d(devido.get(c)), _d(creditado.get(c)), _d(descontos.get(c)) or Decimal(0)
        base = {"competencia": c, "devido": None if dv is None else str(dv), "creditado": None if cr is None else str(cr), "desconto_declarado": str(ds)}
        if cessacao and c > cessacao and cr is not None:
            linhas.append({**base, "situacao": "pagamento_apos_cessacao", "diferenca": None})
        elif dv is None or (cr is None and not fonte_completa):
            linhas.append({**base, "situacao": "dados_insuficientes", "diferenca": None})
        elif cr is None and not algum_credito:
            linhas.append({**base, "situacao": "nunca_pago", "diferenca": str(dv - ds)})
        elif cr is None:
            linhas.append({**base, "situacao": "valor_menor", "diferenca": str(dv - ds), "nota": "sem crédito na fonte completa"})
        else:
            liquido = dv - ds  # desconto declarado sai antes da comparação
            sit = "valor_menor" if cr < liquido else "valor_maior" if cr > liquido else "regular"
            linhas.append({**base, "situacao": sit, "diferenca": str(liquido - cr)})
    if retroativo and _d(retroativo.get("devido")) and _d(retroativo.get("creditado")) is None and algum_credito:
        linhas.append({"competencia": retroativo.get("periodo") or "retroativo", "devido": str(_d(retroativo["devido"])), "creditado": None, "desconto_declarado": "0",
                       "situacao": "retroativo_ausente", "diferenca": str(_d(retroativo["devido"]))})
    principal = min((ln["situacao"] for ln in linhas), key=lambda s: PRECEDENCIA[s], default=None)
    return {"linhas": linhas, "situacao": principal or "sem_competencias", "entrega": True,
            "resumo": "Nenhuma competência informada: a apuração foi entregue vazia." if not linhas else None}


def prazo_recurso(params: dict, termo_inicial: str, data_termo: date, hoje: date, cal: "normas.Calendario", uf=None, municipio=None) -> dict:
    """params vem da base (espécie 'recurso_pagamento'); termo inicial escolhido entre as cinco hipóteses, registrado na memória."""
    if termo_inicial not in TERMOS_INICIAIS:
        raise ValueError("termo_inicial_invalido")
    m = normas.prazo(params, "recurso_pagamento", data_termo, cal, uf, municipio)
    vencido = hoje > date.fromisoformat(m["vencimento"])
    return {**m, "termo_inicial": termo_inicial, "data_termo": data_termo.isoformat(), "vencido": vencido, "bloqueia": False,
            "aviso": "O prazo pode ter passado. O pedido ainda pode ser feito, sem garantia de que será aceito." if vencido else None}
