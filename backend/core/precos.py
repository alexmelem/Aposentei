from __future__ import annotations
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
CENTAVO = Decimal("0.01")
Ciclo = str
def q(v) -> Decimal:
    """Unica politica de arredondamento do sistema."""
    return Decimal(str(v)).quantize(CENTAVO, rounding=ROUND_HALF_UP)
@dataclass(frozen=True)
class Plano:
    codigo: str
    nome: str
    mensal: Decimal
    assentos: int
    orcamento: Decimal
    perfil: str
    @property
    def custo_pct(self) -> Decimal:
        return q(self.orcamento / self.mensal * 100)
    @property
    def margem_pct(self) -> Decimal:
        return q((self.mensal - self.orcamento) / self.mensal * 100)
PERFIS = ("escritorio", "contabil", "empresa")
_BASE = (
    ("basico", "Basico", q("69.90"), 1, q("15.40")),
    ("inter", "Intermediario", q("149.90"), 3, q("39.00")),
    ("pro", "Pro", q("229.90"), 6, q("73.50")),
    ("volume", "Volume", q("399.00"), 6, q("150.00")),
)
# Volume existe apenas no contabil e na empresa
_VOLUME_ONLY = ("contabil", "empresa")
PLANOS = tuple(
    Plano(c, n, m, a, o, p)
    for p in PERFIS
    for c, n, m, a, o in _BASE
    if not (c == "volume" and p not in _VOLUME_ONLY)
)
POR_CHAVE = {(p.perfil, p.codigo): p for p in PLANOS}
MIX = {
    "escritorio": (("ia", Decimal("1.00")),),
    "contabil": (("ia", Decimal("0.31")), ("declaracao", Decimal("0.31")), ("nota", Decimal("0.38"))),  # tabela final dez/2026
    "empresa": (("ia", Decimal("0.30")), ("declaracao", Decimal("0.15")), ("nota", Decimal("0.55"))),
}
CUSTO = {
    "ia": q("0.60"),
    "nota": q("0.15"),
    "declaracao": q("0.96"),
}
EXCEDENTE = {
    "ia": q("3.60"),
    "nota": q("0.99"),
    "declaracao": q("3.90"),
}
MESES = {"mensal": 1, "semestral": 6, "anual": 12}
DESCONTO = {"mensal": Decimal("0"), "semestral": Decimal("10"), "anual": Decimal("20")}
ASSENTO_EXTRA = q("49.90")
ASSENTO_CONSULTA = q("19.90")
OAB_EXTRA = q("29.90")
OABS_INCLUSAS = {"basico": 1, "inter": 3, "pro": 6, "volume": 10}
DESCONTO_ESPACO_ADICIONAL = Decimal("20")
DESISTENCIA_DIAS = 7
MULTA_CANCELAMENTO_PCT = Decimal("30")
TOLERANCIA_ATRASO_DIAS_UTEIS = 5
PAGINAS_CREDITO_EXTRA = 40
PAGINA_MAX_DJEN = 50
def plano(perfil: str, codigo: str) -> Plano:
    try:
        return POR_CHAVE[(perfil, codigo)]
    except KeyError:
        raise ValueError("plano_inexistente:" + perfil + ":" + codigo) from None
def degraus(perfil: str) -> tuple:
    return tuple(p for p in PLANOS if p.perfil == perfil)
def preco(perfil: str, codigo: str, ciclo: str = "mensal") -> dict:
    p = plano(perfil, codigo)
    meses, d = MESES[ciclo], DESCONTO[ciclo]
    total = q(p.mensal * meses * (100 - d) / 100)
    return {
        "perfil": perfil, "plano": p.codigo, "nome": p.nome, "ciclo": ciclo,
        "meses": meses, "desconto_pct": float(d), "por_mes": q(total / meses),
        "total": total, "assentos": p.assentos,
        "franquia": franquia(perfil, codigo), "orcamento": p.orcamento,
        "custo_pct": p.custo_pct, "margem_pct": p.margem_pct,
    }
# Tabela final de preços (dez/2026, aprovada pelo dono): o contábil recebe franquia de IA. Valores fechados, cabem no orçamento de custo.
FRANQUIA_TABELA = {
    ("escritorio", "basico"): {"leituras": 8},  # escritório com a mesma franquia de IA do contábil (dez/2026)
    ("escritorio", "inter"): {"leituras": 30},
    ("escritorio", "pro"): {"leituras": 60},
    ("contabil", "basico"): {"leituras": 8, "notas": 38, "declaracoes": 4},
    ("contabil", "inter"): {"leituras": 30, "notas": 77, "declaracoes": 9},
    ("contabil", "pro"): {"leituras": 60, "notas": 137, "declaracoes": 17},
    ("contabil", "volume"): {"leituras": 100, "notas": 330, "declaracoes": 42},
}
def franquia(perfil: str, codigo: str) -> dict:
    if (perfil, codigo) in FRANQUIA_TABELA:
        return dict(FRANQUIA_TABELA[(perfil, codigo)])
    orc = plano(perfil, codigo).orcamento
    saida = {}
    for tipo, peso in MIX[perfil]:
        sobra = orc * peso
        if tipo == "ia":
            saida["leituras"] = int(sobra / CUSTO["ia"])
        else:
            chave = "declaracoes" if tipo == "declaracao" else "notas"
            saida[chave] = int(sobra / CUSTO[tipo])
    return saida
def credito_servico(usa_ia: bool, paginas: int = 0) -> int:
    if not usa_ia:
        return 0
    return 1 + (1 if paginas > PAGINAS_CREDITO_EXTRA else 0)
def custo_consumo(itens: dict) -> Decimal:
    return q(sum(CUSTO[t] * n for t, n in itens.items() if t in CUSTO and n))
def excedente_de(perfil: str, codigo: str, consumo: dict) -> Decimal:
    f = franquia(perfil, codigo)
    unidade = {"leituras": "ia", "notas": "nota", "declaracoes": "declaracao"}  # franquia e consumo contam em leituras/notas/declaracoes
    return q(sum(EXCEDENTE[u] * max(0, consumo.get(k, 0) - f.get(k, 0)) for k, u in unidade.items()))
def cobranca(perfil: str, consumo: dict) -> dict:
    ordem = degraus(perfil)
    for atual, seguinte in zip(ordem, ordem[1:]):
        conta = q(atual.mensal + excedente_de(perfil, atual.codigo, consumo))
        if conta < seguinte.mensal:
            return {"plano": atual.codigo, "cobranca": conta,
                    "excedente": q(conta - atual.mensal),
                    "franquia": franquia(perfil, atual.codigo), "subiu": False}
    topo = ordem[-1]
    conta = q(topo.mensal + excedente_de(perfil, topo.codigo, consumo))
    return {"plano": topo.codigo, "cobranca": conta,
            "excedente": q(conta - topo.mensal),
            "franquia": franquia(perfil, topo.codigo), "subiu": True}
def cobranca_desde(perfil: str, codigo: str, consumo: dict) -> dict:
    """Mesma regra do teto, a partir do plano atual: a conta nunca passa do degrau seguinte; ao alcança-lo, sobe de plano."""
    ordem = degraus(perfil)
    i = next(n for n, p in enumerate(ordem) if p.codigo == codigo)
    for atual, seguinte in zip(ordem[i:], ordem[i + 1:]):
        conta = q(atual.mensal + excedente_de(perfil, atual.codigo, consumo))
        if conta < seguinte.mensal:
            return {"plano": atual.codigo, "cobranca": conta, "excedente": q(conta - plano(perfil, codigo).mensal), "subiu": atual.codigo != codigo}
    topo = ordem[-1]
    conta = q(topo.mensal + excedente_de(perfil, topo.codigo, consumo))
    return {"plano": topo.codigo, "cobranca": conta, "excedente": q(conta - plano(perfil, codigo).mensal), "subiu": topo.codigo != codigo}
def preco_espaco_adicional(perfil: str, codigo: str, ciclo: str = "mensal") -> Decimal:
    return q(preco(perfil, codigo, ciclo)["total"] * (100 - DESCONTO_ESPACO_ADICIONAL) / 100)
def oabs_do_plano(codigo: str) -> int:
    return OABS_INCLUSAS.get(codigo, 1)
def margem(perfil: str, codigo: str, consumo: dict = None) -> dict:
    p = plano(perfil, codigo)
    custo = custo_consumo(consumo) if consumo is not None else p.orcamento
    return {"receita": p.mensal, "custo": custo, "margem": q(p.mensal - custo),
            "margem_pct": q((p.mensal - custo) / p.mensal * 100)}
def valida() -> list:
    erros = []
    for perfil in PERFIS:
        ordem = degraus(perfil)
        if not ordem or ordem[0].codigo != "basico":
            erros.append("escada_incompleta:" + perfil)
            continue
        orcamentos = [p.orcamento for p in ordem]
        if orcamentos != sorted(orcamentos):
            erros.append("orcamento_nao_crescente:" + perfil)
        por_real = [p.orcamento / p.mensal for p in ordem]
        if any(b <= a for a, b in zip(por_real, por_real[1:])):
            erros.append("sem_desconto_de_volume:" + perfil)
        for p in ordem:
            if p.custo_pct > 40:
                erros.append("custo_acima_de_40:" + perfil + ":" + p.codigo)
            if p.margem_pct < 55:
                erros.append("margem_abaixo_de_55:" + perfil + ":" + p.codigo)
    for tipo in ("nota", "declaracao"):
        if EXCEDENTE[tipo] <= CUSTO[tipo]:
            erros.append("excedente_" + tipo + "_abaixo_do_custo")
    if EXCEDENTE["ia"] <= q("69.90") / 25:
        erros.append("excedente_ia_proximo_do_unitario_do_plano")
    return erros
