"""Simulação de aposentadoria do RGPS (urbana) pelas regras da EC 103/2019: idade (art. 18/19), pontos (art. 15),
idade progressiva (art. 16), pedágio de 50% (art. 17) e pedágio de 100% (art. 20). Projeta mês a mês, supondo que a
pessoa continue contribuindo (ou não), e mostra quando cada regra é cumprida e o percentual da média de cada uma.
Não cobre aposentadoria especial, do professor, da pessoa com deficiência, rural nem servidor público."""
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


def simular(sexo: str, nascimento: date, tc_hoje: int, tc_na_ec: int, hoje: date, continua: bool = True, media_centavos: int | None = None) -> dict:
    """tc_hoje e tc_na_ec em meses de contribuição (hoje e em 13/11/2019)."""
    mulher = sexo.upper().startswith("F")
    exig_tc = (30 if mulher else 35) * 12
    falta_ec = max(0, exig_tc - tc_na_ec)
    regras = {
        "idade": {"nome": "Aposentadoria por idade", "detalhe": f"{62 if mulher else 65} anos de idade e 15 anos de contribuição."},
        "pontos": {"nome": "Regra dos pontos", "detalhe": f"{30 if mulher else 35} anos de contribuição e idade + contribuição somando os pontos do ano ({'86 em 2019, até 100' if mulher else '96 em 2019, até 105'})."},
        "idade_progressiva": {"nome": "Idade mínima progressiva", "detalhe": f"{30 if mulher else 35} anos de contribuição e idade mínima que sobe 6 meses por ano ({'56 anos em 2019, até 62' if mulher else '61 anos em 2019, até 65'})."},
        "pedagio_100": {"nome": "Pedágio de 100%", "detalhe": f"{57 if mulher else 60} anos de idade, {30 if mulher else 35} anos de contribuição e mais o mesmo tempo que faltava em 13/11/2019 ({_txt(falta_ec)})."},
    }
    if tc_na_ec >= exig_tc:
        for r in regras.values():
            r["obs"] = "Você já tinha o tempo antes da Reforma: pode ter direito adquirido pela regra antiga. Vale conferir com um advogado."
    pedagio50 = 0 < falta_ec <= 24
    if pedagio50:
        regras["pedagio_50"] = {"nome": "Pedágio de 50%", "detalhe": f"{30 if mulher else 35} anos de contribuição e mais metade do que faltava em 13/11/2019 ({_txt(falta_ec)}), sem idade mínima. O valor usa o fator previdenciário."}
    for k in regras:
        regras[k].update({"cumpre_em": None})
    tc = tc_hoje
    for i in range(0, 12 * 45 + 1):
        d = _add(hoje, i)
        if i and continua:
            tc += 1
        idade = _idade_meses(nascimento, d)
        ok = {
            "idade": idade >= (62 if mulher else 65) * 12 and tc >= 15 * 12,
            "pontos": tc >= exig_tc and (idade + tc) >= _pontos_exigidos(d.year, mulher) * 12,
            "idade_progressiva": tc >= exig_tc and idade >= _idade_progressiva(d.year, mulher),
            "pedagio_100": idade >= (57 if mulher else 60) * 12 and tc >= exig_tc + falta_ec,
        }
        if pedagio50:
            ok["pedagio_50"] = tc >= exig_tc + (falta_ec + 1) // 2
        for k, v in ok.items():
            if v and not regras[k]["cumpre_em"]:
                coef = 100 if k == "pedagio_100" else None if k == "pedagio_50" else min(_coef(tc, mulher), 100)
                regras[k].update({"cumpre_em": d.isoformat(), "ja_cumpre": i == 0, "idade": _txt(idade), "contribuicao": _txt(tc), "percentual": coef,
                                  "valor_estimado_centavos": int(media_centavos * coef / 100) if media_centavos and coef else None})
        if all(r["cumpre_em"] for r in regras.values()):
            break
    lista = [{"regra": k, **v} for k, v in regras.items()]
    lista.sort(key=lambda r: r["cumpre_em"] or "9999")
    prim = next((r for r in lista if r["cumpre_em"]), None)
    return {"regras": lista, "primeira": prim, "tc_hoje": _txt(tc_hoje), "falta_na_reforma": _txt(falta_ec), "continua_contribuindo": continua,
            "avisos": ["Simulação com o tempo que você informou: confira o tempo no seu CNIS antes de pedir.",
                       "O valor é estimado sobre a média que você informou; a aposentadoria não pode ser menor que um salário mínimo.",
                       "Não cobre aposentadoria especial, do professor, da pessoa com deficiência, rural nem de servidor público."]}
