"""Ficha do cliente do escritório: checklist de documentos e linha do tempo do CNIS (vínculos e remunerações mês a mês)."""
from datetime import date

CHECKLIST = [
    ("cnis", "CNIS (Extrato Previdenciário)", True, "file-document-outline"),
    ("ctps", "Carteira de Trabalho (CTPS)", True, "card-account-details-outline"),
    ("rg_cpf", "Documento com foto e CPF", True, "badge-account-outline"),
    ("residencia", "Comprovante de residência", True, "home-outline"),
    ("procuracao", "Procuração e contrato", True, "draw-pen"),
    ("ppp", "PPP (Perfil Profissiográfico)", False, "hard-hat"),
    ("ltcat", "LTCAT (Laudo Técnico)", False, "clipboard-alert-outline"),
    ("laudos", "Laudos médicos e exames", False, "folder-heart-outline"),
]
KINDS = {k for k, *_ in CHECKLIST}

# salário mínimo nacional: (início ano, mês) -> valor
_SM = [((1994, 7), 64.79), ((1994, 9), 70.0), ((1995, 5), 100.0), ((1996, 5), 112.0), ((1997, 5), 120.0), ((1998, 5), 130.0), ((1999, 5), 136.0),
       ((2000, 4), 151.0), ((2001, 4), 180.0), ((2002, 4), 200.0), ((2003, 4), 240.0), ((2004, 5), 260.0), ((2005, 5), 300.0), ((2006, 4), 350.0),
       ((2007, 4), 380.0), ((2008, 3), 415.0), ((2009, 2), 465.0), ((2010, 1), 510.0), ((2011, 1), 540.0), ((2011, 3), 545.0), ((2012, 1), 622.0),
       ((2013, 1), 678.0), ((2014, 1), 724.0), ((2015, 1), 788.0), ((2016, 1), 880.0), ((2017, 1), 937.0), ((2018, 1), 954.0), ((2019, 1), 998.0),
       ((2020, 1), 1039.0), ((2020, 2), 1045.0), ((2021, 1), 1100.0), ((2022, 1), 1212.0), ((2023, 1), 1302.0), ((2023, 5), 1320.0), ((2024, 1), 1412.0),
       ((2025, 1), 1518.0), ((2026, 1), 1621.0)]

PROMPT_CNIS = (
    "Você lê o CNIS (extrato previdenciário do INSS). Responda SOMENTE JSON, sem comentários: "
    '{"nascimento":"dd/mm/aaaa","vinculos":[{"empregador":"","cnpj":"","inicio":"dd/mm/aaaa","fim":"dd/mm/aaaa ou vazio","indicadores":["PEXT"],'
    '"remuneracoes":[{"competencia":"mm/aaaa","valor":0.0,"indicadores":[]}]}]}. '
    "Um item por vínculo ou período de contribuição (contribuinte individual, MEI ou facultativo entram com empregador 'Contribuinte individual'). "
    "Em 'indicadores' copie as siglas que o extrato mostra no vínculo (ex.: PEXT, AEXT-VI, IREM-INDPEND, PADM-EMPR) e em cada remuneração as siglas da competência "
    "(ex.: PREC-MENOR-MIN, IREC-LC123). Liste TODAS as competências de remuneração de cada vínculo, valor em reais (número com ponto decimal). Não invente.")


def sm_de(y: int, m: int) -> float | None:
    v = None
    for ini, val in _SM:
        if (y, m) >= ini:
            v = val
    return v


def _d(s):
    s = str(s or "").strip()
    try:
        if len(s) == 10 and s[2] == "/":
            return date(int(s[6:]), int(s[3:5]), int(s[:2]))
        if len(s) == 10 and s[4] == "-":
            return date.fromisoformat(s)
    except ValueError:
        return None
    return None


def _comp(c: str):
    c = str(c or "").strip()
    if len(c) == 6 and c[1] == "/":
        c = "0" + c
    if len(c) == 7 and c[2] == "/" and c[:2].isdigit() and c[3:].isdigit() and 1 <= int(c[:2]) <= 12:
        return int(c[3:]), int(c[:2])
    return None


def _meses(ini: date, fim: date) -> list:
    out, y, m = [], ini.year, ini.month
    while (y, m) <= (fim.year, fim.month):
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _txt(n: int) -> str:
    a, m = divmod(max(0, n), 12)
    return (f"{a}a " if a else "") + f"{m}m"


def analisar(leitura: dict, hoje: date, regularizados: list | None = None) -> dict:
    """Linha do tempo: cada vínculo com cor (ok, alerta, erro), pendências, ações e remunerações mês a mês."""
    reg = set(regularizados or [])
    vs, todos = [], set()
    for i, v in enumerate((leitura or {}).get("vinculos") or []):
        if not isinstance(v, dict):
            continue
        ini, fim = _d(v.get("inicio")), _d(v.get("fim"))
        if not ini:
            continue
        rems = {}
        for r in v.get("remuneracoes") or []:
            c = _comp((r or {}).get("competencia")) if isinstance(r, dict) else None
            if c:
                try:
                    val = float(r.get("valor") or 0)
                except (TypeError, ValueError):
                    val = 0.0
                rems[c] = (val, [str(x)[:30] for x in (r.get("indicadores") or []) if x][:6])
        ult = max(rems) if rems else None
        fim_c = fim or (date(ult[0], ult[1], 1) if ult else None) or ini
        fim_c = min(fim_c, hoje)
        meses = _meses(ini, fim_c) if fim_c >= ini else [(ini.year, ini.month)]
        todos |= set(meses)
        ind = [str(x).upper()[:30] for x in (v.get("indicadores") or []) if x][:8]
        linhas, sem, abaixo, abaixo_pos = [], 0, 0, 0
        for k, c in enumerate(meses):
            val, ri = rems.get(c, (None, []))
            borda = k == 0 or k == len(meses) - 1  # mês de entrada/saída pode ser proporcional
            mn = sm_de(*c)
            if c < (1994, 7):
                st = "ok" if val else "antes_1994"
            elif val is None or val <= 0:
                st = "sem_contribuicao" if rems else "sem_remuneracao_no_extrato"
            elif any("MENOR-MIN" in x.upper() for x in ri) or (mn and val < mn * 0.99 and not borda):
                st = "abaixo_minimo"
            else:
                st = "ok"
            if st == "sem_contribuicao" and not borda:
                sem += 1
            if st == "abaixo_minimo":
                abaixo += 1
                abaixo_pos += c >= (2019, 11)
            linhas.append({"competencia": f"{c[1]:02d}/{c[0]}", "valor": val, "status": st, "minimo": mn, "indicadores": ri})
        pend, acoes = [], []
        if any(x.startswith(("PEXT", "AEXT", "PREM-EXT")) for x in ind):
            pend.append({"sigla": "PEXT", "texto": "Vínculo ou remuneração extemporânea: o INSS só conta com prova."})
            acoes += ["Anexar CTPS (página do contrato e da baixa)", "Solicitar acerto de vínculo no Meu INSS"]
        if not fim and not ult:
            pend.append({"sigla": "Data fim ausente", "texto": "O extrato não mostra a saída nem salários: é preciso comprovar o período."})
            acoes += ["Anexar extrato do FGTS ou termo de rescisão", "Solicitar acerto de vínculo no Meu INSS"]
        elif not fim and v.get("empregador") and "contribuinte" not in str(v.get("empregador")).lower():
            pend.append({"sigla": "Data fim ausente", "texto": "Sem data de saída no CNIS: o INSS considera até a última remuneração. Comprove a rescisão."})
            acoes += ["Anexar CTPS com a baixa ou termo de rescisão"]
        if not rems and ini >= date(1994, 7, 1):
            pend.append({"sigla": "Sem remunerações", "texto": "O vínculo aparece sem salários no extrato: a média pode sair menor."})
            acoes += ["Anexar contracheques ou a relação de salários da empresa"]
        if sem:
            pend.append({"sigla": "Sem contribuição", "texto": f"{sem} mês(es) do período sem contribuição no extrato."})
            acoes += ["Anexar contracheques ou a relação de salários dos meses faltantes"]
        if abaixo:
            pend.append({"sigla": "PREC-MENOR-MIN", "texto": f"{abaixo} mês(es) com recolhimento abaixo do mínimo" +
                         (f"; {abaixo_pos} depois de 13/11/2019 não contam como tempo sem complemento (EC 103/2019, art. 29)." if abaixo_pos else ".")})
            acoes += ["Complementar a contribuição até o mínimo (DARF/GPS complementar) ou agrupar competências"]
        status = "ok" if not pend or i in reg else ("erro" if abaixo_pos or (not fim and not ult) else "alerta")
        vals = [x["valor"] for x in linhas if x["valor"] and x["status"] == "ok"]
        vs.append({"id": i, "empregador": str(v.get("empregador") or "Empregador não identificado")[:120], "cnpj": str(v.get("cnpj") or "")[:20],
                   "inicio": ini.isoformat(), "fim": fim.isoformat() if fim else None, "indicadores": ind, "tempo": _txt(len(meses)), "meses": len(meses),
                   "status": status, "regularizado": i in reg, "pendencias": pend, "acoes": list(dict.fromkeys(acoes)),
                   "media": round(sum(vals) / len(vals), 2) if vals else None, "remuneracoes": linhas[::-1],
                   "contagem": {"pendencia": sum(1 for x in linhas if x["status"] not in ("ok", "antes_1994")), "ok": sum(1 for x in linhas if x["status"] == "ok")}})
    vs.sort(key=lambda x: x["inicio"], reverse=True)
    return {"vinculos": vs, "tempo_total": _txt(len(todos)), "pendencias": sum(1 for x in vs if x["status"] != "ok"),
            "nascimento": (leitura or {}).get("nascimento") or None}


def checklist(docs: list, cnis_ok: bool) -> dict:
    out = []
    for k, nome, obrig, icon in CHECKLIST:
        arq = [d for d in docs if d.get("kind") == k]
        st = "pendente"
        if arq:
            st = "validado" if (k == "cnis" and cnis_ok) else "ilegivel" if all(d.get("problema") == "ilegivel" for d in arq) else "enviado"
        out.append({"kind": k, "nome": nome + ("" if obrig else " (se houver)"), "obrigatorio": obrig, "icone": icon, "status": st,
                    "arquivos": [{"doc_id": d["doc_id"], "filename": d.get("filename"), "created_at": d.get("created_at")} for d in arq]})
    obr = [x for x in out if x["obrigatorio"]]
    feitos = sum(1 for x in out if x["status"] in ("enviado", "validado"))
    total = len(obr) + sum(1 for x in out if not x["obrigatorio"] and x["arquivos"])
    return {"itens": out, "feitos": feitos, "total": total, "pct": round(100 * feitos / total) if total else 0}
