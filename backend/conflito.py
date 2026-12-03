"""Etapa 14: classificação de conflito de interesses (regra pura, sem banco).

Precedência: confirmado (mesma raiz com período sobreposto) > potencial (mesma raiz com período distinto ou
desconhecido, mesmo grupo econômico, ou dado ausente) > nenhum. Ausência de dado nunca elimina conflito.
"""
import re
from datetime import date
from typing import Optional

ORDEM = {"nenhum": 0, "potencial": 1, "confirmado": 2}


def raiz(documento: Optional[str]) -> Optional[str]:
    """Raiz do CNPJ (8 primeiros dígitos). CPF (11 dígitos) usa o número inteiro."""
    d = re.sub(r"\D", "", documento or "")
    if len(d) == 14:
        return d[:8]
    if len(d) == 11:
        return d
    return None


def mascarar(documento: Optional[str]) -> str:
    d = re.sub(r"\D", "", documento or "")
    if len(d) == 14:
        return f"{d[:2]}.***.***/{d[8:12]}-**"
    if len(d) == 11:
        return f"***.{d[3:6]}.***-**"
    return "não informado"


def _d(v) -> Optional[date]:
    if not v:
        return None
    if isinstance(v, date):
        return v
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def sobrepoe(a_ini, a_fim, b_ini, b_fim) -> Optional[bool]:
    """None quando algum início é desconhecido; fim vazio significa vínculo em aberto (até hoje)."""
    ai, bi = _d(a_ini), _d(b_ini)
    if ai is None or bi is None:
        return None
    af, bf = _d(a_fim) or date.max, _d(b_fim) or date.max
    return ai <= bf and bi <= af


def classificar(nova: dict, existentes: list) -> dict:
    """nova/existentes: {raiz, grupo, inicio, fim, case_id}. Devolve o tipo mais grave e cada gatilho."""
    gatilhos = []
    if not nova.get("raiz") and not nova.get("grupo"):
        gatilhos.append({"tipo": "potencial", "motivo": "dado_ausente", "chave": "sem_documento", "case_id": None})
    for e in existentes:
        if nova.get("raiz") and e.get("raiz") == nova["raiz"]:
            ov = sobrepoe(nova.get("inicio"), nova.get("fim"), e.get("inicio"), e.get("fim"))
            tipo, motivo = ("potencial", "periodo_desconhecido") if ov is None else ("confirmado", "periodo_sobreposto") if ov else ("potencial", "periodo_distinto")
            gatilhos.append({"tipo": tipo, "motivo": motivo, "chave": f"raiz:{nova['raiz']}", "case_id": e.get("case_id")})
        elif nova.get("grupo") and e.get("grupo") and e["grupo"].strip().lower() == nova["grupo"].strip().lower():
            gatilhos.append({"tipo": "potencial", "motivo": "mesmo_grupo", "chave": f"grupo:{nova['grupo'].strip().lower()}", "case_id": e.get("case_id")})
    tipo = max((g["tipo"] for g in gatilhos), key=lambda t: ORDEM[t], default="nenhum")
    return {"tipo": tipo, "gatilhos": gatilhos}
