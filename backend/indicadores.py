"""Etapa 11: indicadores do CNIS com dicionário carregado (vigência), sigla desconhecida em lista própria
e bloqueio de agrupamento anual por pendência (o tempo continua contando)."""
import re
import unicodedata
from typing import Optional

ORIGENS = ("declarada", "inferida", "nao_declarada")
# 1º bloco com 2 a 10 letras; 2º bloco com até 12 caracteres; aceita hífen e ponto
_RX = re.compile(r"(?<![A-Z0-9])([A-Z]{2,10}(?:[-.][A-Z0-9]{1,12}(?:[-.][A-Z0-9]{1,12})?)?)(?![A-Z0-9])")


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().upper()
    return re.sub(r"([-.])\s*\n\s*", r"\1", t)  # sigla quebrada por linha: junta antes da comparação


def extrair(texto: str) -> list:
    out = []
    for m in _RX.finditer(_norm(texto)):
        s = m.group(1)
        if s not in out:
            out.append(s)
    return out


def vigente(dicionario: list, competencia: str) -> dict:
    """dicionario: [{"sigla", "causa", "consequencia", "origem_consequencia", "guia", "responsavel", "bloqueia_agrupamento", "inicio", "fim", "norma"}]."""
    out = {}
    for d in dicionario:
        if d["origem_consequencia"] not in ORIGENS:
            raise ValueError("origem_invalida")
        if d.get("inicio", "0000-00") <= competencia and (not d.get("fim") or competencia <= d["fim"]):
            out[d["sigla"]] = d
    return out


def classificar(texto: str, competencia: str, dicionario: list) -> dict:
    dic = vigente(dicionario, competencia)
    conhecidas, desconhecidas = [], []
    for s in extrair(texto):
        if s in dic:
            d = dic[s]
            conhecidas.append({k: d.get(k) for k in ("sigla", "causa", "consequencia", "origem_consequencia", "guia", "responsavel", "bloqueia_agrupamento", "norma")})
        else:
            desconhecidas.append(s)  # nunca ignorada em silêncio
    return {"competencia": competencia, "indicadores": conhecidas, "desconhecidas": desconhecidas}


def agrupar_por_ano(linhas: list, dicionario: list) -> dict:
    """linhas: [{"competencia": "AAAA-MM", "remuneracao": "1234.56" | None, "indicadores": "texto"}].
    Pendência de ajuste (ou sigla desconhecida) bloqueia a soma do ano e cita a sigla; o tempo (meses) continua contado."""
    from decimal import Decimal
    anos, desconhecidas = {}, []
    for ln in linhas:
        c = classificar(ln.get("indicadores") or "", ln["competencia"], dicionario)
        a = anos.setdefault(ln["competencia"][:4], {"ano": ln["competencia"][:4], "meses": 0, "soma": Decimal(0), "bloqueado_por": [], "sem_valor": []})
        a["meses"] += 1
        for i in c["indicadores"]:
            if i["bloqueia_agrupamento"] and i["sigla"] not in a["bloqueado_por"]:
                a["bloqueado_por"].append(i["sigla"])
        for s in c["desconhecidas"]:
            if s not in a["bloqueado_por"]:
                a["bloqueado_por"].append(s)
            if s not in desconhecidas:
                desconhecidas.append(s)
        if ln.get("remuneracao") in (None, ""):
            a["sem_valor"].append(ln["competencia"])  # ausência não é zero
        else:
            a["soma"] += Decimal(str(ln["remuneracao"]))
    out = []
    for a in anos.values():
        bloq = bool(a["bloqueado_por"] or a["sem_valor"])
        out.append({"ano": a["ano"], "meses": a["meses"], "total": None if bloq else str(a["soma"]), "bloqueado_por": a["bloqueado_por"], "sem_valor": a["sem_valor"]})
    return {"anos": out, "desconhecidas": desconhecidas}


SEED = [  # carga inicial PROVISÓRIA (aguarda a base curada); a consequência só é "declarada" quando a fonte a declara
    {"sigla": "PEXT", "causa": "Vínculo ou remuneração informados fora do prazo (extemporâneos)", "consequencia": "O período pode não ser considerado até a comprovação",
     "origem_consequencia": "inferida", "guia": "Reunir documento do vínculo (carteira, contrato, holerite) e pedir acerto", "responsavel": "segurado", "bloqueia_agrupamento": True},
    {"sigla": "PREC-MENOR-MIN", "causa": "Recolhimento ou remuneração abaixo do salário mínimo na competência", "consequencia": "A competência pode não contar para carência e tempo sem complementação",
     "origem_consequencia": "inferida", "guia": "Verificar a complementação da contribuição da competência", "responsavel": "segurado", "bloqueia_agrupamento": True},
    {"sigla": "IREC-LC123", "causa": "Recolhimento no plano simplificado (LC 123/2006)", "consequencia": "Não conta para aposentadoria por tempo de contribuição sem complementação",
     "origem_consequencia": "inferida", "guia": "Avaliar complementação da alíquota", "responsavel": "segurado", "bloqueia_agrupamento": False},
    {"sigla": "AEXT-VI", "causa": "Acerto de vínculo extemporâneo já realizado", "consequencia": "Não declarada pela fonte", "origem_consequencia": "nao_declarada",
     "guia": "Conferir se o período acertado aparece no extrato", "responsavel": "escritório", "bloqueia_agrupamento": False},
]
for _d in SEED:
    _d.update({"inicio": "1900-01", "fim": None, "norma": "Carga provisória: aguarda a base curada"})
