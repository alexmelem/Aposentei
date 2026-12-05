"""Saúde da base (Documento Mestre, abas 22_revisao_banco e 23_divergencia_banco): revisão automática AL-xx sobre a base
carregada, pendências de preenchimento e divergências. Nenhuma checagem altera a base: ela só aponta e bloqueia a citação."""
import re
from datetime import date

import base_curada as _bc

_NUM = re.compile(r"\b(?:art(?:igo)?\.?\s*\d+|s[úu]mula\s*\d+|tema\s+\d+|lei\s+n?[ºo°.]*\s*\d)", re.I)


def _vazio(v) -> bool:
    return _bc._vazio(str(v or ""))


def _data(v):
    try:
        d, m, a = [int(x) for x in re.split(r"[/-]", str(v))[:3]]
        return date(a, m, d) if a > 31 else date(d, m, a)
    except Exception:
        return None


def revisar(base: dict, hoje: date | None = None) -> dict:
    hoje = hoje or date.today()
    atos = {a["codigo"]: a for a in base["atos"]}
    teses, sem, pontos, ind = base["teses"], base.get("sementes") or [], base.get("pontos") or [], base.get("indice") or []
    conhecidos = {t["codigo"] for t in teses} | {s["codigo"] for s in sem} | {i["codigo"] for i in ind} | {d["codigo"] for d in base.get("defensivas") or []}
    V = []

    def chk(cod, o_que, sev, acao, achados):
        V.append({"codigo": cod, "o_que_verifica": o_que, "severidade": sev, "acao": acao, "achados": achados[:60], "total": len(achados),
                  "confere": not achados})
    chk("AL-01", "Tese em produção com enunciado vazio ou marcador", "BLOQUEANTE", "Bloquear a publicação da tese e manter no modo degradado",
        [{"registro": t["codigo"], "encontrado": t.get("enunciado") or "vazio", "esperado": "enunciado literal"} for t in teses if t.get("status") == "ENUNCIADA" and _vazio(t.get("enunciado"))])
    chk("AL-02", "Tese enunciada sem ato de fundamento", "BLOQUEANTE", "Bloquear citação e abrir pendência de curadoria",
        [{"registro": t["codigo"], "encontrado": "sem ato", "esperado": "código AT-xx"} for t in teses if t.get("status") == "ENUNCIADA" and _vazio(t.get("ato_fundamento"))])
    chk("AL-03", "Ato publicado sem número, data, vigência ou fonte", "BLOQUEANTE", "Retirar o ato da lista citável e abrir pendência",
        [{"registro": a["codigo"], "encontrado": ", ".join(k for k in ("numero", "data", "vigencia_inicio", "fonte") if _vazio(a.get(k))), "esperado": "todos preenchidos"}
         for a in base["atos"] if a.get("status") == "PUBLICADO" and any(_vazio(a.get(k)) for k in ("numero", "data", "vigencia_inicio", "fonte"))])
    chk("AL-04", "Ato com vigência encerrada antes de hoje", "BLOQUEANTE", "Suspender as teses que dependem desse ato",
        [{"registro": a["codigo"], "encontrado": a.get("vigencia_fim"), "esperado": "vigente"} for a in base["atos"]
         if _data(a.get("vigencia_fim")) and _data(a.get("vigencia_fim")) < hoje])
    chk("AL-05", "Tese suspensa ou revogada", "ALERTA", "Declarar a indisponibilidade na saída e nunca indicar",
        [{"registro": i["codigo"], "encontrado": f"{i.get('estado_tese')} / {i.get('estado_ficha')}", "esperado": "aceita"} for i in ind if i["codigo"] in _bc.fora_de_uso(base)]
        + [{"registro": t["codigo"], "encontrado": t.get("status"), "esperado": "ativa"} for t in teses if t.get("status") == "SUSPENSA"])
    chk("AL-11", "Registro publicado sem curador identificado", "ALERTA", "Recusar a publicação e pedir o nome do responsável",
        [{"registro": a["codigo"], "encontrado": "sem curador", "esperado": "nome"} for a in base["atos"] if a.get("status") == "PUBLICADO" and _vazio(a.get("curador"))]
        + [{"registro": t["codigo"], "encontrado": "sem curador", "esperado": "nome"} for t in teses if t.get("status") == "ENUNCIADA" and _vazio(t.get("curador"))])
    al14 = []
    for p in pontos:
        cods = [c.strip() for c in (p.get("teses_vinculadas") or "").split(";") if c.strip()]
        if len(cods) < 2:
            al14.append({"registro": p["codigo"], "encontrado": f"{len(cods)} tese(s)", "esperado": "duas ou mais"})
        al14 += [{"registro": p["codigo"], "encontrado": f"tese {c} inexistente", "esperado": "código da base"} for c in cods if c not in conhecidos]
    chk("AL-14", "Ponto de recurso com menos de duas teses vinculadas ou tese inexistente", "BLOQUEANTE", "Bloquear a publicação do ponto e abrir pendência", al14)
    chk("RIA-31", "Semente com número de artigo, súmula, tema ou lei", "BLOQUEANTE", "Retirar o número: semente indica e não fundamenta",
        [{"registro": s["codigo"], "encontrado": m.group(0), "esperado": "sem número"} for s in sem
         for m in [_NUM.search(" ".join(str(s.get(k) or "") for k in ("titulo_semente", "pergunta_que_responde", "o_que_nao_afirma", "quando_indicar")))] if m])
    dup = []
    for lista in ([t["codigo"] for t in teses], [a["codigo"] for a in base["atos"]], [i["codigo"] for i in ind], [x["codigo"] for x in sem]):
        vistos = set()
        for c in lista:
            (dup.append({"registro": c, "encontrado": "repetido", "esperado": "único"}) if c in vistos else vistos.add(c))
    chk("AL-15", "Código repetido na base ou no índice", "BLOQUEANTE", "Corrigir o código antes de publicar", dup)
    if ind:
        chk("AL-16", "Ponto ou semente sem ficha no índice mestre", "ALERTA", "Registrar a ficha no índice mestre",
            [{"registro": s["codigo"], "encontrado": "fora do índice", "esperado": "ficha registrada"} for s in sem if s["codigo"] not in {i["codigo"] for i in ind}])

    pend = {"atos": [{"codigo": a["codigo"], "o_que": f"{a.get('tipo')} {a.get('numero') or ''}".strip(), "faltam": [k for k in ("numero", "data", "vigencia_inicio", "fonte", "curador") if _vazio(a.get(k))]}
                     for a in base["atos"] if not _bc.ato_publicado(a)],
            "teses": [{"codigo": t["codigo"], "o_que": t.get("titulo"), "faltam": [k for k in ("enunciado", "requisitos", "ato_fundamento", "curador") if _vazio(t.get(k))]}
                      for t in teses if not _bc.tese_enunciada(t, atos)],
            "fichas": [{"codigo": i["codigo"], "o_que": i.get("tese"), "faltam": ["revisão nominal da ficha"]} for i in ind if i.get("estado_ficha") == "PROPOSTA_PENDENTE_REVISAO"],
            "pontos": [{"codigo": p["codigo"], "o_que": p.get("ponto"), "faltam": [k for k in ("responsavel",) if _vazio(p.get(k)) or str(p.get(k)).upper() == "A DEFINIR"]}
                       for p in pontos if _vazio(p.get("responsavel")) or str(p.get("responsavel")).upper() == "A DEFINIR"]}
    bloq = {a["registro"] for v in V if v["severidade"] == "BLOQUEANTE" for a in v["achados"]}
    return {"verificacoes": V, "pendencias": pend, "bloqueados": sorted(bloq),
            "resumo": {"bloqueantes": sum(v["total"] for v in V if v["severidade"] == "BLOQUEANTE"), "alertas": sum(v["total"] for v in V if v["severidade"] == "ALERTA"),
                       "confere": all(v["confere"] for v in V if v["severidade"] == "BLOQUEANTE")}}
