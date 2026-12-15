from __future__ import annotations
from dataclasses import dataclass
from decimal import Decimal
from core import precos as P
def brl(v) -> Decimal:
    return P.q(v)
@dataclass(frozen=True)
class CustoFixo:
    chave: str
    rotulo: str
    valor: Decimal
    confirmado: bool = False
    obs: str = ""
FIXOS = (
    CustoFixo("hostinger", "VPS Hostinger (região Brasil)", brl("0"), False,
              "obrigatória no Brasil: o DJEN recusa servidores de fora"),
    CustoFixo("gemini", "Assinatura Gemini", brl("0"), False,
              "assinatura fixa mensal"),
    CustoFixo("adapta", "Assinatura Adapta", brl("0"), False, ""),
    CustoFixo("emergent", "Assinatura Emergent", brl("0"), False, ""),
    CustoFixo("dominio_email", "Domínio e e-mail transacional", brl("0"), False, ""),
    CustoFixo("lojas", "Apple Developer e Google Play", brl("0"), False, "anual dividido por 12"),
    CustoFixo("contador", "Contabilidade do próprio negócio", brl("0"), False, ""),
)
def fixo_total(fixos=None) -> Decimal:
    return brl(sum(c.valor for c in (fixos or FIXOS) if c.confirmado))
def fixo_pendente(fixos=None) -> list:
    return [c.chave for c in (fixos or FIXOS) if not c.confirmado]
def com_valores(salvos: dict) -> tuple:
    """FIXOS com os valores que o dono preencheu no painel de apoio ({chave: {valor, confirmado}})."""
    return tuple(CustoFixo(c.chave, c.rotulo, brl((salvos.get(c.chave) or {}).get("valor", c.valor)), bool((salvos.get(c.chave) or {}).get("confirmado", c.confirmado)), c.obs) for c in FIXOS)
def ticket_medio(mix: dict) -> Decimal:
    total = sum(mix.values())
    if abs(total - Decimal("1")) > Decimal("0.0001"):
        raise ValueError("mix_nao_soma_um:" + str(total))
    return brl(sum(P.plano(p, c).mensal * f for (p, c), f in mix.items()))
def custo_medio(mix: dict) -> Decimal:
    return brl(sum(P.plano(p, c).orcamento * f for (p, c), f in mix.items()))
def margem_contribuicao(mix: dict) -> Decimal:
    return brl(ticket_medio(mix) - custo_medio(mix))
def equilibrio(mix: dict, fixos=None) -> dict:
    m = margem_contribuicao(mix)
    fixo = fixo_total(fixos)
    if m <= 0:
        raise ValueError("margem_negativa")
    clientes = int((fixo / m).to_integral_value(rounding="ROUND_CEILING"))
    return {"fixo_confirmado": fixo, "margem_contribuicao": m,
            "clientes_para_empatar": clientes, "pendentes": fixo_pendente(fixos),
            "receita_no_equilibrio": brl(ticket_medio(mix) * clientes)}
TABELA_TOKENS = {
    "gemini-flash": (Decimal("0.375"), Decimal("1.50")),
    "claude-sonnet": (Decimal("3.00"), Decimal("15.00")),
    "gpt": (Decimal("2.50"), Decimal("10.00")),
}
CAMBIO_USD = Decimal("5.40")
def medidor_ia(registros: list) -> dict:
    """Converte o ia_custo_registrar (tokens) em reais. Esta e a medicao que falta."""
    total = Decimal("0")
    por_servico = {}
    for r in registros:
        entrada, saida = TABELA_TOKENS.get(r.get("modelo"), TABELA_TOKENS["gemini-flash"])
        custo = (Decimal(str(r.get("tokens_in", 0))) * entrada
                 + Decimal(str(r.get("tokens_out", 0))) * saida) / Decimal("1000000") * CAMBIO_USD
        total += custo
        s = r.get("servico", "desconhecido")
        por_servico[s] = por_servico.get(s, Decimal("0")) + custo
    n = len(registros) or 1
    return {"total": brl(total),
            "por_servico": {k: brl(v) for k, v in por_servico.items()},
            "por_chamada": brl(total / n), "chamadas": len(registros)}
MIX_PADRAO = {
    ("escritorio", "basico"): Decimal("0.20"),
    ("escritorio", "inter"): Decimal("0.20"),
    ("escritorio", "pro"): Decimal("0.10"),
    ("contabil", "basico"): Decimal("0.15"),
    ("contabil", "inter"): Decimal("0.15"),
    ("contabil", "volume"): Decimal("0.10"),
    ("empresa", "basico"): Decimal("0.05"),
    ("empresa", "pro"): Decimal("0.05"),
}
