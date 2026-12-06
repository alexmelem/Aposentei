"""Correção guiada de vínculos: compara os vínculos do CNIS com os da CTPS (ou de outro documento do trabalhador)
e diz, para cada divergência, o que está errado, como corrigir no INSS e quais documentos levar."""
import re
import unicodedata
from datetime import date

TOL = 30  # dias de diferença tolerados entre as datas
DOCS = "CTPS (página da foto, qualificação e do contrato), ficha ou livro de registro, termo de rescisão, extrato do FGTS e holerites do período"
COMO = {
    "ausente_cnis": ("O vínculo está na carteira, mas não aparece no CNIS.",
                     "Peça a inclusão no Meu INSS: Novo pedido > “Atualizar vínculos e remunerações”, anexando a CTPS e as provas do período."),
    "ausente_ctps": ("O vínculo aparece no CNIS, mas não foi informado na carteira.",
                     "Confira se o vínculo é seu. Se for, guarde a prova; se não for, peça a exclusão no Meu INSS em “Atualizar vínculos e remunerações”."),
    "inicio": ("A data de início é diferente entre o CNIS e a carteira.",
               "Peça o acerto da data de início no Meu INSS (“Atualizar vínculos e remunerações”), com a página do contrato da CTPS e a ficha de registro."),
    "fim": ("A data de saída é diferente entre o CNIS e a carteira.",
            "Peça o acerto da data de saída, com a baixa na CTPS, o termo de rescisão e o extrato do FGTS."),
    "sem_fim": ("O CNIS não tem data de saída para um vínculo que já terminou: o INSS pode desconsiderar o período até a data ser acertada.",
                "Peça a inclusão da data de saída, com a baixa na CTPS e o termo de rescisão."),
}


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\b(ltda|me|epp|eireli|s\.?a|sa|cia|comercio|industria|e)\b", " ", t)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def _d(v):
    if not v:
        return None
    v = str(v).strip()
    m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", v)
    try:
        return date(int(m[3]), int(m[2]), int(m[1])) if m else date.fromisoformat(v[:10])
    except ValueError:
        return None


def ler_linhas(txt: str) -> list:
    """Uma linha por vínculo: Empregador; dd/mm/aaaa; dd/mm/aaaa (saída vazia = em aberto)."""
    out = []
    for ln in (txt or "").splitlines():
        p = [x.strip() for x in re.split(r"[;|\t]", ln)]
        if len(p) >= 2 and p[0] and _d(p[1]):
            out.append({"empregador": p[0][:120], "inicio": _d(p[1]).isoformat(), "fim": (_d(p[2]).isoformat() if len(p) > 2 and _d(p[2]) else None)})
    return out[:80]


def _par(a: dict, lista: list, usados: set):
    na, ia = _norm(a["empregador"]), _d(a["inicio"])
    melhor = None
    for j, b in enumerate(lista):
        if j in usados:
            continue
        nb, ib = _norm(b["empregador"]), _d(b["inicio"])
        mesmo = na and nb and (na == nb or na in nb or nb in na or len(set(na.split()) & set(nb.split())) >= 2)
        perto = ia and ib and abs((ia - ib).days) <= 400
        if mesmo or (perto and abs((ia - ib).days) <= TOL):
            score = (0 if mesmo else 1, abs((ia - ib).days) if ia and ib else 9999)
            if not melhor or score < melhor[0]:
                melhor = (score, j)
    return melhor[1] if melhor else None


def comparar(cnis: list, ctps: list, hoje: date) -> dict:
    itens, usados = [], set()
    for a in ctps:
        j = _par(a, cnis, usados)
        if j is None:
            itens.append({"tipo": "ausente_cnis", "empregador": a["empregador"], "ctps": a, "cnis": None})
            continue
        usados.add(j)
        b = cnis[j]
        if abs((_d(a["inicio"]) - _d(b["inicio"])).days) > TOL:
            itens.append({"tipo": "inicio", "empregador": a["empregador"], "ctps": a, "cnis": b})
        fa, fb = _d(a.get("fim")), _d(b.get("fim"))
        if fa and not fb:
            itens.append({"tipo": "sem_fim", "empregador": a["empregador"], "ctps": a, "cnis": b})
        elif fa and fb and abs((fa - fb).days) > TOL:
            itens.append({"tipo": "fim", "empregador": a["empregador"], "ctps": a, "cnis": b})
    for j, b in enumerate(cnis):
        if j not in usados:
            itens.append({"tipo": "ausente_ctps", "empregador": b["empregador"], "ctps": None, "cnis": b})
    for x in itens:
        x["problema"], x["como_corrigir"] = COMO[x["tipo"]]
        x["documentos"] = DOCS
        ref = x["ctps"] or x["cnis"]
        fim = _d(ref.get("fim")) or hoje
        x["impacto_meses"] = max(0, (fim.year - _d(ref["inicio"]).year) * 12 + fim.month - _d(ref["inicio"]).month) if x["tipo"] == "ausente_cnis" else None
    ordem = {"ausente_cnis": 0, "sem_fim": 1, "inicio": 2, "fim": 3, "ausente_ctps": 4}
    itens.sort(key=lambda x: (ordem[x["tipo"]], -(x["impacto_meses"] or 0)))
    return {"divergencias": itens, "conferidos": len(ctps), "no_cnis": len(cnis), "sem_divergencia": not itens,
            "resumo": "Nenhuma divergência acima de 30 dias." if not itens else f"{len(itens)} divergência(s) para corrigir. Comece pelas que faltam no CNIS: são as que mais mudam o tempo de contribuição."}
