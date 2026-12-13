"""Leitura do CNIS (extrato do Meu INSS) direto do texto do PDF, sem IA: vínculos (início, fim, última remuneração,
indicadores) e TODAS as competências (remuneração ou salário de contribuição, com as siglas). Serve para extratos
longos, que a IA lia pela metade. Se o texto não tiver o formato do extrato, devolve None e a leitura segue com a IA."""
import re

_NIT = r"\d{3}\.\d{5}\.\d{2}-\d"
_DOC = r"\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2}|\d{2}\.\d{3}\.\d{5}/\d{2}|\d{3}\.\d{3}\.\d{3}-\d{2}"  # CNPJ, CEI ou CPF do empregador
_TIPOS = ("Empregado ou Agente Público", "Empregado ou Agente", "Empregado Doméstico", "Contribuinte Individual", "Autônomo", "Facultativo",
          "Segurado Especial", "Trabalhador Avulso", "Empresário", "Equiparado", "Benefício")
_ROW = re.compile(rf"^\s*(\d{{1,3}})\s+({_NIT})\s+(.*)$")
_DATA = re.compile(r"\b(\d{2}/\d{2}/\d{4})\b")
_COMP = re.compile(r"(?<![\d/])(\d{2}/\d{4})(?![\d/])")
_SIGLA = re.compile(r"^[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+$|^P[A-Z]{2,}$|^I[A-Z]{2,}$")
# competência [data pgto  contribuição] valor  [siglas]
_ITEM = re.compile(r"(?<![\d/])(\d{2}/\d{4})\s+(?:(\d{2}/\d{2}/\d{4})\s+([\d.]+,\d{2})\s+)?([\d.]+,\d{2})((?:\s+[A-Z][A-Z0-9]*(?:-[A-Z0-9]+)+)*)")


_AGRUP = re.compile(r"^\s*(\d{2}/\d{4})\s+(?:\d{2}\.\d{3}\.\d{3}(?:/\d{4}-\d{2})?\s+|\d{2}\.\d{3}\.\d{5}/\d{2}\s+){1,3}(?:[A-Za-zÀ-ú ]{3,30}?\s+)?([\d.]+,\d{2})((?:[\s,]+[A-Z][A-Z0-9]*(?:-[A-Z0-9]*)+)*)[\s,]*$")


def _num(v: str) -> float:
    return float(v.replace(".", "").replace(",", "."))


def e_cnis(txt: str) -> bool:
    return bool(txt) and "Seq." in txt and ("CNIS" in txt or "Extrato Previdenci" in txt) and bool(re.search(_NIT, txt))


def ler(txt: str) -> dict | None:
    """Texto do extrato (de preferência em layout) -> {"nascimento", "vinculos": [...]} ou None."""
    if not e_cnis(txt):
        return None
    m = re.search(r"Data de nascimento:\s*(\d{2}/\d{2}/\d{4})", txt)
    linhas = txt.splitlines()
    vins, atual, modo = [], None, None
    for i, ln in enumerate(linhas):
        if "Seq." in ln:
            modo = "cab"
            continue
        if modo == "cab":
            r = _ROW.match(ln)
            if not r:
                continue
            resto = r.group(3)
            datas = _DATA.findall(resto)
            depois = resto[resto.rfind(datas[-1]) + 10:] if datas else ""
            ult = _COMP.findall(depois)
            if not ult:  # "Últ. Remun." às vezes vai na linha de baixo
                for prox in linhas[i + 1:i + 3]:
                    if "Compet" in prox or "Remunera" in prox or "Contribui" in prox:
                        break
                    s = prox.strip()
                    if re.fullmatch(r"\d{2}/\d{4}", s):
                        ult = [s]
                        break
            nome = resto[:resto.find(datas[0])] if datas else resto
            doc = re.search(_DOC, nome)
            tipo = next((t for t in _TIPOS if t.lower() in nome.lower()), "")
            emp = nome
            if doc:
                emp = emp.replace(doc.group(0), " ")
            if tipo:
                emp = re.sub(re.escape(tipo), " ", emp, flags=re.I)
            emp = re.sub(r"\s{2,}", " ", emp).strip(" -")
            if tipo in ("Autônomo", "Contribuinte Individual", "Facultativo") or emp.upper() in ("AUTÔNOMO", "RECOLHIMENTO", "") or "AGRUPAMENTO DE CONTRATANTES" in emp.upper():
                emp_n = "Contribuinte individual" if tipo != "Facultativo" else "Facultativo"
                emp = emp_n + (f" ({emp.title()})" if emp and emp.upper() not in ("AUTÔNOMO", "RECOLHIMENTO") else "")
            sig = [t for t in re.split(r"\s+", depois.strip()) if _SIGLA.match(t)]
            atual = {"seq": int(r.group(1)), "empregador": emp, "cnpj": doc.group(0) if doc else "", "tipo": tipo, "inicio": datas[0] if datas else "",
                     "fim": datas[1] if len(datas) > 1 else "", "ultima": ult[0] if ult else "", "indicadores": sig, "remuneracoes": []}
            vins.append(atual)
            modo = "vin"
            continue
        if atual is not None and modo == "vin":
            mi = re.match(r"^\s*Indicadores:\s*(.+)$", ln)
            if mi:  # siglas do vínculo numa linha própria
                atual["indicadores"] += [t for t in mi.group(1).split() if _SIGLA.match(t) and t not in atual["indicadores"]]
                continue
            ag = _AGRUP.match(ln)
            if ag:  # agrupamento de contratantes/cooperativas: uma linha por tomador, soma na competência
                atual["remuneracoes"].append({"competencia": ag.group(1), "valor": _num(ag.group(2)), "indicadores": [t.strip("-") for t in re.split(r"[\\s,]+", ag.group(3) or "") if t]})
                continue
            for it in _ITEM.finditer(ln):
                comp, pgto, _contrib, valor, sig = it.groups()
                # bloco de Contribuições: o valor que conta é o salário de contribuição (última coluna numérica)
                atual["remuneracoes"].append({"competencia": comp, "valor": _num(valor), "indicadores": sig.split() if sig else [],
                                              **({"data_pagamento": pgto} if pgto else {})})
    if not vins:
        return None
    for v in vins:  # mesma competência em várias linhas (vários tomadores): soma e junta as siglas
        jun: dict = {}
        for x in v["remuneracoes"]:
            j = jun.setdefault(x["competencia"], {**x, "valor": 0.0, "indicadores": []})
            j["valor"] = round(j["valor"] + x["valor"], 2)
            j["indicadores"] += [t for t in x["indicadores"] if t not in j["indicadores"]]
        v["remuneracoes"] = list(jun.values())
    for v in vins:  # sem "Últ. Remun." no extrato: a última competência listada do próprio vínculo
        if not v["ultima"] and v["remuneracoes"]:
            v["ultima"] = max(v["remuneracoes"], key=lambda x: (x["competencia"][3:], x["competencia"][:2]))["competencia"]
    return {"nascimento": m.group(1) if m else "", "vinculos": vins, "fonte": "texto_do_extrato"}


def para_simulacao(c: dict) -> dict:
    """Formato da leitura da simulação: vínculos com 'ultima' e a lista única de remunerações (soma por competência)."""
    soma: dict = {}
    for v in c["vinculos"]:
        for x in v["remuneracoes"]:
            soma[x["competencia"]] = round(soma.get(x["competencia"], 0) + x["valor"], 2)
    return {"nascimento": c.get("nascimento") or "", "sexo": "",
            "vinculos": [{"empregador": v["empregador"], "inicio": v["inicio"], "fim": v["fim"], "ultima": v["ultima"]} for v in c["vinculos"]],
            "remuneracoes": [{"competencia": k, "valor": val} for k, val in sorted(soma.items(), key=lambda kv: (kv[0][3:], kv[0][:2]))],
            "fonte": "texto_do_extrato"}
