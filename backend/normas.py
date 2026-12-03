"""Etapa 4: base normativa com vigência, quarentena, calendário e prazo por espécie.

Nenhum valor normativo no código do cálculo: todo valor vem de item da base, com norma e intervalo de vigência.
Valores são texto decimal (Decimal), nunca ponto flutuante. Item em quarentena não é aplicado.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from typing import Optional


class Lacuna(Exception):
    """Cálculo sem faixa vigente: recusado com a lista do que falta."""
    def __init__(self, serie: str, faltam: list):
        super().__init__(f"{serie}: {', '.join(faltam)}")
        self.serie, self.faltam = serie, faltam


def comp(c) -> str:
    """Competência no formato AAAA-MM."""
    if isinstance(c, date):
        return c.strftime("%Y-%m")
    v = str(c)[:7]
    if len(v) != 7 or v[4] != "-" or not v[:4].isdigit() or not v[5:].isdigit() or not 1 <= int(v[5:]) <= 12:
        raise ValueError("competencia_invalida")
    return v


def comp_add(c: str, n: int) -> str:
    y, m = int(c[:4]), int(c[5:7]) - 1 + n
    return f"{y + m // 12:04d}-{m % 12 + 1:02d}"


def comps(inicio: str, fim: str) -> list:
    out, c = [], comp(inicio)
    while c <= comp(fim):
        out.append(c)
        c = comp_add(c, 1)
    return out


@dataclass
class Item:
    serie: str
    inicio: str  # competência inicial (AAAA-MM)
    fim: Optional[str]  # None = em aberto
    valor: str  # texto decimal
    norma: str  # referência normativa obrigatória
    versao: str  # versão da base em que o item entrou
    status: str = "vigente"  # vigente | quarentena
    item_id: str = ""
    provisorio: bool = False  # valor de exemplo: nunca apresentado como oficial

    def __post_init__(self):
        if not (self.norma or "").strip():
            raise ValueError("norma_obrigatoria")
        Decimal(self.valor)  # recusa valor que não seja decimal


@dataclass
class Base:
    itens: list = field(default_factory=list)
    versao: str = "base-1"

    def valor(self, serie: str, competencia) -> dict:
        """Item aplicado na competência: só vigentes; havendo faixa sobreposta, vale a de vigência mais recente."""
        c = comp(competencia)
        cands = [i for i in self.itens if i.serie == serie and i.status == "vigente" and i.inicio <= c and (i.fim is None or c <= i.fim)]
        if not cands:
            raise Lacuna(serie, [c])
        it = max(cands, key=lambda i: (i.inicio, i.versao))
        return {"serie": serie, "competencia": c, "valor": Decimal(it.valor), "norma": it.norma, "versao": it.versao, "item_id": it.item_id,
                "provisorio": it.provisorio, "quarentena_pendente": any(i.serie == serie and i.status == "quarentena" for i in self.itens)}

    def valores(self, serie: str, competencias: list) -> list:
        out, faltam = [], []
        for c in competencias:
            try:
                out.append(self.valor(serie, c))
            except Lacuna:
                faltam.append(comp(c))
        if faltam:
            raise Lacuna(serie, faltam)
        return out


# ---------------------------------------------------------------- calendário
def pascoa(ano: int) -> date:
    """Algoritmo de Meeus/Jones/Butcher (gregoriano): calculado, nunca tabela digitada."""
    a, b, c = ano % 19, ano // 100, ano % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mes = (h + l - 7 * m + 114) // 31
    dia = (h + l - 7 * m + 114) % 31 + 1
    return date(ano, mes, dia)


@dataclass
class Calendario:
    """Calendário carregado da base, por ano: feriados nacionais, estaduais e municipais, e regras de data móvel
    (deslocamento em dias a partir da Páscoa, que é calculada). Nenhuma data de feriado fica no código.
    Ano sem carga é lacuna. Ponto facultativo é registrado, mas não prorroga prazo."""
    locais: list = field(default_factory=list)  # [{"data": "AAAA-MM-DD" ou "MM-DD", "escopo": "nacional|estadual|municipal", "uf", "municipio", "nome", "tipo"}]
    moveis: list = field(default_factory=list)  # [{"pascoa_mais": -2, "nome": ..., "tipo": "feriado"|"ponto_facultativo", "escopo": "nacional"}]
    anos: Optional[list] = None  # anos com carga; None = não conferir (uso em teste de regra)

    def dia(self, d: date, uf: Optional[str] = None, municipio: Optional[str] = None) -> dict:
        if self.anos is not None and d.year not in self.anos:
            raise Lacuna("calendario", [str(d.year)])
        p = pascoa(d.year)
        hits = []
        for f in self.locais:
            if f["data"] != d.isoformat() and f["data"] != d.strftime("%m-%d"):
                continue
            esc = f.get("escopo") or ("municipal" if f.get("municipio") else "estadual" if f.get("uf") else "nacional")
            if esc == "municipal" and not (municipio and f.get("municipio", "").lower() == municipio.lower() and (not f.get("uf") or f["uf"] == uf)):
                continue
            if esc == "estadual" and f.get("uf") != uf:
                continue
            hits.append({"tipo": f.get("tipo") or "feriado", "escopo": esc, "nome": f["nome"]})
        for m in self.moveis:
            if p + timedelta(days=int(m["pascoa_mais"])) == d:
                hits.append({"tipo": m.get("tipo") or "feriado", "escopo": m.get("escopo") or "nacional", "nome": m["nome"]})
        fer = [h for h in hits if h["tipo"] == "feriado"]
        if fer:
            return fer[0]
        if hits:
            return hits[0]
        if d.weekday() >= 5:
            return {"tipo": "fim_de_semana", "escopo": None, "nome": "sábado" if d.weekday() == 5 else "domingo"}
        return {"tipo": "util", "escopo": None, "nome": None}

    def util(self, d: date, uf=None, municipio=None) -> bool:
        return self.dia(d, uf, municipio)["tipo"] in ("util", "ponto_facultativo")  # ponto facultativo não prorroga


def prazo(params: dict, especie: str, inicio: date, cal: Calendario, uf=None, municipio=None) -> dict:
    """Prazo com memória. params[especie] = {"dias": int, "contagem": "corridos"|"uteis", "norma": str} (carregado da base, nunca no código)."""
    if especie not in params:
        raise Lacuna("prazo", [especie])
    p = params[especie]
    passos, d, n = [], inicio, 0
    while n < p["dias"]:
        d += timedelta(days=1)
        if p["contagem"] == "corridos" or cal.util(d, uf, municipio):
            n += 1
        else:
            passos.append({"data": d.isoformat(), "ignorado": cal.dia(d, uf, municipio)})
    final, prorrogado = d, []
    while not cal.util(final, uf, municipio):
        prorrogado.append({"data": final.isoformat(), "motivo": cal.dia(final, uf, municipio)})
        final += timedelta(days=1)
    return {"especie": especie, "inicio": inicio.isoformat(), "dias": p["dias"], "contagem": p["contagem"], "norma": p["norma"],
            "vencimento_bruto": d.isoformat(), "vencimento": final.isoformat(), "prorrogacoes": prorrogado, "dias_ignorados": passos}
