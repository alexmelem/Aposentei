"""Leitura do CNIS (extrato do Meu INSS) direto do texto do PDF, sem IA: vínculos (início, fim, última remuneração,
indicadores) e TODAS as competências (remuneração ou salário de contribuição, com as siglas). Serve para extratos
longos, que a IA lia pela metade. Se o texto não tiver o formato do extrato, devolve None e a leitura segue com a IA."""
import re
from datetime import date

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
                atual["remuneracoes"].append({"competencia": ag.group(1), "valor": _num(ag.group(2)), "indicadores": [t.strip("-") for t in re.split(r"[\s,]+", ag.group(3) or "") if t]})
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
    cpf = re.search(r"CPF:?\s*(\d{3}\.?\d{3}\.?\d{3}-?\d{2})", txt)
    import moeda as _moeda  # remuneração antiga (cruzeiro, cruzado...) vira Real, guardando o valor e a moeda da época
    vins = _moeda.converter_leitura({"vinculos": vins})["vinculos"]
    nm = re.search(r"Nome:?\s*([A-ZÀ-Ú][A-ZÀ-Ú ]{4,80}?)\s{2,}|Nome:?\s*([A-ZÀ-Ú][A-ZÀ-Ú ]{4,80})\n", txt)
    return {"nome": ((nm.group(1) or nm.group(2)) if nm else "").strip(), "nascimento": m.group(1) if m else "", "cpf": re.sub(r"\D", "", cpf.group(1)) if cpf else "", "vinculos": vins, "fonte": "texto_do_extrato"}


# siglas do CNIS que mudam o cálculo (IN PRES/INSS 128/2022, Anexo I; Portaria DIRBEN 991/2022)
SIGLA_TXT = {
    "PRPPS": "vínculo de regime próprio (servidor): não conta no INSS sem a Certidão de Tempo de Contribuição (CTC)",
    "PREM-BLOQ": "remuneração bloqueada: só conta depois que o INSS confirmar",
    "PSC-MEN-SM-EC103": "contribuição abaixo do salário mínimo depois da Reforma: só conta se complementar, agrupar ou utilizar excedente (EC 103/2019, art. 29)",
    "PREC-MENOR-MIN": "recolhimento abaixo do mínimo: precisa complementar",
    "PREM-EXT": "remuneração informada fora do prazo (extemporânea): o INSS pode pedir prova (contracheque ou ficha financeira)",
    "PEXT": "vínculo informado fora do prazo (extemporâneo): pode ser exigida prova (carteira, contrato, ficha de registro)",
    "IREC-INDPEND": "recolhimento com pendência: o INSS pode exigir prova da atividade ou acerto",
    "IREM-INDPEND": "remuneração com pendência: o INSS pode exigir prova ou acerto",
    "AVRC-DEF": "vínculo com recolhimento não confirmado: conferir no Meu INSS",
    "IREM-INDPEND-ACERTO": "remuneração com pendência de acerto",
}
EFEITO_CTC = ("O que a CTC provoca: o tempo certificado sai do regime próprio e só pode ser usado uma vez, no INSS (é vedada a contagem nos dois regimes — "
              "CF, art. 201, § 9º; Lei 8.213/1991, art. 96). Depois de averbado e usado no INSS, não volta para uma aposentadoria de servidor.")
EFEITO_CTC_ATIVO = ("O que a CTC provoca neste vínculo ativo: em regra, o regime próprio só emite a CTC do tempo já encerrado (depois de exoneração ou vacância). "
                    "O tempo certificado deixa de valer para a aposentadoria de servidor nesse cargo e não pode ser contado nos dois regimes "
                    "(CF, art. 201, § 9º; Lei 8.213/1991, art. 96). Avalie antes de pedir: a aposentadoria pelo regime próprio pode ser mais vantajosa.")
NAO_SOMA = ("PREM-BLOQ", "PSC-MEN-SM-EC103", "PREC-MENOR-MIN")  # competências que não entram na média enquanto a pendência não for resolvida


def _ym(t: str):
    m = re.search(r"(?:(\d{2})/)?(\d{2})/(\d{4})", str(t or ""))
    return (int(m.group(3)), int(m.group(2))) if m else None


def meses_do_vinculo(v: dict) -> set:
    """Competências (ano, mês) cobertas pelo vínculo: do início ao fim (ou à última remuneração)."""
    a, b = _ym(v.get("inicio")), _ym(v.get("fim")) or _ym(v.get("ultima"))
    if not a or not b or b < a:
        return set()
    out, (y, m) = set(), a
    while (y, m) <= b and len(out) < 900:
        out.add((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _txt_m(n: int) -> str:
    return f"{n // 12} ano(s) e {n % 12} mês(es)" if n >= 12 else f"{n} mês(es)"


def concomitancias(vins: list) -> list:
    """Períodos concomitantes no INSS: o tempo conta uma vez só; os salários do mesmo mês somam, até o teto (Lei 8.213/1991, art. 32)."""
    out = []
    ms = [(v, meses_do_vinculo(v)) for v in vins]
    for i in range(len(ms)):
        for j in range(i + 1, len(ms)):
            com = ms[i][1] & ms[j][1]
            if com:
                a, b = min(com), max(com)
                out.append({"vinculos": [ms[i][0]["empregador"], ms[j][0]["empregador"]], "inicio": f"{a[1]:02d}/{a[0]}", "fim": f"{b[1]:02d}/{b[0]}", "meses": len(com),
                            "efeito": f"{_txt_m(len(com))} em comum: o tempo conta uma vez só; os salários desses meses somam (até o teto do INSS) e entram na média."})
    return out


def para_simulacao(c: dict) -> dict:
    """Formato da leitura da simulação: vínculos com 'ultima' e a lista única de remunerações (soma por competência).
    Vínculo de regime próprio (PRPPS) fica fora do INSS; competências bloqueadas ou abaixo do mínimo ficam fora da média;
    as siglas que pedem prova viram pendências explicadas."""
    soma: dict = {}
    pend, fora, vs, abaixo = [], [], [], []
    for v in c["vinculos"]:
        rotulo = f"{v['empregador']} ({v.get('inicio') or '?'} a {v.get('fim') or v.get('ultima') or 'sem fim'})"
        if "PRPPS" in v.get("indicadores", []):
            fora.append({"vinculo": rotulo, "motivo": SIGLA_TXT["PRPPS"]})
            continue
        for sg in v.get("indicadores", []):
            if sg in SIGLA_TXT:
                pend.append({"vinculo": rotulo, "sigla": sg, "texto": SIGLA_TXT[sg]})
        excl = {}
        for x in v["remuneracoes"]:
            ruins = [t for t in x.get("indicadores", []) if t in NAO_SOMA]
            if ruins:
                excl.setdefault(ruins[0], []).append(x["competencia"])
                continue
            soma[x["competencia"]] = round(soma.get(x["competencia"], 0) + x["valor"], 2)
        ext = [x["competencia"] for x in v["remuneracoes"] if "PREM-EXT" in x.get("indicadores", [])]
        for x in v["remuneracoes"]:
            if any(t in ("PSC-MEN-SM-EC103", "PREC-MENOR-MIN") for t in x.get("indicadores", [])):
                abaixo.append({"competencia": x["competencia"], "valor": x["valor"], "vinculo": v["empregador"]})
        for sg, cs in excl.items():
            pend.append({"vinculo": rotulo, "sigla": sg, "_comps": cs, "texto": SIGLA_TXT[sg] + f" — {len(cs)} competência(s), fora do tempo e da média: {', '.join(cs[:6])}{'…' if len(cs) > 6 else ''}"})
        if ext:
            pend.append({"vinculo": rotulo, "sigla": "PREM-EXT", "texto": SIGLA_TXT["PREM-EXT"] + f" — {len(ext)} competência(s)"})
        vs.append({"empregador": v["empregador"], "inicio": v["inicio"], "fim": v["fim"], "ultima": v["ultima"]})
    pend_comps = sorted({c for p_ in pend for c in p_.get("_comps", [])} - set(soma), key=lambda k: (k[3:], k[:2]))  # sem outro vínculo válido no mês
    for p_ in pend:
        p_.pop("_comps", None)
    rgps = set().union(*[meses_do_vinculo(v) for v in vs]) if vs else set()
    from datetime import datetime, timedelta, timezone
    hoje = (datetime.now(timezone.utc) - timedelta(hours=3)).date()  # horário de Brasília
    livre_total: set = set()
    rpps_total: set = set()
    cargo = [0]
    for f, v in zip(fora, [v for v in c["vinculos"] if "PRPPS" in v.get("indicadores", [])]):  # regime próprio: o que a CTC poderia trazer
        ativo = not v.get("fim")
        v = {**v, "fim": v.get("fim") or hoje.strftime("%d/%m/%Y")}  # vínculo ativo (sem data final): conta até a data da consulta
        if ativo:
            f["vinculo"] = f"{v['empregador']} ({v.get('inicio') or '?'} até hoje, vínculo ativo)"
        f["ativo"] = ativo
        f["efeito_ctc"] = (EFEITO_CTC_ATIVO if ativo else EFEITO_CTC)
        mm = meses_do_vinculo(v)
        livre = mm - rgps  # concomitante com o INSS não conta duas vezes (Lei 8.213/1991, art. 96, II)
        livre_total |= livre  # dois regimes próprios no mesmo mês também contam uma vez só
        rpps_total.update(mm)
        if ativo and len(mm) > cargo[0]:
            cargo[0] = len(mm)  # cargo atual: o vínculo ativo de regime próprio
        f.update({"inicio": v.get("inicio"), "fim": v.get("fim") or v.get("ultima") or "", "meses": len(mm), "aproveitaveis": len(livre),
                  "ate_ec": sum(1 for x in livre if x < (2019, 11) or x == (2019, 11)), "concomitantes": len(mm & rgps), "sem_fim": False})
    return {"nascimento": c.get("nascimento") or "", "sexo": "", "vinculos": vs, "concomitancias": concomitancias(vs), "comp_pendentes": pend_comps, "abaixo_minimo": abaixo,
            "rpps_livre": {"meses": len(livre_total), "ate_ec": sum(1 for x in livre_total if x <= (2019, 11)), "sp": len(rpps_total), "cargo": cargo[0],
                           "inicio_sp": (f"{min(rpps_total)[1]:02d}/{min(rpps_total)[0]}" if rpps_total else None)},
            "remuneracoes": [{"competencia": k, "valor": val} for k, val in sorted(soma.items(), key=lambda kv: (kv[0][3:], kv[0][:2]))],
            "pendencias": pend, "fora_do_inss": fora, "fonte": "texto_do_extrato", "v": 8}
