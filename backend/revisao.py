"""Etapa 13: revisão do benefício. Cinco estados de hipótese, mapa ordenado por diferença (nunca somado),
painel de decisão obrigatório, risco contra o segurado, conferência cruzada por tolerância e canal do consumidor.

As hipóteses R1 a R13 vêm da aba 10 da carga das bases (nenhuma tese fora da base é citada).
"""
from decimal import Decimal
from typing import Optional

ESTADOS = ("nao_apurada", "depende_de_prova", "sem_diferenca", "com_diferenca", "ja_reconhecida")
LINHA_JURIDICA = "Análise jurídica: este mapa é apoio técnico. A decisão de pedir ou não a revisão é do profissional responsável."
import bases as _b


def _docs(t: str) -> list:
    """'CNIS e carta de concessão' -> ['cnis', 'carta_de_concessao']; alternativa com 'ou' vira um único documento."""
    import unicodedata
    n = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    return [p.strip().replace(" ", "_") for p in n.split(" e ") if p.strip()]


# aba 10 (FECHADO): 13 hipóteses; R13 (tese) fica fora do canal do consumidor
CATALOGO = [{"id": r["codigo"], "enunciado": r["hipotese"], "documentos_exigidos": _docs(r["documento_exigido"]), "documento_exigido": r["documento_exigido"],
             "estado_tipico": r["estado_tipico"], "apuravel_sem_ppp": r.get("apuravel_sem_ppp") == "SIM", "consumidor": r["canal_consumidor"] == "SIM"}
            for r in _b.ativos("10_hipoteses_revisao")]


def avaliar(h: dict, dados: Optional[dict]) -> dict:
    d = dados or {}
    docs = set(d.get("documentos") or [])
    faltam = [x for x in h.get("documentos_exigidos") or [] if x not in docs]
    out = {"id": h["id"], "enunciado": h.get("enunciado"), "faltam": faltam, "diferenca": None, "risco_contra_segurado": False}
    if d.get("ja_reconhecida"):
        return {**out, "estado": "ja_reconhecida"}
    if faltam:
        return {**out, "estado": "depende_de_prova"}  # hipótese sem documento nunca conclui
    if d.get("valor_revisto") in (None, "") or d.get("valor_atual") in (None, ""):
        return {**out, "estado": "nao_apurada"}
    dif = Decimal(str(d["valor_revisto"])) - Decimal(str(d["valor_atual"]))
    return {**out, "estado": "com_diferenca" if dif > 0 else "sem_diferenca", "diferenca": str(dif), "risco_contra_segurado": dif < 0}


def mapa(hipoteses: list, dados: dict, decisao: Optional[dict] = None) -> dict:
    """Ordena por diferença decrescente (sem diferença por último); sem decisão registrada o mapa não conclui."""
    av = [avaliar(h, dados.get(h["id"])) for h in hipoteses]
    av.sort(key=lambda x: (x["diferenca"] is None, -Decimal(x["diferenca"]) if x["diferenca"] is not None else 0))
    ok_dec = bool(decisao and len((decisao.get("motivo") or "").strip()) >= 40 and decisao.get("escolha"))
    return {"hipoteses": av, "riscos": [x["id"] for x in av if x["risco_contra_segurado"]], "concluido": ok_dec,
            "situacao": "concluido" if ok_dec else "aguardando_decisao", "decisao": decisao if ok_dec else None, "linha_juridica": LINHA_JURIDICA}


def canal_consumidor(dados: dict) -> dict:
    """Doze hipóteses, sem campo de decisão, com linha jurídica fixa; estorno só quando o resultado é inconclusivo."""
    hs = [h for h in CATALOGO if h["consumidor"]]
    av = [avaliar(h, dados.get(h["id"])) for h in hs]
    inconclusivo = all(x["estado"] in ("nao_apurada", "depende_de_prova") for x in av)
    return {"hipoteses": [{k: v for k, v in x.items() if k != "risco_contra_segurado"} for x in av], "linha_juridica": LINHA_JURIDICA,
            "inconclusivo": inconclusivo, "estorno": inconclusivo}


def conferir(a: dict, b: dict, tolerancias: dict) -> dict:
    """Conferência cruzada sem escolher versão: compara campo a campo com a tolerância de cada campo."""
    out = []
    for campo in sorted(set(a) | set(b)):
        va, vb = a.get(campo), b.get(campo)
        if va is None or vb is None:
            out.append({"campo": campo, "a": va, "b": vb, "situacao": "ausente_em_uma"})
            continue
        tol = Decimal(str(tolerancias.get(campo, "0")))
        try:
            dif = abs(Decimal(str(va)) - Decimal(str(vb)))
            out.append({"campo": campo, "a": va, "b": vb, "situacao": "confere" if dif <= tol else "diverge", "diferenca": str(dif), "tolerancia": str(tol)})
        except ArithmeticError:
            out.append({"campo": campo, "a": va, "b": vb, "situacao": "confere" if va == vb else "diverge"})
    return {"campos": out, "versao_escolhida": None}
