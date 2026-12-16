"""Simulação de aposentadoria do RGPS (urbana) pelas regras da EC 103/2019: idade (art. 18/19), pontos (art. 15),
idade progressiva (art. 16), pedágio de 50% (art. 17) e pedágio de 100% (art. 20). Projeta mês a mês, supondo que a
pessoa continue contribuindo (ou não), e mostra quando cada regra é cumprida e o percentual da média de cada uma.
Categorias: geral, especial, professor, pessoa com deficiência (LC 142/2013), rural e servidor público federal."""
from datetime import date

EC = date(2019, 11, 13)


def _meses(a: int, m: int = 0) -> int:
    return max(0, int(a)) * 12 + max(0, int(m))


def _txt(meses: int) -> str:
    a, m = divmod(max(0, meses), 12)
    return f"{a} ano{'s' if a != 1 else ''}" + (f" e {m} {'meses' if m != 1 else 'mês'}" if m else "")


def _add(d: date, meses: int) -> date:
    y, m = divmod(d.month - 1 + meses, 12)
    return date(d.year + y, m + 1, min(d.day, 28))


import calendar


def _idade_meses(nasc: date, em: date) -> int:
    return (em.year - nasc.year) * 12 + em.month - nasc.month - (1 if em.day < nasc.day else 0)


def _pontos_exigidos(ano: int, mulher: bool) -> int:
    return min(86 + max(0, ano - 2019), 100) if mulher else min(96 + max(0, ano - 2019), 105)


def _idade_progressiva(ano: int, mulher: bool) -> int:
    """Em meses: 56/61 anos em 2019, mais 6 meses por ano, até 62/65."""
    base, teto = (56 * 12, 62 * 12) if mulher else (61 * 12, 65 * 12)
    return min(base + 6 * max(0, ano - 2019), teto)


def _coef(tc_meses: int, mulher: bool) -> int:
    """Art. 26: 60% da média + 2 pontos por ano que passar de 15 (mulher) ou 20 (homem) anos."""
    return 60 + 2 * max(0, tc_meses // 12 - (15 if mulher else 20))


# expectativa de sobrevida: tábuas completas de mortalidade do IBGE (ambos os sexos), idade exata em anos.
# A tábua do ano X vale para benefícios a partir de 1º/12 do ano X+1 (Decreto 3.048/1999, art. 32, § 12).
import json as _json
import os as _os
_TABUAS = {int(a): {int(k): v for k, v in t.items()} for a, t in _json.load(open(_os.path.join(_os.path.dirname(__file__), "dados", "tabua_ibge.json"), encoding="utf-8"))["tabuas"].items()}


def tabua_vigente(em: date) -> tuple:
    """(ano da tábua, se é exatamente a vigente na data). Antes da mais antiga guardada, usa a mais antiga (aproximação)."""
    ano = em.year - 1 if (em.month, em.day) >= (12, 1) else em.year - 2
    if ano in _TABUAS:
        return ano, True
    return (max(_TABUAS) if ano > max(_TABUAS) else min(_TABUAS)), False


def _sobrevida(idade_anos: float, em: date | None = None) -> float:
    ano, _ = tabua_vigente(em or date.today())
    t = _TABUAS[ano]
    return t[min(max(int(idade_anos), 0), max(t))]


def fator_previdenciario(idade_meses: int, tc_meses: int, mulher: bool, professor: bool = False, em: date | None = None) -> float:
    """Lei 8.213/1991, art. 29, § 7º a 9º: f = (Tc × a / Es) × [1 + (Id + Tc × a) / 100], a = 0,31; Es da tábua do IBGE vigente na data.
    Mulher soma 5 anos ao tempo; professor soma 5 (homem) ou 10 (mulher)."""
    tc = tc_meses / 12 + (5 if mulher else 0) + (5 if professor else 0)
    idade = idade_meses / 12
    return round((tc * 0.31 / _sobrevida(idade, em)) * (1 + (idade + tc * 0.31) / 100), 4)


def _r(nome, detalhe, ok, coef, obs=None, salario_minimo=False):
    return {"nome": nome, "detalhe": detalhe, "ok": ok, "coef": coef, "obs": obs, "salario_minimo": salario_minimo}


def _regras(cat: str, mulher: bool, x: dict, falta_ec: int, tc_na_ec: int) -> dict:
    """Cada regra: condição sobre o estado do mês (idade, tc e tempos específicos) e percentual da média."""
    exig_tc = (30 if mulher else 35) * 12
    geral = lambda st: _coef(st["tc"], mulher)  # EC 103/2019, art. 26, § 2º: sem limite de 100% (o valor é que fica no teto)
    R = {}
    if cat in ("geral", "especial", "professor", "pcd"):
        R["idade"] = _r("Aposentadoria por idade", f"{62 if mulher else 65} anos de idade e 15 anos de contribuição.",
                        lambda st, d: st["idade"] >= (62 if mulher else 65) * 12 and st["tc"] >= 180, geral)
        R["pontos"] = _r("Regra dos pontos", f"{30 if mulher else 35} anos de contribuição e idade + contribuição somando os pontos do ano ({'86 em 2019, até 100' if mulher else '96 em 2019, até 105'}).",
                         lambda st, d: st["tc"] >= exig_tc and st["idade"] + st["tc"] >= _pontos_exigidos(d.year, mulher) * 12, geral)
        R["idade_progressiva"] = _r("Idade mínima progressiva", f"{30 if mulher else 35} anos de contribuição e idade mínima que sobe 6 meses por ano ({'56 anos em 2019, até 62' if mulher else '61 anos em 2019, até 65'}).",
                                    lambda st, d: st["tc"] >= exig_tc and st["idade"] >= _idade_progressiva(d.year, mulher), geral)
        R["pedagio_100"] = _r("Pedágio de 100%", f"{57 if mulher else 60} anos de idade, {30 if mulher else 35} anos de contribuição e mais o mesmo tempo que faltava em 13/11/2019 ({_txt(falta_ec)}).",
                              lambda st, d: st["idade"] >= (57 if mulher else 60) * 12 and st["tc"] >= exig_tc + falta_ec, lambda st: 100)
        if 0 < falta_ec <= 24:
            R["pedagio_50"] = _r("Pedágio de 50%", f"{30 if mulher else 35} anos de contribuição e mais metade do que faltava em 13/11/2019 ({_txt(falta_ec)}), sem idade mínima. O valor usa o fator previdenciário.",
                                 lambda st, d: st["tc"] >= exig_tc + (falta_ec + 1) // 2, lambda st: ("fator", 100))
        if tc_na_ec >= exig_tc:
            for r in R.values():
                r["obs"] = "Você já tinha o tempo antes da Reforma: pode ter direito adquirido pela regra antiga. Vale conferir com um advogado."
    if cat == "especial":
        g = int(x.get("grau_especial") or 25)
        pts, idm = {15: (66, 55), 20: (76, 58), 25: (86, 60)}[g]
        ce = (lambda st: 60 + 2 * max(0, st["tc"] // 12 - 15)) if g == 15 else (lambda st: 60 + 2 * max(0, st["tc"] // 12 - 20))  # art. 26, § 5º: base 15 só na especial de 15
        R["especial_pontos"] = _r("Especial: regra dos pontos", f"{g} anos de atividade especial e {pts} pontos (idade + tempo de contribuição) (EC 103/2019, art. 21).",
                                  lambda st, d: st["esp"] >= g * 12 and st["idade"] + st["tc"] >= pts * 12, ce,
                                  f"Se você já tinha {g} anos de atividade especial em 13/11/2019, tem direito adquirido à regra antiga, com 100% da média e sem idade mínima.")
        R["especial_idade"] = _r("Especial: idade mínima", f"{g} anos de atividade especial e {idm} anos de idade (regra para quem começou a contribuir depois da Reforma).",
                                 lambda st, d: st["esp"] >= g * 12 and st["idade"] >= idm * 12, ce)
    if cat == "professor":
        em = (25 if mulher else 30) * 12
        falta_mag = max(0, em - x["mag_ec"])
        R["prof_pontos"] = _r("Professor: regra dos pontos", f"{25 if mulher else 30} anos de magistério e pontos do ano ({'81 em 2019, até 92' if mulher else '91 em 2019, até 100'}).",
                              lambda st, d: st["mag"] >= em and st["idade"] + st["tc"] >= min((81 if mulher else 91) + max(0, d.year - 2019), 92 if mulher else 100) * 12, geral)
        R["prof_idade_progressiva"] = _r("Professor: idade mínima progressiva", f"{25 if mulher else 30} anos de magistério e idade mínima que sobe 6 meses por ano ({'51 anos em 2019, até 57' if mulher else '56 anos em 2019, até 60'}).",
                                         lambda st, d: st["mag"] >= em and st["idade"] >= min((51 if mulher else 56) * 12 + 6 * max(0, d.year - 2019), (57 if mulher else 60) * 12), geral)
        R["prof_pedagio_100"] = _r("Professor: pedágio de 100%", f"{52 if mulher else 55} anos de idade, {25 if mulher else 30} anos de magistério e mais o que faltava em 13/11/2019 ({_txt(falta_mag)}).",
                                   lambda st, d: st["idade"] >= (52 if mulher else 55) * 12 and st["mag"] >= em + falta_mag, lambda st: 100)
        R["prof_idade"] = _r("Professor: regra permanente", f"{57 if mulher else 60} anos de idade e 25 anos de magistério.",
                             lambda st, d: st["idade"] >= (57 if mulher else 60) * 12 and st["mag"] >= 300, geral)
    if cat == "pcd":
        gd = x.get("grau_deficiencia") or "leve"
        anos = {"grave": (20, 25), "moderada": (24, 29), "leve": (28, 33)}[gd][0 if mulher else 1]
        R["pcd_tempo"] = _r("Pessoa com deficiência: por tempo", f"{anos} anos de contribuição na condição de pessoa com deficiência ({gd}), sem idade mínima (LC 142/2013).",
                            lambda st, d: st["pcd"] >= anos * 12, lambda st: 100)
        R["pcd_idade"] = _r("Pessoa com deficiência: por idade", f"{55 if mulher else 60} anos de idade e 15 anos de contribuição na condição de pessoa com deficiência (LC 142/2013).",
                            lambda st, d: st["idade"] >= (55 if mulher else 60) * 12 and st["pcd"] >= 180, lambda st: min(70 + st["tc"] // 12, 100))
    if cat == "rural":
        R["rural_idade"] = _r("Aposentadoria rural por idade", f"{55 if mulher else 60} anos de idade e 15 anos de atividade rural (Lei 8.213/1991, art. 48, § 1º).",
                              lambda st, d: st["idade"] >= (55 if mulher else 60) * 12 and st["rur"] >= 180, lambda st: None,
                              "O trabalhador rural (segurado especial) recebe um salário mínimo. A prova da atividade rural é feita com documentos do período.", True)
        R["hibrida"] = _r("Aposentadoria híbrida (rural + urbana)", f"{62 if mulher else 65} anos de idade e 15 anos somando o tempo rural e o urbano.",
                          lambda st, d: st["idade"] >= (62 if mulher else 65) * 12 and st["tc"] + st["rur"] >= 180, lambda st: _coef(st["tc"] + st["rur"], mulher))
    if cat == "servidor":
        prof = bool(x.get("professor"))  # magistério na educação básica: idades e tempos menores (CF, art. 40, § 5º)
        cs = lambda st: min(60 + 2 * max(0, st["tc"] // 12 - 20), 100)
        req = lambda st: st["sp"] >= 240 and st["cargo"] >= 60
        tc_s = exig_tc - (60 if prof else 0)
        pt = lambda ano: min(_pontos_exigidos(ano, mulher) - 5, 92 if mulher else 100) if prof else _pontos_exigidos(ano, mulher)
        ib = (51 if mulher else 56) if prof else (56 if mulher else 61)
        tp = " de magistério" if prof else ""
        R["serv_pontos"] = _r("Servidor: regra dos pontos" + (" (professor)" if prof else ""), f"{ib} anos ({ib + 1} a partir de 2022) de idade, {tc_s // 12} anos de contribuição{tp}, 20 de serviço público, 5 no cargo e os pontos do ano ({pt(2019)} em 2019, até {pt(2100)}) (EC 103/2019, art. 4º).",
                              lambda st, d: req(st) and st["tc"] >= tc_s and st["idade"] >= (ib + (1 if d.year >= 2022 else 0)) * 12 and st["idade"] + st["tc"] >= pt(d.year) * 12, cs,
                              "Quem entrou no serviço público até 31/12/2003 pode ter integralidade e paridade ao cumprir a idade de " + ("57 (mulher) ou 60 (homem)." if prof else "62 (mulher) ou 65 (homem)."))
        ipd = (52 if mulher else 55) if prof else (57 if mulher else 60)
        R["serv_pedagio_100"] = _r("Servidor: pedágio de 100%" + (" (professor)" if prof else ""), f"{ipd} anos de idade, {tc_s // 12} anos de contribuição{tp}, 20 de serviço público, 5 no cargo e mais o que faltava em 13/11/2019 ({_txt(falta_ec)}) (EC 103/2019, art. 20).",
                                    lambda st, d: req(st) and st["idade"] >= ipd * 12 and st["tc"] >= tc_s + falta_ec, lambda st: 100,
                                    "Quem entrou no serviço público até 31/12/2003 pode ter integralidade e paridade nesta regra.")
        ip = int((x.get("idade_perm_f") if mulher else x.get("idade_perm_m")) or (62 if mulher else 65))  # o ente pode fixar outra idade (ex.: mulher 60)
        if prof:
            ip = int((x.get("prof_perm_f") if mulher else x.get("prof_perm_m")) or ip - 5)  # idade própria do professor no ente (ex.: RN 53/58)
        R["serv_permanente"] = _r("Servidor: regra permanente" + (" (professor)" if prof else ""), f"{ip} anos de idade, 25 anos de contribuição{tp}, 10 de serviço público e 5 no cargo.",
                                  lambda st, d: st["idade"] >= ip * 12 and st["tc"] >= 300 and st["sp"] >= 120 and st["cargo"] >= 60, cs)
    if cat == "servidor_antigo":  # ente (estado/município) que não fez a reforma: regras da CF, art. 40, com EC 41/2003 e EC 47/2005
        prof = bool(x.get("professor"))
        ing = int(x.get("ing") or 0)  # ingresso no serviço público (AAAAMM)
        ida = (55 if mulher else 60) * 12
        idp = ida - (60 if prof else 0)  # professor: 5 anos a menos de idade e de contribuição (CF, art. 40, § 5º)
        tcp = exig_tc - (60 if prof else 0)
        tp = " (professor)" if prof else ""
        R["sa_ec47"] = _r("Servidor (sem reforma): EC 47/2005, art. 3º", f"Ingresso até 16/12/1998, {30 if mulher else 35} anos de contribuição, 25 de serviço público, 5 no cargo; a idade de {ida // 12} cai 1 ano por ano de contribuição a mais.",
                          lambda st, d: 0 < ing <= 199812 and st["tc"] >= exig_tc and st["sp"] >= 300 and st["cargo"] >= 60 and st["idade"] + (st["tc"] - exig_tc) >= ida, lambda st: 100,
                          "Integralidade (última remuneração) e paridade com os ativos.")
        R["sa_ec41"] = _r("Servidor (sem reforma): EC 41/2003, art. 6º" + tp, f"Ingresso até 31/12/2003, {idp // 12} anos de idade, {tcp // 12} de contribuição, 20 de serviço público e 5 no cargo.",
                          lambda st, d: 0 < ing <= 200312 and st["idade"] >= idp and st["tc"] >= tcp and st["sp"] >= 240 and st["cargo"] >= 60, lambda st: 100,
                          "Integralidade (última remuneração) e paridade com os ativos.")
        R["sa_permanente"] = _r("Servidor (sem reforma): CF, art. 40, § 1º, III, a" + tp, f"{idp // 12} anos de idade, {tcp // 12} de contribuição, 10 de serviço público e 5 no cargo.",
                                lambda st, d: st["idade"] >= idp and st["tc"] >= tcp and st["sp"] >= 120 and st["cargo"] >= 60, lambda st: 100, "Valor pela média das remunerações (Lei 10.887/2004).")
        R["sa_idade"] = _r("Servidor (sem reforma): por idade, proporcional", f"{60 if mulher else 65} anos de idade, 10 de serviço público e 5 no cargo; valor proporcional ao tempo.",
                           lambda st, d: st["idade"] >= (60 if mulher else 65) * 12 and st["sp"] >= 120 and st["cargo"] >= 60, lambda st: min(100, round(st["tc"] * 100 / exig_tc)))
    return R


AVISO_CAT = {"servidor_antigo": "Regras do servidor sem a reforma de 2019 (CF, art. 40, EC 41/2003 e EC 47/2005). Confira se o seu estado ou município já mudou as regras.",
             "servidor": "Regras do servidor federal (União). Estados e municípios podem ter regras próprias: confira a lei do seu regime.",
             "especial": "A atividade especial precisa de PPP ou laudo de cada período.",
             "professor": "Conta só o magistério na educação infantil, no ensino fundamental ou médio. O tempo de magistério em 13/11/2019 foi estimado pelo tempo informado.",
             "pcd": "O grau da deficiência é definido em avaliação médica e social do INSS.",
             "rural": "O tempo rural precisa de prova (documentos do período) ou de autodeclaração ratificada pelo INSS."}


FUND_INAPLIC = {"adq_85_95": "Lei 8.213/1991, art. 29-C; EC 103/2019, art. 3º", "adq_tempo": "Lei 8.213/1991, arts. 29, I, e 52; EC 103/2019, art. 3º",
                "adq_idade": "Lei 8.213/1991, arts. 48 e 50; EC 103/2019, art. 3º", "adq_proporcional": "EC 20/1998, art. 9º; EC 103/2019, art. 3º",
                "adq_professor_pontos": "Lei 8.213/1991, art. 29-C, § 3º", "adq_professor": "Lei 8.213/1991, art. 56", "adq_rural": "Lei 8.213/1991, art. 48, § 1º",
                "adq_especial": "Lei 8.213/1991, art. 57; EC 103/2019, art. 3º"}
# regras de outras categorias: citadas como inaplicáveis quando a simulação não é daquela categoria
CAT_INAPLIC = {"especial": ("Aposentadoria especial (pontos e idade mínima)", "EC 103/2019, arts. 19, § 1º, I, e 21", "Sem atividade especial (PPP/LTCAT) informada na simulação."),
               "professor": ("Aposentadoria do professor", "EC 103/2019, arts. 15, § 3º, 16, § 2º, 19, § 1º, II, e 20, § 1º", "Sem tempo de magistério na educação básica informado."),
               "pcd": ("Aposentadoria da pessoa com deficiência", "LC 142/2013, art. 3º", "Sem deficiência comprovada informada."),
               "rural": ("Aposentadoria rural e híbrida", "Lei 8.213/1991, art. 48, §§ 1º e 3º", "Sem atividade rural informada."),
               "servidor": ("Regras do servidor público (regime próprio)", "EC 103/2019, arts. 4º e 20", "Não é servidor efetivo: vale o regime geral (INSS).")}


def simular(sexo: str, nascimento: date, tc_hoje: int, tc_na_ec: int, hoje: date, continua: bool = True, media_centavos: int | None = None,
            categoria: str = "geral", extra: dict | None = None) -> dict:
    """tc_hoje e tc_na_ec em meses. extra (meses): esp, grau_especial, mag, pcd, grau_deficiencia, rur, sp, cargo."""
    mulher = sexo.upper().startswith("F")
    x = dict(extra or {})
    x["mag_ec"] = max(0, int(x.get("mag") or 0) - (tc_hoje - tc_na_ec))
    exig_tc = (30 if mulher else 35) * 12
    falta_ec = max(0, exig_tc - tc_na_ec)
    regras = _regras(categoria, mulher, x, falta_ec, tc_na_ec)
    for r in regras.values():
        r["cumpre_em"] = None
    st = {"tc": tc_hoje, **{k: int(x.get(k) or 0) for k in ("esp", "mag", "pcd", "rur", "sp", "cargo")}}
    for i in range(0, 12 * 45 + 1):
        d = _add(hoje, i)
        if i and continua:
            rural_segue = categoria == "rural" and st["rur"] and x.get("segue_rural")
            for k in ("tc", "esp", "mag", "pcd", "sp", "cargo"):
                if (k == "tc" and not rural_segue) or (k != "tc" and st[k] and k not in x.get("parados", ())):
                    st[k] += 1
            if rural_segue:  # cada mês conta uma vez só: no rural (se continua no campo) ou no urbano
                st["rur"] += 1
        # hoje: idade exata; meses seguintes: idade completada dentro do mês (a data exata sai no dia do aniversário)
        st["idade"] = _idade_meses(nascimento, d if i == 0 else date(d.year, d.month, calendar.monthrange(d.year, d.month)[1]))
        for k, r in regras.items():
            if not r["cumpre_em"] and r["ok"](st, d):
                coef, fp = r["coef"](st), None
                if isinstance(coef, tuple):  # regra com fator previdenciário: base × fator
                    fp = fator_previdenciario(st["idade"], st["tc"], mulher, em=d)
                    coef = round(coef[1] * fp, 1)
                r.update({"cumpre_em": d.isoformat(), "ja_cumpre": i == 0, "idade": _txt(st["idade"]), "contribuicao": _txt(st["tc"]), "percentual": coef, "fator": fp,
                          "valor_estimado_centavos": int(media_centavos * coef / 100) if media_centavos and coef else None})
        if all(r["cumpre_em"] for r in regras.values()):
            break
    # direito adquirido: regras antigas cumpridas até 13/11/2019 (EC 103/2019, art. 3º) — conferidas com o tempo e a idade daquela data
    ec = date(2019, 11, 13)
    inaplic: list = []  # todas as regras analisadas: as que não se aplicam saem citadas, com o motivo em uma linha
    if int(x.get("tc98") or 0) <= 0 or tc_na_ec >= exig_tc:
        inaplic.append({"nome": "Direito adquirido: proporcional (EC 20/1998)", "fundamento": FUND_INAPLIC["adq_proporcional"],
                        "motivo": "Já tinha o tempo integral em 13/11/2019 (a integral é mais vantajosa)." if tc_na_ec >= exig_tc else "Sem o tempo de contribuição até 16/12/1998 informado no CNIS."})
    for cat, (nome, fund, motivo) in CAT_INAPLIC.items():
        if cat != categoria:
            inaplic.append({"nome": nome, "fundamento": fund, "motivo": motivo})
    if nascimento >= ec:
        inaplic.append({"nome": "Regras antigas (direito adquirido)", "fundamento": "EC 103/2019, art. 3º", "motivo": "Não havia requisitos cumpridos antes da Reforma."})
    if nascimento < ec and categoria in ("geral", "especial", "professor", "pcd", "rural"):
        id_ec = _idade_meses(nascimento, ec)
        antigas = {
            "adq_85_95": ("Direito adquirido: regra 86/96 (sem fator)", f"Até 13/11/2019: {30 if mulher else 35} anos de contribuição e idade + tempo somando {86 if mulher else 96} pontos (Lei 8.213/1991, art. 29-C). 100% da média, sem fator previdenciário.",
                          tc_na_ec >= exig_tc and id_ec + tc_na_ec >= (86 if mulher else 96) * 12, 100),
            "adq_tempo": ("Direito adquirido: aposentadoria por tempo (com fator)", f"Até 13/11/2019: {30 if mulher else 35} anos de contribuição, sem idade mínima. O valor usa o fator previdenciário (Lei 8.213/1991, art. 29, I).",
                          tc_na_ec >= exig_tc, ("fator", 100)),
            "adq_idade": ("Direito adquirido: idade (regra antiga)", f"Até 13/11/2019: {60 if mulher else 65} anos de idade e 15 anos de contribuição; 70% + 1% por ano de contribuição (Lei 8.213/1991, arts. 48 e 50).",
                          id_ec >= (60 if mulher else 65) * 12 and tc_na_ec >= 180, min(70 + tc_na_ec // 12, 100)),
        }
        # proporcional da EC 20/1998 (art. 9º): 53/48 anos, 30/25 de contribuição + pedágio de 40% do que faltava em 16/12/1998; 70% + 5% por ano a mais, com fator
        base = (25 if mulher else 30) * 12
        tc98 = int(x.get("tc98") or 0)  # tempo até 16/12/1998 informado (CNIS); sem ele a regra proporcional não é analisada
        req_p = base + (int(0.4 * (base - tc98)) if tc98 < base else 0)
        if tc98 > 0 and tc_na_ec < exig_tc:
            antigas["adq_proporcional"] = ("Direito adquirido: proporcional (EC 20/1998)", f"Até 13/11/2019: {48 if mulher else 53} anos de idade e {_txt(req_p)} de contribuição ({25 if mulher else 30} anos + pedágio de 40% do que faltava em 16/12/1998). Valor de 70% + 5% por ano a mais, com fator previdenciário.",
                                           id_ec >= (48 if mulher else 53) * 12 and tc_na_ec >= req_p, ("fator", min(100, 70 + 5 * ((tc_na_ec - req_p) // 12))))
        if categoria == "professor":
            mag_ec = int(x.get("mag_ec") or 0)
            antigas["adq_professor_pontos"] = ("Direito adquirido: professor 81/91 (sem fator)", f"Até 13/11/2019: {25 if mulher else 30} anos de magistério e idade + tempo somando {81 if mulher else 91} pontos (Lei 8.213/1991, art. 29-C, § 3º).",
                                               mag_ec >= (25 if mulher else 30) * 12 and id_ec + tc_na_ec >= (81 if mulher else 91) * 12, 100)
            antigas["adq_professor"] = ("Direito adquirido: professor (com fator)", f"Até 13/11/2019: {25 if mulher else 30} anos de magistério, sem idade mínima. O valor usa o fator previdenciário (Lei 8.213/1991, art. 56).",
                                        mag_ec >= (25 if mulher else 30) * 12, ("fator_prof", 100))
        if categoria == "rural":
            rur_ec = max(0, int(x.get("rur") or 0) - max(0, tc_hoje - tc_na_ec))
            antigas["adq_rural"] = ("Direito adquirido: idade rural (regra antiga)", f"Até 13/11/2019: {55 if mulher else 60} anos de idade e 15 anos de atividade rural; 1 salário mínimo (Lei 8.213/1991, art. 48, § 1º).",
                                    id_ec >= (55 if mulher else 60) * 12 and rur_ec >= 180, None)
            antigas["adq_rural"] += ("sm",)
        if categoria == "especial":
            g = int(x.get("grau_especial") or 25)
            esp_ec = max(0, int(x.get("esp") or 0) - max(0, tc_hoje - tc_na_ec))
            antigas["adq_especial"] = (f"Direito adquirido: especial de {g} anos (regra antiga)", f"Até 13/11/2019: {g} anos de atividade especial, sem idade mínima e com 100% da média (Lei 8.213/1991, art. 57).", esp_ec >= g * 12, 100)
        req_ant = {"adq_85_95": lambda: f"em 13/11/2019 tinha {_txt(tc_na_ec)} de contribuição e {(id_ec + tc_na_ec) // 12} pontos; exigia {30 if mulher else 35} anos e {86 if mulher else 96} pontos",
                   "adq_tempo": lambda: f"em 13/11/2019 tinha {_txt(tc_na_ec)} de contribuição; exigia {30 if mulher else 35} anos",
                   "adq_idade": lambda: f"em 13/11/2019 tinha {_txt(id_ec)} de idade e {_txt(tc_na_ec)} de contribuição; exigia {60 if mulher else 65} anos de idade e 15 de contribuição",
                   "adq_proporcional": lambda: f"em 13/11/2019 não tinha {48 if mulher else 53} anos de idade e {_txt(req_p)} de contribuição",
                   "adq_professor_pontos": lambda: f"em 13/11/2019 não tinha {25 if mulher else 30} anos de magistério e {81 if mulher else 91} pontos",
                   "adq_professor": lambda: f"em 13/11/2019 não tinha {25 if mulher else 30} anos de magistério",
                   "adq_rural": lambda: f"em 13/11/2019 não tinha {55 if mulher else 60} anos de idade e 15 anos de atividade rural",
                   "adq_especial": lambda: f"em 13/11/2019 não tinha {int(x.get('grau_especial') or 25)} anos de atividade especial"}
        for k, (nome, det, ok, coef, *sm_) in antigas.items():
            if not ok:
                inaplic.append({"nome": nome, "fundamento": FUND_INAPLIC.get(k, "EC 103/2019, art. 3º"), "motivo": "Direito adquirido não alcançado: " + req_ant[k]() + "."})
            fp = None
            if ok and isinstance(coef, tuple):
                fp = fator_previdenciario(id_ec, tc_na_ec, mulher, coef[0] == "fator_prof", em=ec)  # direito adquirido: tábua vigente em 13/11/2019
                coef = round(coef[1] * fp, 1)
            if ok:
                regras[k] = {"nome": nome, "detalhe": det, "obs": "Regra antiga: a média usa os 80% maiores salários desde 07/1994, o que costuma aumentar o valor. Peça ao INSS o melhor benefício.",
                             "salario_minimo": bool(sm_), "cumpre_em": ec.isoformat(), "ja_cumpre": True, "idade": _txt(id_ec), "contribuicao": _txt(tc_na_ec), "percentual": coef, "fator": fp,
                             "valor_estimado_centavos": int(media_centavos * coef / 100) if media_centavos and coef else None, "adquirido": True}
    for v in regras.values():
        v.setdefault("fator", None)
    lista = [{"regra": k, **{a: b for a, b in v.items() if a not in ("ok", "coef")}} for k, v in regras.items()]
    lista.sort(key=lambda r: r["cumpre_em"] or "9999")
    prim = next((r for r in lista if r["cumpre_em"]), None)
    avisos = ["Simulação com o tempo informado ou lido dos seus documentos: confira no CNIS antes de pedir.",
              f"Nas regras com fator previdenciário, a expectativa de sobrevida vem da tábua do IBGE de {tabua_vigente(hoje)[0]} (vigente na data do pedido{'' if tabua_vigente(hoje)[1] else '; a tábua exata dessa data não está no app, usamos a mais próxima'}).",
              "O valor é estimado sobre a média informada; a aposentadoria não pode ser menor que um salário mínimo."]
    if categoria in AVISO_CAT:
        avisos.append(AVISO_CAT[categoria])
    return {"regras": lista, "inaplicaveis": inaplic, "primeira": prim, "tc_hoje": _txt(tc_hoje), "falta_na_reforma": _txt(falta_ec), "continua_contribuindo": continua, "categoria": categoria, "avisos": avisos}

def _comps(ini: date, fim: date) -> set:
    out, y, m = set(), ini.year, ini.month
    while (y, m) <= (fim.year, fim.month):
        out.add((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _ate_ec(cs: set) -> int:
    return sum(1 for c in cs if c <= (2019, 11))


def tempo_dos_vinculos(cnis: list, ctps: list, remuneracoes: list, hoje: date, ler_data, contar_remuneracoes: bool = True, excluir: set = frozenset()) -> dict:
    """Tempo de contribuição contado por competência (mês), sem contar duas vezes o mesmo mês.
    Vínculo do CNIS sem data de saída: vale até a última contribuição (remuneração) do próprio vínculo; sem ela,
    até a última competência paga do CNIS. Carteira sem baixa: vínculo ainda aberto (até hoje)."""
    rem = sorted({(int(r["competencia"][3:]), int(r["competencia"][:2])) for r in remuneracoes if len(r.get("competencia") or "") == 7})
    ult_geral = date(rem[-1][0], rem[-1][1], 1) if rem else None
    cs_cnis, det = (set(rem) if contar_remuneracoes else set()), []
    for v in cnis:
        ini = ler_data(v.get("inicio"))
        if not ini:
            continue
        fim, fonte = ler_data(v.get("fim")), "saida"
        if not fim:  # sem saída no CNIS: dia 1º do mês da última remuneração do vínculo (o cliente é avisado)
            u = ler_data(v.get("ultima"))
            fim, fonte = (u.replace(day=1) if u else None), "ultima_contribuicao"
        if not fim:
            fim, fonte = ult_geral, "ultima_do_cnis"
        if not fim or fim < ini:
            fim, fonte = ini, "sem_contribuicao"
        fim = min(fim, hoje)
        cs_cnis |= _comps(ini, fim)
        det.append({**v, "fim_considerado": fim.isoformat(), "fonte_fim": fonte})
    antes = (len(cs_cnis), _ate_ec(cs_cnis))
    tiradas = cs_cnis & set(excluir)  # competências com pendência no CNIS (abaixo do mínimo, bloqueada): não contam enquanto não forem acertadas
    cs_cnis -= tiradas
    cs_ctps = set()
    for v in ctps:
        ini = ler_data(v.get("inicio"))
        if ini:
            cs_ctps |= _comps(ini, min(ler_data(v.get("fim")) or hoje, hoje))
    cs_tudo = cs_cnis | cs_ctps
    # "confiar na carteira": vínculo do CNIS que tem par na carteira vale pelas datas da carteira; o resto do CNIS continua
    def _cobre(v, w):
        a, b = ler_data(v.get("inicio")), ler_data(v.get("fim_considerado") or v.get("fim")) or hoje
        c, d = ler_data(w.get("inicio")), ler_data(w.get("fim")) or hoje
        return bool(a and c and a <= d and c <= b)
    trocados = [v for v in det if any(_cobre(v, w) for w in ctps)]
    fora = set().union(*[_comps(ler_data(v["inicio"]), ler_data(v["fim_considerado"])) for v in trocados]) if trocados else set()
    cs_cart = cs_ctps | (cs_cnis - fora)
    soma = [int(round(float(r["valor"]) * 100)) for r in remuneracoes
            if len(r.get("competencia") or "") == 7 and (int(r["competencia"][3:]), int(r["competencia"][:2])) >= (1994, 7) and float(r.get("valor") or 0) > 0]
    return {"cnis": {"tc": len(cs_cnis), "tc_ec": _ate_ec(cs_cnis)}, "com_carteira": {"tc": len(cs_tudo), "tc_ec": _ate_ec(cs_tudo)},
            "so_carteira": {"tc": len(cs_cart), "tc_ec": _ate_ec(cs_cart)} if ctps else None,
            "so_na_carteira_meses": len(cs_tudo - cs_cnis), "vinculos_cnis": det,
            "avisos_fim": [{"empregador": v.get("empregador"), "fim_considerado": v["fim_considerado"], "fonte_fim": v["fonte_fim"]}
                           for v in det if v["fonte_fim"] in ("ultima_contribuicao", "ultima_do_cnis") and v.get("fonte") != "guia"],
            "media_centavos": (sum(soma) // len(soma)) if soma else None, "competencias_com_salario": len(soma),
            **({"pendencia": {"meses": len(tiradas), "tc_antes": antes[0], "tc_depois": len(cs_cnis), "tc_ec_antes": antes[1], "tc_ec_depois": _ate_ec(cs_cnis),
                              "competencias": [f"{m:02d}/{y}" for y, m in sorted(tiradas)][:60]}} if tiradas else {})}


def ctc_impacto(sexo, nasc, tc, tc_ec, hoje, continua, media_centavos, categoria, extra, meses, ate_ec) -> dict:
    """Quanto tempo do regime próprio (CTC) completaria cada regra hoje e se a CTC melhora o valor.
    meses = tempo aproveitável (sem concomitância com o INSS); ate_ec = a parte até 13/11/2019."""
    base = simular(sexo, nasc, tc, tc_ec, hoje, continua, media_centavos, categoria, extra)
    com = simular(sexo, nasc, tc + meses, tc_ec + ate_ec, hoje, continua, media_centavos, categoria, extra)
    bmap = {r["regra"]: r for r in base["regras"]}
    regras = []
    for r in com["regras"]:
        b = bmap.get(r["regra"], {})
        if b.get("ja_cumpre"):
            continue
        need = None
        teste = simular(sexo, nasc, tc + 480, tc_ec + 480, hoje, continua, media_centavos, categoria, extra)  # com bastante tempo a regra fica possível hoje?
        if next((x for x in teste["regras"] if x["regra"] == r["regra"] and x.get("ja_cumpre")), None):  # menor tempo de CTC que já cumpre hoje (busca binária)
            lo, hi = 1, 480
            while lo < hi:
                k = (lo + hi) // 2
                t = simular(sexo, nasc, tc + k, tc_ec + (min(k, ate_ec) if k <= meses else ate_ec + (k - meses)), hoje, continua, media_centavos, categoria, extra)
                if next((x for x in t["regras"] if x["regra"] == r["regra"] and x.get("ja_cumpre")), None):
                    hi = k
                else:
                    lo = k + 1
            need = lo
        regras.append({"regra": r["nome"], "sem_ctc": b.get("cumpre_em"), "com_ctc": r.get("cumpre_em"), "ja_com_ctc": bool(r.get("ja_cumpre")), "meses_necessarios": need,
                       "valor_sem": b.get("valor_estimado_centavos"), "valor_com": r.get("valor_estimado_centavos")})
    melhor = lambda x: max([y.get("valor_estimado_centavos") or 0 for y in x["regras"] if y.get("ja_cumpre")] + [0])  # noqa: E731
    return {"meses": meses, "ate_ec": ate_ec, "regras": regras, "melhor_hoje_sem": melhor(base), "melhor_hoje_com": melhor(com)}
