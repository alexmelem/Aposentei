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
    "sem_fim": ("O CNIS não tem data de saída para um vínculo que já terminou. Até o acerto, o tempo conta só até a última contribuição que aparece no CNIS.",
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
    mm = re.fullmatch(r"(\d{2})/(\d{4})", v)  # competência (mês/ano) da última contribuição
    try:
        if mm:
            return date(int(mm[2]), int(mm[1]), 1)
        return date(int(m[3]), int(m[2]), int(m[1])) if m else date.fromisoformat(v[:10])
    except ValueError:
        return None


AVISO_FIM_ESTIMADO = ("O CNIS não mostra a data de saída deste vínculo. O app considerou como fim o dia 1º do mês da última remuneração "
                      "({fim}). Se você trabalhou depois disso, envie o termo de rescisão ou o extrato do FGTS (ou a carteira com a baixa, se ainda não enviou) e peça o acerto no Meu INSS.")


def fim_pela_ultima(ultima) -> date | None:
    """Vínculo sem data de saída: o fim é o dia 1º do mês da última remuneração do próprio vínculo."""
    u = _d(ultima)
    return u.replace(day=1) if u else None


def ler_linhas(txt: str) -> list:
    """Uma linha por vínculo: Empregador; entrada; saída (vazia = em aberto); última contribuição (opcional, só no CNIS)."""
    out = []
    for ln in (txt or "").splitlines():
        p = [x.strip() for x in re.split(r"[;|\t]", ln)]
        if len(p) >= 2 and p[0] and _d(p[1]):
            out.append({"empregador": p[0][:120], "inicio": _d(p[1]).isoformat(), "fim": (_d(p[2]).isoformat() if len(p) > 2 and _d(p[2]) else None),
                        "ultima": (_d(p[3]).isoformat() if len(p) > 3 and _d(p[3]) else None)})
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
        if fa and not fb:  # sem saída no CNIS: vale até a última contribuição; o que passa dela é tempo a acertar
            ult = fim_pela_ultima(b.get("ultima"))
            itens.append({"tipo": "sem_fim", "empregador": a["empregador"], "ctps": a, "cnis": b,
                          "impacto_meses": max(0, (fa.year - ult.year) * 12 + fa.month - ult.month) if ult and fa > ult else None})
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
        if x["tipo"] == "ausente_cnis":
            x["impacto_meses"] = max(0, (fim.year - _d(ref["inicio"]).year) * 12 + fim.month - _d(ref["inicio"]).month)
        else:
            x.setdefault("impacto_meses", None)
    ordem = {"ausente_cnis": 0, "sem_fim": 1, "inicio": 2, "fim": 3, "ausente_ctps": 4}
    itens.sort(key=lambda x: (ordem[x["tipo"]], -(x["impacto_meses"] or 0)))
    return {"divergencias": itens, "conferidos": len(ctps), "no_cnis": len(cnis), "sem_divergencia": not itens,
            "resumo": "Nenhuma divergência acima de 30 dias." if not itens else f"{len(itens)} divergência(s) para corrigir. Comece pelas que faltam no CNIS: são as que mais mudam o tempo de contribuição."}


PEDIDO = {"ausente_cnis": "incluir o vínculo de {ci} a {cf}, que está registrado na Carteira de Trabalho e não consta no CNIS",
          "sem_fim": "registrar a data de saída em {cf}, conforme a baixa na Carteira de Trabalho (no CNIS o vínculo está sem data de saída)",
          "inicio": "corrigir a data de início para {ci}, conforme a Carteira de Trabalho (no CNIS consta {ni})",
          "fim": "corrigir a data de saída para {cf}, conforme a Carteira de Trabalho (no CNIS consta {nf})"}


def _br(iso):
    return "-".join(reversed(iso.split("-"))).replace("-", "/") if iso else "(em aberto)"


def _meses(v, hoje: date) -> int:
    a = _d((v or {}).get("inicio"))
    if not a:
        return 0
    b = min(_d(v.get("fim")) or fim_pela_ultima(v.get("ultima")) or hoje, hoje)
    return max(0, (b.year - a.year) * 12 + b.month - a.month + 1)


def favoravel(x: dict, hoje: date) -> bool:
    """A divergência é a favor do segurado quando a carteira dá mais tempo que o CNIS (vínculo que falta, início antes, saída depois, saída ausente)."""
    if x["tipo"] == "ausente_cnis":
        return True
    if x["tipo"] == "sem_fim":
        return bool(x.get("impacto_meses"))
    ct, cn = x.get("ctps") or {}, x.get("cnis") or {}
    if x["tipo"] == "inicio":
        return bool(_d(ct.get("inicio")) and _d(cn.get("inicio")) and _d(ct["inicio"]) < _d(cn["inicio"]))
    if x["tipo"] == "fim":
        return bool(_d(ct.get("fim")) and _d(cn.get("fim")) and _d(ct["fim"]) > _d(cn["fim"]))
    return _meses(ct, hoje) > _meses(cn, hoje)


def requerimento(nome: str, cpf: str, divergencias: list, hoje: date) -> dict:
    """Requerimento ao INSS para incluir ou corrigir vínculos no CNIS (Lei 8.213/91, art. 29-A, § 2º). 'Só no CNIS' não entra: é conferência do segurado."""
    # só pede ao INSS o acerto que melhora o resultado do segurado (mais tempo ou mais competências); o que reduziria fica de fora
    itens = [x for x in divergencias if x["tipo"] == "guia_ausente_cnis" or (x["tipo"] in PEDIDO and favoravel(x, hoje))]
    linhas = []
    for i, x in enumerate(itens, 1):
        if x["tipo"] == "guia_ausente_cnis":  # recolhimento próprio (GPS) que não entrou no CNIS
            linhas.append(f"{i}. Contribuições pagas por guia (GPS): incluir no CNIS as competências {', '.join(x['competencias'])}, conforme as guias pagas anexas.")
            continue
        ct, cn = x.get("ctps") or {}, x.get("cnis") or {}
        linhas.append(f"{i}. {x['empregador']}: " + PEDIDO[x["tipo"]].format(ci=_br(ct.get("inicio")), cf=_br(ct.get("fim")), ni=_br(cn.get("inicio")), nf=_br(cn.get("fim"))) + ".")
    paras = ["Ao Instituto Nacional do Seguro Social (INSS)", "",
             f"Requerente: {nome or '____________________'}, CPF {cpf or '____________________'}.", "",
             "Assunto: inclusão e acerto de vínculos e remunerações no CNIS.", "",
             "Com base no art. 29-A, § 2º, da Lei nº 8.213/1991, que garante ao segurado pedir, a qualquer momento, a inclusão, a exclusão ou a correção "
             "das informações do Cadastro Nacional de Informações Sociais (CNIS), com a apresentação dos documentos que as comprovam, venho requerer:", ""] + linhas + ["",
             "Peço também que os períodos acima sejam contados no meu tempo de contribuição e na carência e que, se algum documento for considerado "
             "insuficiente, seja aberta exigência para que eu possa completar a prova antes de qualquer decisão.", "",
             "Documentos anexos: " + ", ".join(([DOCS] if any(x["tipo"] != "guia_ausente_cnis" for x in itens) else []) + (["guias de pagamento (GPS) com o comprovante de pagamento"] if any(x["tipo"] == "guia_ausente_cnis" for x in itens) else [])) + ".", "",
             f"Local e data: ______________________, {hoje.strftime('%d/%m/%Y')}.", "", "Assinatura: __________________________________________"]
    como = ["Entre no Meu INSS (site ou aplicativo) com a sua conta gov.br.",
            "Toque em “Novo pedido” e procure por “Atualizar vínculos e remunerações”.",
            "Anexe este requerimento assinado e as fotos ou PDFs dos documentos de cada vínculo.",
            "Guarde o número do protocolo e acompanhe em “Consultar pedidos”. Se o INSS pedir mais documentos (exigência), você tem 30 dias para responder."]
    return {"itens": len(itens), "paragrafos": paras, "como_protocolar": como,
            "vazio": not itens, "aviso": "Nenhuma divergência para pedir correção." if not itens else None}
