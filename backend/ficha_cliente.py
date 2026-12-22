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
    ("ctc", "CTC (Certidão de Tempo de Contribuição)", False, "certificate-outline"),
    ("dtc", "DTC (Declaração de Tempo de Contribuição)", False, "file-certificate-outline"),
    ("dts", "DTS (Declaração de Tempo de Serviço)", False, "file-clock-outline"),
    ("procuracao_ecac", "Procuração eletrônica (e-CAC)", False, "shield-key-outline"),
    ("fiscal", "Notas fiscais e recibos (PDF e XML)", False, "receipt"),
    ("cadunico", "Folha resumo do CadÚnico (BPC)", False, "account-group-outline"),
    ("renda", "Comprovantes de renda da família (BPC)", False, "cash-multiple"),
    ("receitas", "Receitas e notas de gastos com saúde (BPC)", False, "pill"),
    ("certidao_obito", "Certidão de óbito (pensão)", False, "file-cross-outline"),
    ("certidoes_familia", "Certidões de casamento e nascimento (pensão)", False, "account-heart-outline"),
    ("uniao_estavel", "Provas de união estável (pensão)", False, "ring"),
    ("dependencia", "Provas de dependência econômica (pensão)", False, "hand-heart-outline"),
    ("extrato_pagamento", "Histórico de créditos do benefício (HISCRE)", False, "cash-check"),
    ("whatsapp", "Recebidos pelo WhatsApp", False, "whatsapp"),  # dez/2026: arquivos das conversas entram sozinhos aqui; o escritório reclassifica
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
    '{"nome":"nome do segurado","nascimento":"dd/mm/aaaa","cpf":"só números","vinculos":[{"empregador":"","cnpj":"","inicio":"dd/mm/aaaa","fim":"dd/mm/aaaa ou vazio","indicadores":["PEXT"],'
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


def aplicar_ajustes(leitura: dict, aj: dict | None) -> dict:
    """Análise mista: sobre a leitura automática do CNIS, aplica o que o usuário corrigiu, tirou ou incluiu (mantém os ids)."""
    if not aj:
        return leitura
    ed, rem = {str(k): v for k, v in (aj.get("editados") or {}).items()}, {str(x) for x in aj.get("removidos") or []}
    vs = []
    for i, v in enumerate((leitura or {}).get("vinculos") or []):
        if str(i) in rem:
            vs.append({"inicio": None})  # tirado pelo usuário: não conta (o id dos outros não muda)
        elif str(i) in ed:
            e = ed[str(i)]
            vs.append({**v, **{k: e[k] for k in ("empregador", "inicio", "fim") if k in e}, "origem": "editado"})
        else:
            vs.append(v)
    vs += [{"empregador": x.get("empregador") or "Vínculo incluído", "inicio": x.get("inicio"), "fim": x.get("fim") or "", "remuneracoes": [], "origem": "manual"}
           for x in aj.get("incluidos") or []]
    for k, mudas in (aj.get("remuneracoes") or {}).items():  # remunerações corrigidas ou incluídas à mão, mês a mês
        i = int(k)
        if i >= len(vs) or not vs[i].get("inicio"):
            continue
        atuais = {str(r.get("competencia")): r for r in vs[i].get("remuneracoes") or [] if isinstance(r, dict)}
        for comp, val in mudas.items():
            if val is None:
                atuais.pop(comp, None)
            else:
                atuais[comp] = {"competencia": comp, "valor": float(val), "indicadores": ["AJUSTE-MANUAL"]}
        vs[i] = {**vs[i], "remuneracoes": list(atuais.values())}
    return {**(leitura or {}), "vinculos": vs}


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
        nao_conta = set()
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
                if c >= (2019, 11):
                    nao_conta.add(c)  # depois da Reforma, mês abaixo do mínimo só conta com complemento
            linhas.append({"competencia": f"{c[1]:02d}/{c[0]}", "valor": val, "status": st, "minimo": mn, "indicadores": ri})
        pend, acoes = [], []
        if any(x.startswith(("PEXT", "AEXT", "PREM-EXT")) for x in ind):
            pend.append({"sigla": "PEXT", "texto": "Vínculo ou remuneração extemporânea: o INSS só conta com prova."})
            acoes += ["Anexar CTPS (página do contrato e da baixa)", "Solicitar acerto de vínculo no Meu INSS"]
        if not fim and not ult:
            pend.append({"sigla": "Data fim ausente", "texto": "O extrato não mostra a saída nem salários: é preciso comprovar o período."})
            acoes += ["Anexar extrato do FGTS ou termo de rescisão", "Solicitar acerto de vínculo no Meu INSS"]
        elif not fim and v.get("empregador") and "contribuinte" not in str(v.get("empregador")).lower():
            fe = date(ult[0], ult[1], 1).strftime("%d/%m/%Y")
            pend.append({"sigla": "Data fim ausente", "texto": f"Sem data de saída no CNIS: o app considerou o fim em {fe}, dia 1º do mês da última remuneração. "
                         "Se trabalhou depois disso, comprove a rescisão."})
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
        todos |= set(meses) - nao_conta
        status = "ok" if not pend or i in reg else ("erro" if abaixo_pos or (not fim and not ult) else "alerta")
        vals = [x["valor"] for x in linhas if x["valor"] and x["status"] == "ok"]
        vs.append({"id": i, "origem": v.get("origem") or "cnis", "empregador": str(v.get("empregador") or "Empregador não identificado")[:120], "cnpj": str(v.get("cnpj") or "")[:20],
                   "inicio": ini.isoformat(), "fim": fim.isoformat() if fim else None,
                   "fim_estimado": date(ult[0], ult[1], 1).isoformat() if not fim and ult else None, "indicadores": ind, "tempo": _txt(len(meses)), "meses": len(meses),
                   "status": status, "regularizado": i in reg, "pendencias": pend, "acoes": list(dict.fromkeys(acoes)),
                   "media": round(sum(vals) / len(vals), 2) if vals else None, "pedido": _pedido(v, ini, fim, pend) if pend and i not in reg else None, "remuneracoes": linhas[::-1],
                   "contagem": {"pendencia": sum(1 for x in linhas if x["status"] not in ("ok", "antes_1994")), "ok": sum(1 for x in linhas if x["status"] == "ok")}})
    vs.sort(key=lambda x: x["inicio"], reverse=True)
    return {"vinculos": vs, "tempo_total": _txt(len(todos)), "pendencias": sum(1 for x in vs if x["status"] != "ok"),
            "nascimento": (leitura or {}).get("nascimento") or None,
            "tc_meses": len(todos), "tc_ec_meses": sum(1 for c in todos if c <= (2019, 11)), "tc98_meses": sum(1 for c in todos if c <= (1998, 12))}


def _pedido(v: dict, ini: date, fim, pend: list) -> str:
    """Texto pronto para o Meu INSS > 'Atualização de vínculos e remunerações', conforme as pendências do vínculo."""
    emp, cnpj = str(v.get("empregador") or "(empresa)"), str(v.get("cnpj") or "").strip()
    per = f"de {ini.strftime('%d/%m/%Y')} a {fim.strftime('%d/%m/%Y') if fim else '(data da saída)'}"
    sig = {p["sigla"] for p in pend}
    pede = []
    if "PEXT" in sig:
        pede.append("a validação do vínculo e das remunerações marcados como extemporâneos (indicador PEXT)")
    if "Data fim ausente" in sig:
        pede.append("a inclusão da data de saída do vínculo")
    if "Sem contribuição" in sig or "Sem remunerações" in sig:
        pede.append("a inclusão das remunerações que faltam no período")
    if "PREC-MENOR-MIN" in sig:
        pede.append("a revisão das remunerações abaixo do mínimo (ou a orientação para complementar a contribuição)")
    docs = "carteira de trabalho (contrato e baixa), termo de rescisão, extrato do FGTS e holerites"
    return (f"Solicito {', '.join(pede) or 'o acerto do vínculo'} com a empresa {emp}" + (f" (CNPJ {cnpj})" if cnpj else "") + f", {per}, conforme os documentos anexos ({docs}), "
            "com o cômputo do tempo e das remunerações no CNIS (Decreto 3.048/1999, art. 19; IN PRES/INSS 128/2022).")


def relatorio(cliente: str, a: dict) -> dict:
    """Dados para o PDF de pendências (mesmo formato do relatório dos serviços)."""
    pend = [v for v in a["vinculos"] if v["status"] != "ok"]
    achados = [{"nivel": "erro" if v["status"] == "erro" else "alerta", "texto": f"{v['empregador']} ({v['inicio'][8:]}/{v['inicio'][5:7]}/{v['inicio'][:4]}): " + "; ".join(p["texto"].rstrip(".") for p in v["pendencias"]) + "."} for v in pend]
    achados += [{"nivel": "ok", "texto": f"{v['empregador']}: " + ("regularizado." if v["regularizado"] else "vínculo regular.")} for v in a["vinculos"] if v["status"] == "ok"]
    blocos = [{"titulo": f"Ações para regularizar: {v['empregador']}", "itens": [{"rotulo": f"{k}.", "valor": x} for k, x in enumerate(v["acoes"], 1)] +
               ([{"rotulo": "Pedido pronto para o Meu INSS", "valor": v["pedido"]}] if v.get("pedido") else [])} for v in pend if v["acoes"]]
    linhas = [[v["empregador"], f"{v['inicio'][8:]}/{v['inicio'][5:7]}/{v['inicio'][:4]}", (f"{v['fim'][8:]}/{v['fim'][5:7]}/{v['fim'][:4]}" if v["fim"] else "sem saída"), v["tempo"],
               {"ok": "Regular", "alerta": "Atenção", "erro": "Pendência grave"}[v["status"]], ", ".join(p["sigla"] for p in v["pendencias"]) or "-"] for v in a["vinculos"]]
    lt = [{"periodo": f"{str(v.get('inicio') or '')[-4:]}–{str(v.get('fim') or 'atual')[-4:]}", "titulo": str(v.get("empregador") or "")[:28],
           "nota": {"ok": "Regular", "alerta": "Atenção", "erro": "Pendência grave"}.get(v["status"], ""), "cor": {"ok": "verde", "alerta": "laranja", "erro": "vermelho"}.get(v["status"])}
          for v in a["vinculos"][-5:]]
    return {"titulo": "Pendências do CNIS", "subtitulo": "Auditoria dos vínculos do CNIS: datas, indicadores e o que regularizar antes do pedido.", "linha_tempo": lt, "resumo": [{"rotulo": "Tempo total", "valor": a["tempo_total"]}, {"rotulo": "Vínculos", "valor": str(len(a["vinculos"]))},
                                                       {"rotulo": "Com pendência", "valor": str(len(pend))}, {"rotulo": "Regulares", "valor": str(len(a["vinculos"]) - len(pend))}],
            "achados": achados, "blocos": blocos, "tabela": {"titulo": "Linha do tempo dos vínculos", "colunas": ["Vínculo", "Início", "Fim", "Tempo", "Situação", "Indicadores"], "linhas": linhas},
            "roteiro": [{"onde": "Meu INSS", "texto": "Entre em 'Atualização de vínculos e remunerações', escolha o vínculo, cole o pedido pronto e anexe os documentos de cada um."},
                        {"onde": "Acompanhamento", "texto": "Confira o andamento em 'Consultar pedidos'; se o INSS pedir mais documentos (exigência), responda no prazo."}],
            "base_legal": ["Decreto 3.048/1999, art. 19", "IN PRES/INSS 128/2022", "Portaria DIRBEN/INSS 990/2022 (Livro I)", "EC 103/2019, art. 29"],
            "documentos_enviados": a.get("documentos_enviados") or [],
            "aviso": "Relatório feito com a leitura do CNIS enviado. Confira os dados com o extrato original antes de pedir o acerto."}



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
