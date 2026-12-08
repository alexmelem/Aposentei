"""Motores dos serviços que ainda só consumiam crédito (contador, empresa e conferências do advogado) e dos serviços novos:
isenção de IR por doença grave, restituição de contribuição acima do teto e guia de contribuição em atraso.

Entrada estruturada (preenchida à mão ou pela leitura do documento), cálculo determinístico, roteiro passo a passo e
conferência dos documentos. Nada é inventado: o que falta vira aviso; valores de tabela vêm das portarias anuais.
"""
import re
from datetime import date, timedelta

import extrato as _ext
import simulacao as _sim

# ---------------------------------------------------------------- tabelas (portarias interministeriais MPS/MF de cada ano)
# empregado/doméstico/avulso: até fev/2020 alíquota única sobre o total; desde mar/2020 progressiva por faixa (EC 103/2019)
TAB_EMP = [((2019, 1), "unica", [(1751.81, .08), (2919.72, .09), (5839.45, .11)]),
           ((2020, 1), "unica", [(1830.29, .08), (3050.52, .09), (6101.06, .11)]),
           ((2020, 3), "prog", [(1045.00, .075), (2089.60, .09), (3134.40, .12), (6101.06, .14)]),
           ((2021, 1), "prog", [(1100.00, .075), (2203.48, .09), (3305.22, .12), (6433.57, .14)]),
           ((2022, 1), "prog", [(1212.00, .075), (2427.35, .09), (3641.03, .12), (7087.22, .14)]),
           ((2023, 1), "prog", [(1302.00, .075), (2571.29, .09), (3856.94, .12), (7507.49, .14)]),
           ((2023, 5), "prog", [(1320.00, .075), (2571.29, .09), (3856.94, .12), (7507.49, .14)]),
           ((2024, 1), "prog", [(1412.00, .075), (2666.68, .09), (4000.03, .12), (7786.02, .14)]),
           ((2025, 1), "prog", [(1518.00, .075), (2793.88, .09), (4190.83, .12), (8157.41, .14)]),
           ((2026, 1), "prog", [(1621.00, .075), (2902.84, .09), (4354.27, .12), (8475.55, .14)])]
SM = {2019: 998.00, 2020: 1045.00, 2021: 1100.00, 2022: 1212.00, 2023: 1320.00, 2024: 1412.00, 2025: 1518.00, 2026: 1621.00}
AVISO_TAB = ("Tabelas de 2019 a 2026 pelas portarias interministeriais anuais (2026: Portaria Interministerial MPS/MF nº 13, de 9/1/2026 — "
             "salário mínimo R$ 1.621,00 e teto R$ 8.475,55). Fora desse período, confira a tabela do ano.")


NORMA_TAB = {(2026, 1): "Portaria Interministerial MPS/MF nº 13, de 9/1/2026"}  # o restante: portaria interministerial anual de reajuste


_BASE = (list(TAB_EMP), dict(SM), dict(NORMA_TAB))  # tabelas de fábrica; portarias da equipe entram por cima


def aplicar_portarias(lista: list):
    """Portarias cadastradas pela equipe valem na hora: substituem (ou acrescentam) a tabela da competência inicial.
    Sempre parte das tabelas de fábrica, então portaria retirada deixa de valer na próxima sincronização."""
    TAB_EMP[:] = list(_BASE[0])
    SM.clear(); SM.update(_BASE[1])
    NORMA_TAB.clear(); NORMA_TAB.update(_BASE[2])
    for p in lista:
        ini = (int(p["inicio"][:4]), int(p["inicio"][5:7]))
        fx = [(float(p["faixas"][0]), .075), (float(p["faixas"][1]), .09), (float(p["faixas"][2]), .12), (float(p["teto"]), .14)]
        TAB_EMP[:] = sorted([t for t in TAB_EMP if t[0] != ini] + [(ini, "prog", fx)], key=lambda t: t[0])
        if ini[1] <= 1 or ini[0] not in SM:
            SM[ini[0]] = float(p["sm"])
        NORMA_TAB[ini] = p["norma"]


def norma_de(c) -> str:
    k = max((ini for ini, _, _ in TAB_EMP if c >= ini), default=None)
    return NORMA_TAB.get(k) or (f"Portaria interministerial de reajuste de {k[0]}" if k else "")


def tabelas() -> list:
    return [{"inicio": f"{a:04d}-{m:02d}", "tipo": t, "faixas": [x for x, _ in fx], "teto": fx[-1][0], "sm": sm((a, m)), "norma": norma_de((a, m))} for (a, m), t, fx in TAB_EMP]


class Entrada(ValueError):
    """Dado faltando ou inválido: o texto vai direto para a tela."""


def _n(v) -> float:
    if isinstance(v, (int, float)):
        return float(v)
    t = re.sub(r"[^\d,.\-]", "", str(v or ""))
    if "," in t:
        t = t.replace(".", "").replace(",", ".")
    try:
        return float(t) if t not in ("", "-", ".") else 0.0
    except ValueError:
        return 0.0


def _brl(v: float) -> str:
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _comp(v):
    m = re.match(r"^\s*(\d{1,2})\s*/\s*(\d{4})\s*$", str(v or ""))
    if m and 1 <= int(m.group(1)) <= 12:
        return int(m.group(2)), int(m.group(1))
    return None


def _ct(c) -> str:
    return f"{c[1]:02d}/{c[0]}"


def _data(v):
    s = str(v or "").strip()
    for rx, f in ((r"^(\d{4})-(\d{2})-(\d{2})$", lambda m: (int(m[1]), int(m[2]), int(m[3]))), (r"^(\d{1,2})/(\d{1,2})/(\d{4})$", lambda m: (int(m[3]), int(m[2]), int(m[1])))):
        m = re.match(rx, s)
        if m:
            try:
                return date(*f(m))
            except ValueError:
                return None
    return None


def _dt(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _tab(c):
    t = None
    for ini, tipo, fx in TAB_EMP:
        if c >= ini:
            t = (tipo, fx)
    return t


def teto(c) -> float | None:
    t = _tab(c)
    return t[1][-1][0] if t else None


def sm(c) -> float | None:
    if c[0] == 2023 and c[1] < 5:
        return 1302.00
    return SM.get(c[0])


def contrib_empregado(base: float, c) -> float | None:
    """Contribuição do segurado empregado na competência, já limitada ao teto."""
    t = _tab(c)
    if not t:
        return None
    tipo, fx = t
    base = min(base, fx[-1][0])
    if tipo == "unica":
        return round(base * next(a for lim, a in fx if base <= lim), 2)
    tot, ant = 0.0, 0.0
    for lim, a in fx:
        if base > ant:
            tot += (min(base, lim) - ant) * a
        ant = lim
    return round(tot, 2)


ROTULOS: dict = {}  # id do campo -> rótulo na tela (preenchido a partir dos formulários)


def _linhas(d: dict, *obrig) -> list:
    rows = [r for r in (d.get("linhas") or []) if any(str(v or "").strip() for v in r.values())]
    if not rows:
        raise Entrada("Inclua ao menos uma linha na tabela.")
    for i, r in enumerate(rows, 1):
        for k in obrig:
            if not str(r.get(k) or "").strip():
                raise Entrada(f"Linha {i}: preencha \"{ROTULOS.get(k, k.replace('_', ' '))}\".")
        if "competencia" in obrig and not _comp(r.get("competencia")):
            raise Entrada(f"Linha {i}: competência no formato MM/AAAA.")
    return rows


def _res(titulo, resumo, achados, roteiro, tabela=None, texto=None, precedentes=None, aviso="", blocos=None) -> dict:
    """blocos: [{"titulo", "itens": [{"rotulo", "valor"}]}] — ex.: o que lançar em cada campo da declaração retificadora."""
    roteiro = list(roteiro or []) or [_p("Aqui no app", "Confira os pontos acima e envie o que faltar para uma nova conferência."),
                                      _p("No órgão responsável", "Aplique a correção indicada e guarde o comprovante."),
                                      _p("Depois", "Acompanhe o pedido e responda exigências no prazo.")]
    erros = [x for x in achados if x.get("nivel") == "erro"]
    alertas = [x for x in achados if x.get("nivel") == "alerta"]
    sit = ("Há pontos que pedem correção antes de seguir." if erros else "Tudo certo nos pontos conferidos; veja os cuidados indicados." if alertas else "Tudo certo nos pontos conferidos.")
    topo = {"titulo": "Resumo do resultado", "itens": [{"rotulo": "Situação", "valor": sit},
                                                       {"rotulo": "Pontos que pedem ação", "valor": f"{len(erros)} a corrigir · {len(alertas)} de atenção"}]
            + ([{"rotulo": "Mais importante", "valor": erros[0]["texto"]}] if erros else [])
            + ([{"rotulo": "O que fazer primeiro", "valor": f"{roteiro[0]['onde']}: {roteiro[0]['texto']}"}] if roteiro else [])}
    blocos = list(blocos or [])
    if not any(b.get("titulo") == "Resumo executivo" for b in blocos):
        blocos.insert(0, topo)
    return {"titulo": titulo, "resumo": [{"rotulo": a, "valor": b} for a, b in resumo], "achados": achados, "roteiro": roteiro,
            "tabela": tabela, "texto": texto, "precedentes": precedentes or [], "aviso": aviso, "blocos": blocos}


def _a(nivel, texto):
    return {"nivel": nivel, "texto": texto}


def _p(onde, texto):
    return {"onde": onde, "texto": texto}


# ---------------------------------------------------------------- contador / empresa
def folha_esocial(d, hoje):
    rows, linhas, dif_tot, achados = _linhas(d, "competencia", "base_folha", "base_esocial"), [], 0.0, []
    for r in rows:
        bf, be = _n(r["base_folha"]), _n(r["base_esocial"])
        cf, cd = _n(r.get("inss_folha")), _n(r.get("inss_declarado"))
        db_, dc = round(bf - be, 2), round(cf - cd, 2)
        ok = abs(db_) <= 1 and abs(dc) <= 1
        dif_tot += dc if abs(dc) > 1 else 0
        linhas.append([r["competencia"], _brl(bf), _brl(be), _brl(db_), _brl(dc), "confere" if ok else "diverge"])
        if abs(db_) > 1:
            achados.append(_a("erro", f"{r['competencia']}: a base da folha ({_brl(bf)}) difere da base declarada no eSocial ({_brl(be)}) em {_brl(db_)}."))
        if abs(dc) > 1:
            achados.append(_a("erro" if dc > 0 else "alerta", f"{r['competencia']}: contribuição da folha {_brl(cf)} × declarada {_brl(cd)} — " +
                              ("declarado a menor: risco de autuação e de cobrança com multa." if dc > 0 else "declarado a maior: valor pode ser compensado.")))
    if not achados:
        achados.append(_a("ok", "Folha e eSocial conferem em todas as competências informadas."))
    div = sum(1 for x in linhas if x[-1] == "diverge")
    return _res("Conferência de evento e folha", [("Competências", str(len(rows))), ("Com divergência", str(div)), ("Contribuição declarada a menor", _brl(max(dif_tot, 0)))],
                achados, [_p("eSocial", "Retifique o evento de remuneração (S-1200) de cada trabalhador da competência divergente."),
                          _p("eSocial", "Reabra e feche de novo o movimento (S-1298 e S-1299)."),
                          _p("DCTFWeb", "A DCTFWeb retificadora é gerada a partir do fechamento: confira e transmita."),
                          _p("DCTFWeb", "Emita o DARF da diferença pela própria DCTFWeb; se houve pagamento a maior, use a compensação.")],
                {"colunas": ["Competência", "Base folha", "Base eSocial", "Dif. base", "Dif. contribuição", "Situação"], "linhas": linhas})


def retencao(d, hoje):
    rows, linhas, achados, mais, menos = _linhas(d, "competencia", "remuneracao", "descontado"), [], [], 0.0, 0.0
    for r in rows:
        c = _comp(r["competencia"])
        rem, desc, outros = _n(r["remuneracao"]), _n(r["descontado"]), _n(r.get("outros_vinculos"))
        tt = teto(c)
        if tt is None:
            achados.append(_a("alerta", f"{r['competencia']}: fora das tabelas de 2019 a 2026; não conferida."))
            continue
        # com outro vínculo, a empresa desconta só sobre o que falta até o teto (proporcional quando o total passa do teto)
        tot = contrib_empregado(min(rem + outros, tt), c)
        devido = round(tot * rem / (rem + outros), 2) if outros > 0 else contrib_empregado(rem, c)
        dif = round(desc - devido, 2)
        nome = r.get("trabalhador") or "-"
        linhas.append([r["competencia"], nome, _brl(rem), _brl(devido), _brl(desc), _brl(dif)])
        if dif > 1:
            mais += dif
            achados.append(_a("alerta", f"{r['competencia']} · {nome}: descontado {_brl(dif)} a mais; devolva ao trabalhador ou compense."))
        elif dif < -1:
            menos += -dif
            achados.append(_a("erro", f"{r['competencia']} · {nome}: descontado {_brl(-dif)} a menos; a empresa responde pela diferença (Lei 8.212/1991, art. 33, § 5º)."))
    if not any(a["nivel"] != "ok" for a in achados):
        achados.append(_a("ok", "Os descontos conferem com a tabela progressiva e o teto."))
    return _res("Conferência de retenção", [("Linhas conferidas", str(len(linhas))), ("Descontado a mais", _brl(mais)), ("Descontado a menos", _brl(menos))],
                achados, [_p("Folha", "Corrija o cálculo do desconto na folha (tabela progressiva por faixa, limitada ao teto)."),
                          _p("eSocial", "Trabalhador com outro emprego: registre a remuneração do outro vínculo no S-1200 (grupo de múltiplos vínculos)."),
                          _p("eSocial e DCTFWeb", "Retifique as competências erradas; o desconto a menor é recolhido pela empresa com acréscimos."),
                          _p("Folha", "Devolva ao trabalhador o que foi descontado a mais e compense na DCTFWeb.")],
                {"colunas": ["Competência", "Trabalhador", "Remuneração", "Devido", "Descontado", "Diferença"], "linhas": linhas}, aviso=AVISO_TAB)


CPRB_FATOR = {2024: (1.0, 0.0), 2025: (0.8, 0.05), 2026: (0.6, 0.10), 2027: (0.4, 0.15)}  # Lei 14.973/2024: reoneração gradual


def desoneracao(d, hoje):
    rec, folha, aliq = _n(d.get("receita_bruta")), _n(d.get("folha")), _n(d.get("aliquota_cprb")) / 100
    ano = int(_n(d.get("ano")) or hoje.year)
    if rec <= 0 or folha <= 0 or not 0 < aliq <= 0.045:
        raise Entrada("Informe a receita bruta, a folha do mês e a alíquota da CPRB do setor (de 1% a 4,5%).")
    cheia = round(folha * 0.20, 2)
    if ano >= 2028:
        return _res("Simulação de desoneração", [("Ano", str(ano)), ("Contribuição sobre a folha (20%)", _brl(cheia))],
                    [_a("alerta", "A partir de 2028 a contribuição sobre a receita deixa de existir (Lei 14.973/2024): só há a contribuição de 20% sobre a folha.")], [])
    fr, ff = CPRB_FATOR.get(ano, (1.0, 0.0))
    deso = round(rec * aliq * fr + folha * ff, 2)
    eco = round(cheia - deso, 2)
    melhor = "desonerada (sobre a receita)" if eco > 0 else "sobre a folha"
    return _res("Simulação de desoneração",
                [("Ano", str(ano)), ("Sobre a folha (20%)", _brl(cheia)), ("Desonerada no ano", _brl(deso)), ("Diferença no mês", _brl(abs(eco))), ("Diferença no ano", _brl(abs(eco) * 12)),
                 ("Opção mais barata", melhor)],
                [_a("ok" if eco > 0 else "alerta", f"Em {ano}, a opção {melhor} custa {_brl(abs(eco))} a menos por mês."),
                 _a("alerta", f"Regra de {ano}: {int(fr * 100)}% da alíquota sobre a receita" + (f" + {int(ff * 100)}% sobre a folha" if ff else "") + " (Lei 14.973/2024)."),
                 _a("alerta", "A opção vale para o ano inteiro e é feita no pagamento de janeiro (Lei 12.546/2011, art. 9º, § 13). Confira se a atividade está entre as que podem optar.")],
                [_p("Planejamento", "Repita a simulação com a receita e a folha médias do ano, não só de um mês."),
                 _p("DCTFWeb", "A opção é feita pelo pagamento da contribuição de janeiro (ou do primeiro mês de atividade)."),
                 _p("eSocial e EFD-Reinf", "Informe a CPRB na EFD-Reinf (R-2060) e marque a empresa como desonerada no eSocial (S-1000).")])


def compensacao(d, hoje):
    rows, linhas, achados, saldo_tot, presc_tot = _linhas(d, "competencia", "valor_indevido", "data_pagamento"), [], [], 0.0, 0.0
    for r in rows:
        dp = _data(r["data_pagamento"])
        if not dp:
            raise Entrada(f"Competência {r['competencia']}: data do pagamento no formato dd/mm/aaaa.")
        v, comp = _n(r["valor_indevido"]), _n(r.get("compensado"))
        limite = date(dp.year + 5, dp.month, min(dp.day, 28))
        saldo = round(v - comp, 2)
        sit = "ok"
        if comp - v > 1:
            sit = "excesso"
            achados.append(_a("erro", f"{r['competencia']}: compensado {_brl(comp)} acima do crédito de {_brl(v)} (sem contar a Selic); risco de glosa e multa de 50% (Lei 8.212/1991, art. 89, § 10)."))
        elif hoje > limite and saldo > 0:
            sit = "prescrito"
            presc_tot += saldo
            achados.append(_a("erro", f"{r['competencia']}: o saldo de {_brl(saldo)} prescreveu em {_dt(limite)} (5 anos do pagamento, CTN art. 168)."))
        else:
            saldo_tot += max(saldo, 0)
            if saldo > 0 and (limite - hoje).days <= 180:
                achados.append(_a("alerta", f"{r['competencia']}: use o saldo de {_brl(saldo)} até {_dt(limite)}."))
        linhas.append([r["competencia"], _dt(dp), _brl(v), _brl(comp), _brl(saldo), _dt(limite), sit])
    if not achados:
        achados.append(_a("ok", "Créditos dentro do prazo e compensações dentro do saldo."))
    return _res("Conferência de compensação", [("Saldo ainda utilizável", _brl(saldo_tot)), ("Saldo prescrito", _brl(presc_tot))], achados,
                [_p("Documentação", "Guarde a prova do pagamento indevido (guia, folha e a retificação que gerou o crédito)."),
                 _p("DCTFWeb / PER/DCOMP Web", "Declare a compensação na DCTFWeb (crédito previdenciário de origem eSocial) ou pelo PER/DCOMP Web."),
                 _p("Cálculo", "O crédito é corrigido pela Selic do mês seguinte ao pagamento até o mês anterior à compensação, mais 1% no mês da compensação."),
                 _p("Prazo", "Use cada crédito antes de 5 anos da data do pagamento.")],
                {"colunas": ["Competência", "Pago em", "Indevido", "Compensado", "Saldo", "Usar até", "Situação"], "linhas": linhas})


ADICIONAL = {15: .12, 20: .09, 25: .06}  # Lei 8.212/1991, art. 22, II + Lei 8.213/1991, art. 57, § 6º


def passivo(d, hoje):
    rows, linhas, achados, tot = _linhas(d, "funcao", "trabalhadores", "salario_medio"), [], [], 0.0
    for r in rows:
        anos = int(_n(r.get("anos_especial")))
        nt, sal, meses = int(_n(r["trabalhadores"])), _n(r["salario_medio"]), min(int(_n(r.get("meses")) or 60), 60)
        recolhe = str(r.get("recolhe_adicional") or "").lower().startswith("s")
        devido = round(sal * nt * ADICIONAL.get(anos, 0) * meses, 2) if anos in ADICIONAL and not recolhe else 0.0
        tot += devido
        linhas.append([r["funcao"], str(nt), str(anos or "-"), "sim" if recolhe else "não", _brl(devido)])
        if devido:
            achados.append(_a("erro", f"{r['funcao']}: exposição de {anos} anos sem o adicional de {int(ADICIONAL[anos] * 100)}% — {_brl(devido)} em {meses} meses."))
        if str(r.get("ltcat_atualizado") or "").lower().startswith("n"):
            achados.append(_a("alerta", f"{r['funcao']}: laudo ambiental desatualizado; sem ele a empresa não prova a ausência de exposição."))
    multa = round(tot * 0.75, 2)
    if not achados:
        achados.append(_a("ok", "Sem passivo de adicional nas funções informadas."))
    return _res("Diagnóstico de passivo previdenciário", [("Adicional não recolhido (até 5 anos)", _brl(tot)), ("Multa de ofício estimada (75%)", _brl(multa)),
                                                        ("Total estimado sem juros", _brl(tot + multa))], achados,
                [_p("Laudos", "Atualize o LTCAT/PGR das funções expostas e confira o código de exposição informado no eSocial (S-2240)."),
                 _p("Regularização", "Confessar e recolher antes de fiscalização afasta a multa de ofício de 75%: fica a multa de mora (até 20%) e a Selic."),
                 _p("DCTFWeb", "Retifique os eventos das competências não decaídas e recolha a diferença pela DCTFWeb."),
                 _p("Prazo", "A cobrança alcança os últimos 5 anos; meses mais antigos estão decaídos.")],
                {"colunas": ["Função", "Trabalhadores", "Anos especiais", "Recolhe adicional", "Passivo"], "linhas": linhas},
                aviso="Estimativa: salário médio × trabalhadores × alíquota × meses; juros pela Selic não incluídos.")


IDADE_MIN = {0: (65, 62), 25: (60, 60), 20: (58, 58), 15: (55, 55)}  # EC 103/2019: geral (H, M) e especial por idade mínima


def envelhecimento(d, hoje):
    rows, linhas, faixas = _linhas(d, "nome", "nascimento", "sexo"), [], {"Já atingiu": 0, "Em até 12 meses": 0, "Em até 24 meses": 0, "Em até 5 anos": 0, "Mais de 5 anos": 0}
    idades = []
    for r in rows:
        nasc = _data(r["nascimento"])
        if not nasc:
            raise Entrada(f"{r['nome']}: data de nascimento no formato dd/mm/aaaa.")
        esp = int(_n(r.get("anos_especial")))
        h = str(r["sexo"]).lower().startswith("m") and not str(r["sexo"]).lower().startswith("mu")
        idade_min = IDADE_MIN.get(esp, IDADE_MIN[0])[0 if h else 1]
        alvo = date(nasc.year + idade_min, nasc.month, min(nasc.day, 28))
        meses = (alvo.year - hoje.year) * 12 + alvo.month - hoje.month
        idade = hoje.year - nasc.year - ((hoje.month, hoje.day) < (nasc.month, nasc.day))
        idades.append(idade)
        f = "Já atingiu" if meses <= 0 else "Em até 12 meses" if meses <= 12 else "Em até 24 meses" if meses <= 24 else "Em até 5 anos" if meses <= 60 else "Mais de 5 anos"
        faixas[f] += 1
        linhas.append([r["nome"], str(idade), f"{idade_min} anos" + (" (especial)" if esp else ""), _dt(alvo), f])
    linhas.sort(key=lambda x: x[3][6:] + x[3][3:5] + x[3][:2])
    perto = faixas["Já atingiu"] + faixas["Em até 12 meses"] + faixas["Em até 24 meses"]
    return _res("Idade do quadro", [("Pessoas", str(len(rows))), ("Idade média", f"{sum(idades) / len(idades):.0f} anos"), ("Chegam à idade mínima em até 2 anos", str(perto))] +
                [(k, str(v)) for k, v in faixas.items()],
                [_a("alerta" if perto else "ok", f"{perto} pessoa(s) chegam à idade mínima de aposentadoria em até 2 anos." if perto else "Ninguém chega à idade mínima nos próximos 2 anos."),
                 _a("alerta", "Idade mínima é só um dos requisitos: o tempo de contribuição de cada pessoa decide a data real.")],
                [_p("RH", "Confira na convenção coletiva se há estabilidade pré-aposentadoria para quem está a 12 ou 24 meses."),
                 _p("PPP", "Entregue o PPP atualizado a quem trabalhou exposto: ele é pedido no requerimento ao INSS."),
                 _p("Planejamento", "Planeje a sucessão das funções com mais pessoas perto da aposentadoria.")],
                {"colunas": ["Nome", "Idade", "Idade mínima", "Atinge em", "Faixa"], "linhas": linhas}, aviso="Idade mínima pela regra permanente da EC 103/2019; regras de transição podem antecipar.")


GFIP_ANOS = {"02": 15, "03": 20, "04": 25, "06": 15, "07": 20, "08": 25}


def exposicao(d, hoje):
    rows, linhas, achados, precedentes = _linhas(d, "funcao", "agente"), [], [], set()
    for r in rows:
        med, lim = _n(r.get("medicao")), _n(r.get("limite"))
        anos = int(_n(r.get("anos_especial")))
        exposto = (med > lim > 0) or (anos in ADICIONAL and not (lim > 0 and med <= lim))
        cod = re.sub(r"\D", "", str(r.get("codigo_gfip") or ""))[:2].zfill(2) if str(r.get("codigo_gfip") or "").strip() else ""
        epi = str(r.get("epi_eficaz") or "").lower().startswith("s")
        ruido = "ruído" in str(r["agente"]).lower() or "ruido" in str(r["agente"]).lower()
        risco = "alto" if exposto and cod in ("", "00", "01", "05") else "médio" if exposto else "baixo"
        if exposto and cod in ("00", "01", "05"):
            achados.append(_a("erro", f"{r['funcao']}: exposição acima do limite ({r['agente']}) com código de exposição {cod}, sem adicional — passivo e PPP incoerente."))
        if not exposto and cod in GFIP_ANOS:
            achados.append(_a("alerta", f"{r['funcao']}: código {cod} sem exposição acima do limite na medição informada; a empresa pode estar recolhendo adicional sem necessidade."))
        if exposto and ruido and epi:
            precedentes.add("STF, Tema 555 (ARE 664.335): no ruído acima do limite, o EPI eficaz não afasta o tempo especial.")
            achados.append(_a("alerta", f"{r['funcao']}: ruído acima do limite — o EPI declarado eficaz não afasta o tempo especial nem o adicional."))
        la = int(_n(r.get("ltcat_ano")))
        if la and hoje.year - la > 2:
            achados.append(_a("alerta", f"{r['funcao']}: laudo de {la}; o PGR deve ser revisto ao menos a cada 2 anos (NR-1)."))
        linhas.append([r["funcao"], r.get("setor") or "-", str(int(_n(r.get("trabalhadores"))) or "-"), r["agente"], cod or "-", risco])
    if not achados:
        achados.append(_a("ok", "Medições, códigos de exposição e laudos coerentes nas funções informadas."))
    return _res("Risco por função", [("Funções", str(len(rows))), ("Risco alto", str(sum(1 for x in linhas if x[-1] == "alto"))), ("Risco médio", str(sum(1 for x in linhas if x[-1] == "médio")))],
                achados, [_p("Laudos", "Revise o LTCAT/PGR das funções em risco alto e médio."),
                          _p("eSocial", "Ajuste o evento S-2240 (condições ambientais) e o código de exposição de cada trabalhador."),
                          _p("Recolhimento", "Recolha o adicional das funções expostas e estime o passivo no Diagnóstico de passivo."),
                          _p("PPP", "Emita PPP coerente com o laudo para quem trabalha ou trabalhou nessas funções.")],
                {"colunas": ["Função", "Setor", "Pessoas", "Agente", "Código", "Risco"], "linhas": linhas}, precedentes=sorted(precedentes))


def auto(d, hoje):
    ci = _data(d.get("data_ciencia"))
    if not ci:
        raise Entrada("Informe a data da ciência do auto (dd/mm/aaaa).")
    princ, multa, juros = _n(d.get("valor_principal")), _n(d.get("multa")), _n(d.get("juros"))
    prazo = ci + timedelta(days=30)
    dias = (prazo - hoje).days
    oficio = str(d.get("tipo_multa") or "oficio") == "oficio"
    achados = [_a("erro" if dias < 0 else "alerta" if dias <= 10 else "ok",
                  f"Prazo da impugnação: {_dt(prazo)} (30 dias da ciência, Decreto 70.235/1972, art. 15) — " + ("vencido." if dias < 0 else f"faltam {dias} dia(s)."))]
    c1, c2 = _comp(d.get("competencia_inicial")), _comp(d.get("competencia_final"))
    decaidas = []
    if c1 and c2:
        y, m = c1
        while (y, m) <= c2:
            # sem pagamento: 5 anos contados do 1º dia do ano seguinte ao do vencimento (CTN, art. 173, I); com pagamento parcial, do fato gerador (art. 150, § 4º)
            venc_y = y + (1 if m == 12 else 0)
            if ci >= date(venc_y + 6, 1, 1) or (str(d.get("houve_pagamento") or "").lower().startswith("s") and ci > date(y + 5, m, 28)):
                decaidas.append(_ct((y, m)))
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    if decaidas:
        achados.append(_a("erro", f"Competências possivelmente decaídas (fora dos 5 anos): {', '.join(decaidas[:24])}{'…' if len(decaidas) > 24 else ''}. Argumento de defesa."))
    resumo = [("Principal", _brl(princ)), ("Multa", _brl(multa)), ("Juros", _brl(juros)), ("Total", _brl(princ + multa + juros)), ("Impugnar até", _dt(prazo))]
    if oficio and multa:
        resumo += [("Pagando em 30 dias (multa −50%)", _brl(princ + multa * .5 + juros)), ("Parcelando em 30 dias (multa −40%)", _brl(princ + multa * .6 + juros))]
        achados.append(_a("alerta", "Multa de ofício: redução de 50% pagando ou 40% parcelando em até 30 dias da ciência (Lei 8.218/1991, art. 6º). Impugnar mantém reduções menores depois."))
    achados += [_a("alerta", "Confira se a base inclui verba indenizatória (ex.: aviso prévio indenizado — STJ, Tema 478) ou verba sem habitualidade."),
                _a("alerta", "Confira se cada competência e cada trabalhador cobrado tem prova no relatório fiscal; falta de motivação é nulidade.")]
    erros = [x.strip(" -•") for x in str(d.get("erros") or "").splitlines() if x.strip(" -•")]
    contrib, cnpj, num = d.get("contribuinte") or "[razão social]", d.get("cnpj") or "[CNPJ]", d.get("numero") or "[número do auto/processo]"
    itens, n = [], 1
    if decaidas:
        itens.append(f"{n}. DA DECADÊNCIA. O lançamento alcança competências fora do prazo de 5 anos (CTN, art. 173, I, e art. 150, § 4º), "
                     f"pois a ciência ocorreu em {_dt(ci)}: {', '.join(decaidas)}. Esses valores devem ser excluídos do lançamento.")
        n += 1
    for e in erros:
        itens.append(f"{n}. {e[0].upper() + e[1:]}{'' if e.endswith('.') else '.'}")
        n += 1
    itens.append(f"{n}. DA BASE DE CÁLCULO. Requer-se a conferência de cada rubrica incluída na base, com exclusão das verbas de natureza indenizatória "
                 "ou sem habitualidade (ex.: aviso prévio indenizado — STJ, Tema 478), e a demonstração, trabalhador a trabalhador, do valor exigido.")
    n += 1
    itens.append(f"{n}. DA MOTIVAÇÃO. O relatório fiscal deve indicar, para cada competência, o fato, a prova e o dispositivo infringido; "
                 "a falta desses elementos cerceia a defesa e gera nulidade (Decreto 70.235/1972, art. 59, II).")
    if oficio and multa:
        n += 1
        itens.append(f"{n}. DA MULTA. Subsidiariamente, afastadas as competências decaídas e as verbas indevidas, a multa deve ser recalculada sobre o valor remanescente.")
    texto = (f"ILUSTRÍSSIMO(A) SENHOR(A) DELEGADO(A) DA DELEGACIA DE JULGAMENTO DA RECEITA FEDERAL DO BRASIL\n\nAuto de infração / processo nº {num}\n\n"
             f"{contrib}, inscrita no CNPJ sob o nº {cnpj}, cientificada em {_dt(ci)}, vem, no prazo do art. 15 do Decreto 70.235/1972, apresentar IMPUGNAÇÃO "
             f"ao lançamento{(' (' + d['descricao'] + ')') if d.get('descricao') else ''}, no valor total de {_brl(princ + multa + juros)}, pelas razões a seguir.\n\n"
             "I — DOS FUNDAMENTOS\n\n" + "\n\n".join(itens) +
             "\n\nII — DOS PEDIDOS\n\nDiante do exposto, requer:\n" + "\n".join(f"{'abcde'[i]}) {p}" for i, p in enumerate(
                 (["o reconhecimento da decadência das competências indicadas, com exclusão dos valores correspondentes;"] if decaidas else []) +
                 ["a exclusão das verbas e valores apontados como indevidos;", "a realização de diligência/perícia, se necessária, para apurar a base de cálculo correta;",
                  "a improcedência do lançamento, total ou parcial, e o recálculo da multa e dos juros sobre o que restar."])) + "\n\n"
             f"Junta: auto de infração, relatório fiscal, folhas de pagamento e guias do período.\n\nTermos em que pede deferimento.\n\n{_dt(hoje)}\n\n"
             f"_______________________\n{contrib}\nResponsável legal / procurador")
    return _res("Leitura do auto de infração e minuta de defesa", resumo, achados,
                [_p("e-CAC", "Abra o processo em e-CAC > Processos Digitais (e-Processo) e baixe o relatório fiscal completo."),
                 _p("Decisão", f"Escolha até {_dt(prazo)}: pagar ou parcelar com redução da multa, ou impugnar."),
                 _p("e-CAC", "Para impugnar: e-Processo > Solicitar juntada de documentos > tipo Impugnação, com a defesa em PDF e as provas."),
                 _p("Acompanhamento", "A decisão é da DRJ; cabe recurso ao CARF em 30 dias da ciência da decisão.")],
                {"colunas": ["Competência decaída"], "linhas": [[x] for x in decaidas]} if decaidas else None,
                texto=texto, aviso="Leitura técnica de apoio e minuta de impugnação: confira cada fato e assine como responsável técnico antes de protocolar no e-CAC.")


# ---------------------------------------------------------------- advogado: carta de concessão e pagamento
ESPECIES = {"idade": "Aposentadoria por idade (regra permanente)", "tempo_transicao": "Aposentadoria (transição por pontos/idade/tempo)", "pedagio_100": "Pedágio de 100%",
            "especial": "Aposentadoria especial", "incapacidade": "Incapacidade permanente (não acidentária)", "incapacidade_acidente": "Incapacidade permanente acidentária",
            "auxilio": "Auxílio por incapacidade temporária"}


def carta(d, hoje):
    esp, dib = d.get("especie"), _data(d.get("dib"))
    sb, rmi, anos = _n(d.get("salario_beneficio")), _n(d.get("rmi")), _n(d.get("tempo_anos"))
    if esp not in ESPECIES or not dib or sb <= 0 or rmi <= 0:
        raise Entrada("Informe o tipo do benefício, a DIB, o salário de benefício e a renda mensal inicial da carta.")
    h = str(d.get("sexo") or "").lower().startswith("m") and not str(d.get("sexo")).lower().startswith("mu")
    c = (dib.year, dib.month)
    if esp in ("pedagio_100", "incapacidade_acidente"):
        coef = 1.0
    elif esp == "auxilio":
        coef = .91
    else:
        base = 15 if (esp == "especial" and int(_n(d.get("anos_especial"))) == 15) or (not h and esp != "especial") else 20
        coef = min(.60 + .02 * max(int(anos) - base, 0), 1.0)
    esperado = round(sb * coef, 2)
    tt, mn = teto(c), sm(c)
    if tt:
        esperado = min(esperado, tt)
    if mn:
        esperado = max(esperado, mn)
    dif = round(rmi - esperado, 2)
    achados = []
    if dib < date(2019, 11, 13):
        achados.append(_a("alerta", "DIB anterior à EC 103/2019: o cálculo segue a regra antiga (80% maiores salários e fator previdenciário); esta conferência não se aplica."))
    elif abs(dif) <= 1:
        achados.append(_a("ok", f"A renda inicial confere: {_brl(sb)} × {coef * 100:.0f}% = {_brl(esperado)}."))
    else:
        achados.append(_a("erro" if dif < 0 else "alerta", f"A carta traz {_brl(rmi)}; pela regra o esperado é {_brl(esperado)} ({coef * 100:.0f}% do salário de benefício). Diferença de {_brl(abs(dif))} por mês."))
    media = _n(d.get("media_calculada"))
    if media and abs(media - sb) / sb > .01:
        achados.append(_a("erro" if media > sb else "alerta", f"Sua média dos salários ({_brl(media)}) difere do salário de benefício da carta ({_brl(sb)}). Confira salários faltando no período básico de cálculo."))
    if esp == "auxilio":
        achados.append(_a("alerta", "No auxílio, a renda também é limitada à média dos 12 últimos salários de contribuição (Lei 8.213/1991, art. 29, § 10)."))
    if esp == "tempo_transicao":
        achados.append(_a("alerta", "Na transição por pedágio de 50% entra o fator previdenciário: confira o fator da carta à parte."))
    der = _data(d.get("der"))
    if der and dib > der:
        achados.append(_a("erro", f"DIB ({_dt(dib)}) depois da DER ({_dt(der)}): o benefício deveria começar na data do pedido, com atrasados desde a DER."))
    return _res("Conferência da carta de concessão", [("Coeficiente aplicável", f"{coef * 100:.0f}%"), ("Renda esperada", _brl(esperado)), ("Renda da carta", _brl(rmi)),
                                                     ("Diferença mensal", _brl(dif))], achados,
                [_p("Meu INSS", "Baixe a carta de concessão com a memória de cálculo e o CNIS com remunerações."),
                 _p("Conferência", "Compare salário a salário do período básico de cálculo; salário faltando muda a média."),
                 _p("Meu INSS", "Divergência confirmada: Novo pedido > 'Revisão' — prazo de 10 anos do primeiro pagamento (Lei 8.213/1991, art. 103)."),
                 _p("Recurso", "Benefício concedido há menos de 30 dias: cabe recurso à Junta de Recursos.")])


def pagamento(d, hoje, requerimento=False):
    rows = _linhas(d, "competencia", "bruto")
    r = _ext.analisar([{"competencia": x["competencia"], "bruto": _n(x["bruto"]), "liquido": _n(x.get("liquido")) or _n(x["bruto"]), "descontos": []} for x in rows], hoje, d.get("inicio") or None)
    achados = [_a("ok" if a["tipo"] == "ok" else "erro", a["texto"]) for a in r.get("achados", [])] or [_a("ok", "Pagamentos regulares nos meses informados.")]
    faltam = [a for a in r.get("achados", []) if a["tipo"] in ("sem_pagamento", "a_menor")]
    texto = None
    if requerimento:
        nome, nb = d.get("titular") or "[nome do titular]", d.get("nb") or "[número do benefício]"
        meses = "\n".join(f"- {a['texto']}" for a in faltam) or "- (nenhuma falha encontrada nos meses informados)"
        texto = (f"Ao Instituto Nacional do Seguro Social — INSS\n\nRequerente: {nome}\nBenefício nº {nb}\n\nAssunto: pagamento de valores não recebidos\n\n"
                 f"O requerente é titular do benefício acima e, conferindo o histórico de créditos, constatou o seguinte:\n{meses}\n\n"
                 "Requer o pagamento dos valores não recebidos (ou recebidos a menor), com correção monetária, ou a indicação do motivo do não pagamento. "
                 f"Junta o extrato de pagamentos.\n\nTermos em que pede deferimento.\n\n{_dt(hoje)}\n\n_______________________\n{nome}")
    return _res("Requerimento de pagamento não recebido" if requerimento else "Conferência de pagamento", [("Meses lidos", str(r.get("meses_lidos", len(rows)))), ("Falhas encontradas", str(len(faltam)))],
                achados, [_p("Meu INSS", "Baixe o Histórico de Créditos (Extrato de pagamento) do período inteiro."),
                          _p("Meu INSS", "Novo pedido > 'Solicitar pagamento de benefício não recebido' (ou 'Revisão', conforme o caso) e anexe o requerimento e o extrato."),
                          _p("Banco", "Mês sem pagamento pode ser crédito devolvido pelo banco (conta encerrada ou prova de vida): confira no banco também."),
                          _p("Acompanhamento", "Sem resposta em 45 dias, cabe reclamação na Ouvidoria (135) ou ação no Juizado Especial Federal.")], texto=texto)


BENEFICIOS = {
    "idade": ("Aposentadoria por idade", ["Documento com foto e CPF", "CNIS", "Carteira de Trabalho", "Carnês de contribuição, se houver"]),
    "tempo": ("Aposentadoria (regras de transição)", ["Documento com foto e CPF", "CNIS", "Carteira de Trabalho", "Certidão de tempo de serviço público, se houver"]),
    "especial": ("Aposentadoria especial", ["Documento com foto e CPF", "CNIS", "Carteira de Trabalho", "PPP de cada empresa", "LTCAT, se a empresa fornecer"]),
    "incapacidade": ("Benefício por incapacidade", ["Documento com foto e CPF", "Laudo médico com CID, data e CRM", "Exames e atestados", "Carteira de Trabalho"]),
    "pensao": ("Pensão por morte", ["Certidão de óbito", "Documento do dependente", "Certidão de casamento ou prova de união estável", "Documentos do falecido"]),
    "maternidade": ("Salário-maternidade", ["Documento com foto e CPF", "Certidão de nascimento ou termo de adoção", "Atestado médico (afastamento antes do parto)"]),
    "bpc": ("Benefício assistencial (BPC/LOAS)", ["Documento com foto e CPF de todos da casa", "Cadastro Único atualizado", "Laudos médicos (pessoa com deficiência)"]),
}


def requerimento_beneficio(d, hoje):
    b = BENEFICIOS.get(d.get("beneficio"))
    if not b:
        raise Entrada("Escolha o benefício.")
    nome, docs = b
    return _res(f"Requerimento: {nome}", [("Benefício", nome), ("Documentos", str(len(docs)))],
                [_a("alerta", "A data do pedido (DER) define o início dos atrasados: pedir cedo protege o trabalhador, mesmo com documento faltando.")] +
                [_a("alerta", f"Separe: {x}.") for x in docs],
                [_p("Meu INSS", "Entre com a conta gov.br do trabalhador (ou com procuração cadastrada)."),
                 _p("Meu INSS", f"Toque em 'Novo pedido' e pesquise '{nome}'."),
                 _p("Meu INSS", "Atualize telefone e e-mail; marque se há atividade especial, rural ou deficiência."),
                 _p("Meu INSS", "Anexe os documentos em PDF legível, um por arquivo, e envie."),
                 _p("Meu INSS", "Anote o número do protocolo e acompanhe em 'Consultar pedidos'; responda exigência em até 30 dias.")])


# ---------------------------------------------------------------- isenção de IR por doença grave (Lei 7.713/1988, art. 6º, XIV e XXI)
DOENCAS = ["Moléstia profissional", "Tuberculose ativa", "Alienação mental", "Esclerose múltipla", "Neoplasia maligna (câncer)", "Cegueira (inclusive monocular)",
           "Hanseníase", "Paralisia irreversível e incapacitante", "Cardiopatia grave", "Doença de Parkinson", "Espondiloartrose anquilosante", "Nefropatia grave",
           "Hepatopatia grave", "Doença de Paget em estado avançado", "Contaminação por radiação", "AIDS/HIV", "Fibrose cística (mucoviscidose)"]


def isencao_ir(d, hoje):
    dl = _data(d.get("data_laudo"))
    if d.get("doenca") not in DOENCAS:
        raise Entrada("Escolha a doença na lista da lei (a lista é fechada).")
    if not dl or dl > hoje:
        raise Entrada("Informe a data em que o laudo diz que a doença começou (dd/mm/aaaa).")
    rows = _linhas(d, "ano", "ir_retido")
    limite = hoje.year - 5  # retificação e restituição: até 5 anos
    linhas, tot, achados, ult, blocos = [], 0.0, [], 0.0, []
    cnpj = d.get("cnpj_fonte") or "29.979.036/0001-40"
    fonte = d.get("nome_fonte") or "Instituto Nacional do Seguro Social — INSS"
    idoso = str(d.get("tem_65") or "").lower().startswith("s")
    for r in sorted(rows, key=lambda x: int(_n(x["ano"]))):
        ano, ir = int(_n(r["ano"])), _n(r["ir_retido"])
        if ano > hoje.year:
            achados.append(_a("alerta", f"{ano}: ano que ainda não terminou ou não começou; não entra na conta."))
            continue
        if ano < dl.year:
            linhas.append([str(ano), _brl(ir), "0%", _brl(0), "antes do laudo"])
            continue
        frac = (13 - dl.month) / 12 if ano == dl.year else 1.0
        v = round(ir * frac, 2)
        if ano < limite:
            linhas.append([str(ano), _brl(ir), f"{frac * 100:.0f}%", _brl(0), "prescrito"])
            achados.append(_a("alerta", f"{ano}: fora dos 5 anos — na via administrativa não volta mais."))
            continue
        tot += v
        ult = ir if ano >= hoje.year - 1 else ult
        linhas.append([str(ano), _brl(ir), f"{frac * 100:.0f}%", _brl(v), "a restituir"])
        rend, d13, ir13 = _n(r.get("rendimento")), _n(r.get("decimo_terceiro")), _n(r.get("ir_13"))
        isento, trib = round(rend * frac, 2), round(rend * (1 - frac), 2)
        itens = [{"rotulo": "Declaração", "valor": f"Exercício {ano + 1} (ano-calendário {ano}) — marque 'Declaração retificadora' e informe o número do recibo da original"},
                 {"rotulo": "Rendimentos Isentos e Não Tributáveis > código 11 (moléstia grave)", "valor": f"Fonte {fonte}, CNPJ {cnpj} · valor {_brl(isento + (d13 if dl.year < ano or dl.month <= 11 else round(d13 * frac, 2)))}" if rend else "Valor isento do informe de rendimentos (proventos desde o mês do laudo + 13º)"},
                 {"rotulo": "Rendimentos Tributáveis Recebidos de PJ > fonte " + cnpj, "valor": f"Rendimentos {_brl(trib)}" + (" (meses antes do laudo)" if trib else " (zero)") + f" · Imposto retido na fonte {_brl(ir)} (mantenha o valor do informe)"},
                 {"rotulo": "Contribuição previdenciária oficial (mesma fonte)", "valor": "Mantenha o valor do informe de rendimentos"}]
        if d13:
            itens.append({"rotulo": "Rendimentos Sujeitos à Tributação Exclusiva > 13º salário", "valor": f"Retire o 13º daqui (ele entra no código 11)" +
                          (f" · o IR de {_brl(ir13)} retido sobre o 13º, em regra, não volta pela declaração: peça pelo PER/DCOMP Web" if ir13 else "")})
        if idoso:
            itens.append({"rotulo": "Isentos > código 10 (parcela isenta de 65 anos ou mais)", "valor": "Retire a parcela de 65 anos da mesma fonte para não lançar o mesmo valor duas vezes"})
        itens.append({"rotulo": "Resultado esperado", "valor": f"Restituição de cerca de {_brl(v)} neste ano (mais a Selic), se não houver outra renda tributável"})
        blocos.append({"titulo": f"Retificadora {ano + 1} (ano-calendário {ano})", "itens": itens})
    achados.insert(0, _a("ok" if tot else "alerta", f"Restituição estimada: {_brl(tot)} desde {_dt(dl)}, mais a Selic que a Receita acrescenta." if tot else "Não há imposto a restituir nos anos informados."))
    achados += [_a("alerta", "A isenção vale para aposentadoria, pensão e reforma. Salário de quem ainda trabalha continua tributado (STJ, Tema 1.037)."),
                _a("alerta", "No ano do laudo, a conta é proporcional aos meses a partir do mês do laudo; confira os informes mês a mês se a renda variou.")]
    if ult:
        achados.append(_a("ok", f"Daqui em diante, deixa de ser retido cerca de {_brl(ult / 12)} por mês."))
    return _res("Isenção de IR por doença grave", [("Doença", d["doenca"]), ("Desde", _dt(dl)), ("Restituição estimada", _brl(tot))], achados,
                [_p("Médico", "Obtenha laudo de serviço médico oficial (SUS, INSS, perícia do Estado/Município) com CID, data do início da doença e, se for controlável, prazo de validade."),
                 _p("Meu INSS ou fonte pagadora", "Peça a isenção: no Meu INSS, Novo pedido > 'Isenção de Imposto de Renda' e anexe o laudo. Previdência privada ou regime próprio: peça ao RH/fundo."),
                 _p("Programa do IR", "Para cada ano a restituir, faça a declaração retificadora: mova os proventos para 'Rendimentos Isentos' > item 'Pensão, proventos de aposentadoria ou reforma por moléstia grave'."),
                 _p("Programa do IR", "Em 'Rendimentos Tributáveis', mantenha a fonte pagadora com rendimento zero e o imposto retido do informe: é ele que volta."),
                 _p("e-CAC", "Acompanhe em 'Meu Imposto de Renda'; a restituição sai nos lotes, com Selic."),
                 _p("Se negar", "Negada a isenção ou passados os 5 anos administrativos, cabe ação na Justiça Federal; lá o laudo particular serve (STJ, Súmula 598).")],
                {"colunas": ["Ano", "IR retido", "Parte isenta", "A restituir", "Situação"], "linhas": linhas},
                precedentes=["STJ, Súmula 598: laudo oficial é dispensável em juízo se a doença estiver provada.",
                             "STJ, Súmula 627: não é preciso ter sintomas atuais nem recidiva para manter a isenção.",
                             "STJ, Tema 1.037: a isenção não alcança rendimentos de quem está em atividade."],
                aviso="Estimativa sem a Selic e sem refazer a declaração inteira; o valor final sai da retificadora de cada ano. "
                      "No ano do laudo, a divisão entre isento e tributável é proporcional aos meses: use os valores mês a mês do informe se tiver.", blocos=blocos)


# ---------------------------------------------------------------- restituição da contribuição acima do teto (vários vínculos)
def restituicao_teto(d, hoje):
    rows = _linhas(d, "competencia", "remuneracao", "descontado")
    por = {}
    for r in rows:
        por.setdefault(_comp(r["competencia"]), []).append(r)
    linhas, tot, achados = [], 0.0, []
    for c in sorted(por):
        rs = por[c]
        tt = teto(c)
        if tt is None:
            achados.append(_a("alerta", f"{_ct(c)}: fora das tabelas de 2019 a 2026; não conferida."))
            continue
        emp = sum(_n(x["remuneracao"]) for x in rs if not str(x.get("tipo") or "").startswith("contribuinte"))
        ci = [x for x in rs if str(x.get("tipo") or "").startswith("contribuinte")]
        dev = contrib_empregado(min(emp, tt), c) if emp else 0.0
        sobra = max(tt - emp, 0)
        for x in ci:  # contribuinte individual: 20% (ou 11% retido pela empresa) só até completar o teto
            b = min(_n(x["remuneracao"]), sobra)
            dev += b * (_n(x.get("aliquota")) or 20) / 100
            sobra -= b
        desc = sum(_n(x["descontado"]) for x in rs)
        exc = round(desc - dev, 2)
        prescrito = date(c[0] + 5, c[1], 28) < hoje
        if exc > 1 and not prescrito:
            tot += exc
        linhas.append([_ct(c), str(len(rs)), _brl(emp + sum(_n(x["remuneracao"]) for x in ci)), _brl(tt), _brl(round(dev, 2)), _brl(desc),
                       _brl(max(exc, 0)), "prescrito" if prescrito and exc > 1 else "a restituir" if exc > 1 else "confere"])
    achados.insert(0, _a("ok" if tot else "alerta", f"Contribuição acima do teto a restituir: {_brl(tot)} (sem a Selic)." if tot else "Não há contribuição acima do teto nos meses informados."))
    if tot:
        achados.append(_a("alerta", "Contribuição acima do teto não aumenta a aposentadoria: o INSS considera só até o teto."))
    return _res("Restituição de contribuição acima do teto", [("Meses conferidos", str(len(linhas))), ("A restituir", _brl(tot))], achados,
                [_p("Documentos", "Junte os contracheques (ou a folha) de cada vínculo e as guias pagas, mês a mês."),
                 _p("e-CAC", "Faça o pedido de restituição de contribuição previdenciária paga a maior na Receita Federal (PER/DCOMP Web, ou processo digital no e-CAC com o formulário de restituição)."),
                 _p("Prazo", "Peça até 5 anos de cada pagamento; meses mais antigos estão prescritos."),
                 _p("Daqui em diante", "Entregue a cada empregador a declaração da remuneração do outro vínculo: o desconto passa a parar no teto.")],
                {"colunas": ["Competência", "Vínculos", "Remuneração total", "Teto", "Devido", "Descontado", "Excesso", "Situação"], "linhas": linhas}, aviso=AVISO_TAB)


# ---------------------------------------------------------------- guia de contribuição em atraso (GPS)
CATEGORIAS = {"ci_20": ("1007", "Contribuinte individual — 20%", .20), "ci_11": ("1163", "Contribuinte individual — plano simplificado 11%", .11),
              "fac_20": ("1406", "Facultativo — 20%", .20), "fac_11": ("1473", "Facultativo — plano simplificado 11%", .11),
              "baixa_renda": ("1929", "Facultativo de baixa renda — 5%", .05)}


def _vencimento(c) -> date:
    y, m = (c[0] + 1, 1) if c[1] == 12 else (c[0], c[1] + 1)
    v = date(y, m, 15)
    while v.weekday() >= 5:  # sábado/domingo: próximo dia útil
        v += timedelta(days=1)
    return v


def guia_atraso(d, hoje, selic: dict | None = None):
    cat = CATEGORIAS.get(d.get("categoria"))
    if not cat:
        raise Entrada("Escolha a categoria de contribuição.")
    cod, nome_cat, aliq = cat
    pg = max(_data(d.get("data_pagamento")) or hoje, hoje)  # não se paga no passado
    while pg.weekday() >= 5:  # banco não recebe no fim de semana: próximo dia útil
        pg += timedelta(days=1)
    rows = _linhas(d, "competencia")
    linhas, tot, achados, sem_juros, guias = [], 0.0, [], False, []
    nit = re.sub(r"\D", "", str(d.get("nit") or ""))
    nit_fmt = f"{nit[:3]}.{nit[3:8]}.{nit[8:10]}-{nit[10:]}" if len(nit) == 11 else (d.get("nit") or "")
    for r in sorted(rows, key=lambda x: _comp(x["competencia"])):
        c = _comp(r["competencia"])
        mn, tt = sm(c), teto(c)
        if not mn:
            achados.append(_a("alerta", f"{_ct(c)}: fora das tabelas de 2019 a 2026; peça o cálculo no INSS."))
            continue
        base = mn if aliq < .20 else min(max(_n(r.get("salario")) or mn, mn), tt)
        princ = round(base * aliq, 2)
        venc = _vencimento(c)
        if pg <= venc:
            linhas.append([_ct(c), _brl(base), _brl(princ), _brl(0), _brl(0), _brl(princ), _dt(venc), "em dia"])
            guias.append({"competencia": _ct(c), "codigo": cod, "identificador": nit_fmt, "valor_inss": princ, "acrescimos": 0.0, "total": princ, "vencimento": _dt(venc)})
            tot += princ
            continue
        if date(c[0] + 5, c[1], 28) < pg:
            achados.append(_a("erro", f"{_ct(c)}: mais de 5 anos em atraso — não se paga por GPS comum: peça no Meu INSS o cálculo de indenização (Lei 8.212/1991, art. 45-A), com prova da atividade."))
            continue
        dias = (pg - venc).days
        multa = round(princ * min(dias * .0033, .20), 2)
        juros = 0.0 if (pg.year, pg.month) == (venc.year, venc.month) else None  # pago no mês do vencimento: só multa
        if juros is None and selic is not None:  # Selic do mês seguinte ao vencimento até o mês anterior ao pagamento + 1% no mês do pagamento
            y, m = (venc.year + 1, 1) if venc.month == 12 else (venc.year, venc.month + 1)
            acc, ok = 0.0, True
            while (y, m) < (pg.year, pg.month):
                if (y, m) not in selic:
                    ok = False
                    break
                acc += selic[(y, m)]
                y, m = (y + 1, 1) if m == 12 else (y, m + 1)
            juros = round(princ * (acc + 1) / 100, 2) if ok else None
        if juros is None:
            sem_juros = True
        total = round(princ + multa + (juros or 0), 2)
        tot += total
        linhas.append([_ct(c), _brl(base), _brl(princ), _brl(multa), _brl(juros) if juros is not None else "a calcular", _brl(total), _dt(venc), f"{dias} dias de atraso"])
        if juros is not None:
            guias.append({"competencia": _ct(c), "codigo": cod, "identificador": nit_fmt, "valor_inss": princ, "acrescimos": round(multa + juros, 2), "total": total, "vencimento": _dt(pg)})
    if d.get("categoria", "").startswith("fac") or d.get("categoria") == "baixa_renda":
        achados.append(_a("alerta", "Facultativo só pode pagar em atraso enquanto mantém a qualidade de segurado (em regra, até 6 meses sem contribuir)."))
    if d.get("categoria") in ("ci_11", "fac_11", "baixa_renda"):
        achados.append(_a("alerta", "Plano de 11% ou 5% não conta para aposentadoria por tempo de contribuição; para contar, complemente a diferença (código 1295)."))
    if d.get("categoria") == "baixa_renda":
        achados.append(_a("alerta", "Baixa renda exige inscrição no Cadastro Único atualizada e nenhuma renda própria; sem isso, a contribuição é invalidada."))
    achados.append(_a("alerta", "Contribuição em atraso de contribuinte individual ou facultativo anterior à primeira paga em dia não conta para carência (Lei 8.213/1991, art. 27, II)."))
    if sem_juros:
        achados.append(_a("alerta", "Juros pela Selic indisponíveis agora; o valor final sai no SAL da Receita."))
    if len(nit) != 11:
        achados.append(_a("alerta", "Informe o NIT/PIS com 11 dígitos para a guia sair com o identificador (campo 5)."))
    if guias:
        achados.append(_a("ok", f"{len(guias)} guia(s) prontas para imprimir no formato oficial (campos 1 a 11), com pagamento até {_dt(pg)}."))
    nit = nit_fmt or "[seu NIT/PIS]"
    r = _res("Guia de contribuição em atraso", [("Código de pagamento", cod), ("Categoria", nome_cat), ("Identificador (NIT/PIS)", nit), ("Pagamento em", _dt(pg)), ("Total estimado", _brl(tot))],
                achados, [_p("Site do SAL (Receita Federal)", "Abra o Sistema de Acréscimos Legais (SAL) da Receita e escolha 'Contribuinte filiado'."),
                          _p("SAL", f"Informe o NIT/PIS {nit}, a categoria e o código {cod}."),
                          _p("SAL", "Para cada competência da tabela, digite o mês e o salário de contribuição; o SAL calcula multa e juros do dia."),
                          _p("SAL", "Gere a GPS (uma por competência ou várias juntas) e confira os campos com esta guia."),
                          _p("Banco ou app do banco", f"Pague até a data da guia; guarde o comprovante. Para competências em dia, vencimento no dia 15 do mês seguinte."),
                          _p("Meu INSS", "Em 2 a 3 semanas, confira no CNIS se o pagamento apareceu; se não, peça a inclusão com o comprovante.")],
                {"colunas": ["Competência", "Salário", "Principal", "Multa", "Juros", "Total", "Vencimento", "Situação"], "linhas": linhas},
                aviso="Multa e juros valem para pagamento até a data informada. A guia impressa é o modelo oficial preenchido; o código de barras só sai no SAL da Receita.")
    r["guias"] = guias
    r["gps"] = {"nome": d.get("nome") or "", "contato": d.get("contato") or ""}
    return r


# ---------------------------------------------------------------- formulário de cada motor
_comp_f = {"id": "competencia", "rotulo": "Competência (MM/AAAA)", "tipo": "competencia"}
_sn = [{"v": "sim", "r": "Sim"}, {"v": "nao", "r": "Não"}]
ESQUEMAS = {
    "folha_esocial": {"intro": "Uma linha por competência, com os totais da folha e do que foi declarado no eSocial/DCTFWeb.",
                      "tabela": [_comp_f, {"id": "base_folha", "rotulo": "Base na folha", "tipo": "moeda"}, {"id": "base_esocial", "rotulo": "Base no eSocial", "tipo": "moeda"},
                                 {"id": "inss_folha", "rotulo": "INSS na folha", "tipo": "moeda"}, {"id": "inss_declarado", "rotulo": "INSS declarado", "tipo": "moeda"}],
                      "docs": ["folha", "esocial"]},
    "retencao": {"intro": "Uma linha por trabalhador e competência. Se ele tem outro emprego, informe a remuneração do outro vínculo.",
                 "tabela": [_comp_f, {"id": "trabalhador", "rotulo": "Trabalhador", "tipo": "texto"}, {"id": "remuneracao", "rotulo": "Remuneração", "tipo": "moeda"},
                            {"id": "descontado", "rotulo": "INSS descontado", "tipo": "moeda"}, {"id": "outros_vinculos", "rotulo": "Outro vínculo (remuneração)", "tipo": "moeda"}],
                 "docs": ["folha", "guias"]},
    "desoneracao": {"intro": "Médias mensais da empresa e a alíquota da CPRB do setor.",
                    "campos": [{"id": "receita_bruta", "rotulo": "Receita bruta do mês", "tipo": "moeda"}, {"id": "folha", "rotulo": "Folha de salários do mês", "tipo": "moeda"},
                               {"id": "aliquota_cprb", "rotulo": "Alíquota da CPRB (%)", "tipo": "numero"}, {"id": "ano", "rotulo": "Ano", "tipo": "numero"}], "docs": ["folha"]},
    "compensacao": {"intro": "Uma linha por crédito (pagamento indevido ou a maior).",
                    "tabela": [_comp_f, {"id": "valor_indevido", "rotulo": "Valor indevido", "tipo": "moeda"}, {"id": "data_pagamento", "rotulo": "Pago em (dd/mm/aaaa)", "tipo": "data"},
                               {"id": "compensado", "rotulo": "Já compensado", "tipo": "moeda"}], "docs": ["guias", "esocial"]},
    "passivo": {"intro": "Uma linha por função exposta ou duvidosa.",
                "tabela": [{"id": "funcao", "rotulo": "Função", "tipo": "texto"}, {"id": "trabalhadores", "rotulo": "Trabalhadores", "tipo": "numero"},
                           {"id": "salario_medio", "rotulo": "Salário médio", "tipo": "moeda"},
                           {"id": "anos_especial", "rotulo": "Exposição (anos)", "tipo": "opcao", "opcoes": [{"v": "0", "r": "Sem"}, {"v": "25", "r": "25"}, {"v": "20", "r": "20"}, {"v": "15", "r": "15"}]},
                           {"id": "recolhe_adicional", "rotulo": "Recolhe adicional?", "tipo": "opcao", "opcoes": _sn}, {"id": "meses", "rotulo": "Meses (até 60)", "tipo": "numero"},
                           {"id": "ltcat_atualizado", "rotulo": "Laudo atualizado?", "tipo": "opcao", "opcoes": _sn}], "docs": ["folha", "guias", "ltcat"]},
    "envelhecimento": {"intro": "Uma linha por pessoa do quadro.",
                       "tabela": [{"id": "nome", "rotulo": "Nome ou matrícula", "tipo": "texto"}, {"id": "nascimento", "rotulo": "Nascimento (dd/mm/aaaa)", "tipo": "data"},
                                  {"id": "sexo", "rotulo": "Sexo", "tipo": "opcao", "opcoes": [{"v": "m", "r": "Masculino"}, {"v": "f", "r": "Feminino"}]},
                                  {"id": "anos_especial", "rotulo": "Especial", "tipo": "opcao", "opcoes": [{"v": "0", "r": "Não"}, {"v": "25", "r": "25 anos"}, {"v": "20", "r": "20 anos"}, {"v": "15", "r": "15 anos"}]}],
                       "docs": ["lista_funcoes"]},
    "exposicao": {"intro": "Uma linha por função e agente, com a medição do laudo.",
                  "tabela": [{"id": "funcao", "rotulo": "Função", "tipo": "texto"}, {"id": "setor", "rotulo": "Setor", "tipo": "texto"}, {"id": "trabalhadores", "rotulo": "Pessoas", "tipo": "numero"},
                             {"id": "agente", "rotulo": "Agente (ex.: ruído)", "tipo": "texto"}, {"id": "medicao", "rotulo": "Medição", "tipo": "numero"}, {"id": "limite", "rotulo": "Limite", "tipo": "numero"},
                             {"id": "anos_especial", "rotulo": "Especial pelo laudo", "tipo": "opcao", "opcoes": [{"v": "0", "r": "Não"}, {"v": "25", "r": "25"}, {"v": "20", "r": "20"}, {"v": "15", "r": "15"}]},
                             {"id": "codigo_gfip", "rotulo": "Código de exposição", "tipo": "texto"}, {"id": "epi_eficaz", "rotulo": "EPI eficaz?", "tipo": "opcao", "opcoes": _sn},
                             {"id": "ltcat_ano", "rotulo": "Ano do laudo", "tipo": "numero"}], "docs": ["ltcat", "lista_funcoes", "ppp"]},
    "auto": {"intro": "Dados do auto de infração (ou envie o auto para preencher).",
             "campos": [{"id": "contribuinte", "rotulo": "Empresa autuada (razão social)", "tipo": "texto"}, {"id": "cnpj", "rotulo": "CNPJ", "tipo": "texto"},
                        {"id": "numero", "rotulo": "Número do auto/processo", "tipo": "texto"}, {"id": "data_ciencia", "rotulo": "Data da ciência", "tipo": "data"},
                        {"id": "descricao", "rotulo": "Infração descrita no auto", "tipo": "texto"},
                        {"id": "valor_principal", "rotulo": "Principal", "tipo": "moeda"}, {"id": "multa", "rotulo": "Multa", "tipo": "moeda"}, {"id": "juros", "rotulo": "Juros", "tipo": "moeda"},
                        {"id": "tipo_multa", "rotulo": "Tipo de multa", "tipo": "opcao", "opcoes": [{"v": "oficio", "r": "De ofício (75%)"}, {"v": "isolada", "r": "Isolada/por obrigação acessória"}]},
                        {"id": "competencia_inicial", "rotulo": "Primeira competência cobrada", "tipo": "competencia"}, {"id": "competencia_final", "rotulo": "Última competência cobrada", "tipo": "competencia"},
                        {"id": "houve_pagamento", "rotulo": "Houve pagamento parcial no período?", "tipo": "opcao", "opcoes": _sn},
                        {"id": "erros", "rotulo": "Erros encontrados no auto (um por linha)", "tipo": "texto_longo"}], "docs": ["auto_infracao"]},
    "carta": {"intro": "Dados da carta de concessão do INSS (ou envie a carta para preencher).",
              "campos": [{"id": "especie", "rotulo": "Benefício", "tipo": "opcao", "opcoes": [{"v": k, "r": v} for k, v in ESPECIES.items()]},
                         {"id": "sexo", "rotulo": "Sexo", "tipo": "opcao", "opcoes": [{"v": "m", "r": "Masculino"}, {"v": "f", "r": "Feminino"}]},
                         {"id": "der", "rotulo": "Data do pedido (DER)", "tipo": "data"}, {"id": "dib", "rotulo": "Início do benefício (DIB)", "tipo": "data"},
                         {"id": "salario_beneficio", "rotulo": "Salário de benefício", "tipo": "moeda"}, {"id": "rmi", "rotulo": "Renda mensal inicial", "tipo": "moeda"},
                         {"id": "tempo_anos", "rotulo": "Tempo de contribuição (anos)", "tipo": "numero"}, {"id": "anos_especial", "rotulo": "Especial de 15 anos? (15 ou vazio)", "tipo": "numero"},
                         {"id": "media_calculada", "rotulo": "Sua média dos salários (opcional)", "tipo": "moeda"}], "docs": ["carta_inss", "cnis"]},
    "pagamento": {"intro": "Uma linha por mês do extrato de pagamento.",
                  "campos": [{"id": "inicio", "rotulo": "Desde (MM/AAAA, opcional)", "tipo": "competencia"}],
                  "tabela": [_comp_f, {"id": "bruto", "rotulo": "Valor bruto", "tipo": "moeda"}, {"id": "liquido", "rotulo": "Valor líquido", "tipo": "moeda"}], "docs": ["extrato_pagamento", "carta_inss"]},
    "pagamento_requerimento": {"intro": "Uma linha por mês do extrato; o requerimento sai pronto para o Meu INSS.",
                               "campos": [{"id": "titular", "rotulo": "Nome do titular", "tipo": "texto"}, {"id": "nb", "rotulo": "Número do benefício", "tipo": "texto"},
                                          {"id": "inicio", "rotulo": "Desde (MM/AAAA, opcional)", "tipo": "competencia"}],
                               "tabela": [_comp_f, {"id": "bruto", "rotulo": "Valor bruto", "tipo": "moeda"}, {"id": "liquido", "rotulo": "Valor líquido", "tipo": "moeda"}], "docs": ["extrato_pagamento"]},
    "requerimento_beneficio": {"intro": "Escolha o benefício: sai a lista de documentos e o passo a passo do pedido.",
                               "campos": [{"id": "beneficio", "rotulo": "Benefício", "tipo": "opcao", "opcoes": [{"v": k, "r": v[0]} for k, v in BENEFICIOS.items()]}], "docs": ["cnis", "ctps"]},
    "isencao_ir": {"intro": "Informe a doença, a data de início que está no laudo e, de cada ano, o imposto retido no informe de rendimentos da aposentadoria ou pensão.",
                   "campos": [{"id": "doenca", "rotulo": "Doença", "tipo": "opcao", "opcoes": [{"v": x, "r": x} for x in DOENCAS]},
                              {"id": "data_laudo", "rotulo": "Início da doença no laudo (data do diagnóstico; se não houver, a data do laudo)", "tipo": "data"},
                              {"id": "nome_fonte", "rotulo": "Fonte pagadora (vazio = INSS)", "tipo": "texto"}, {"id": "cnpj_fonte", "rotulo": "CNPJ da fonte pagadora (vazio = INSS)", "tipo": "texto"},
                              {"id": "tem_65", "rotulo": "Tem 65 anos ou mais?", "tipo": "opcao", "opcoes": _sn}],
                   "tabela": [{"id": "ano", "rotulo": "Ano", "tipo": "numero"}, {"id": "rendimento", "rotulo": "Rendimento tributável da aposentadoria", "tipo": "moeda"},
                              {"id": "ir_retido", "rotulo": "IR retido no ano", "tipo": "moeda"}, {"id": "decimo_terceiro", "rotulo": "13º salário (opcional)", "tipo": "moeda"},
                              {"id": "ir_13", "rotulo": "IR retido no 13º (opcional)", "tipo": "moeda"}], "docs": ["laudo", "informe_rendimentos", "declaracao_ir"]},
    "restituicao_teto": {"intro": "Uma linha por vínculo e competência, com a remuneração e o INSS descontado (ou pago na guia).",
                         "tabela": [_comp_f, {"id": "tipo", "rotulo": "Tipo", "tipo": "opcao", "opcoes": [{"v": "empregado", "r": "Empregado"}, {"v": "contribuinte", "r": "Contribuinte individual"}]},
                                    {"id": "remuneracao", "rotulo": "Remuneração", "tipo": "moeda"}, {"id": "descontado", "rotulo": "INSS descontado/pago", "tipo": "moeda"},
                                    {"id": "aliquota", "rotulo": "Alíquota CI (20 ou 11)", "tipo": "numero"}], "docs": ["contracheques", "guias"]},
    "guia_atraso": {"intro": "Escolha a categoria e as competências em atraso; sai a guia preenchida e o passo a passo para pagar.",
                    "campos": [{"id": "categoria", "rotulo": "Categoria", "tipo": "opcao", "opcoes": [{"v": k, "r": v[1]} for k, v in CATEGORIAS.items()]},
                               {"id": "nome", "rotulo": "Nome completo (campo 1 da guia)", "tipo": "texto"}, {"id": "contato", "rotulo": "Telefone e endereço (campo 1)", "tipo": "texto"},
                               {"id": "nit", "rotulo": "NIT/PIS", "tipo": "texto"}, {"id": "data_pagamento", "rotulo": "Vai pagar em (dd/mm/aaaa)", "tipo": "data"}],
                    "tabela": [_comp_f, {"id": "salario", "rotulo": "Salário de contribuição (20%)", "tipo": "moeda"}], "docs": ["cnis", "guias"]},
}

# o que cada documento precisa ter (análise do documento enviado e lista "o que separar")
DOC_REQ = {
    "folha": ("Folha de pagamento", ["competência", "nome e CPF de cada trabalhador", "remuneração e base de INSS", "desconto de INSS"]),
    "esocial": ("Relatório de eventos do eSocial/DCTFWeb", ["competência", "base de cálculo declarada", "contribuição declarada", "recibo de transmissão"]),
    "guias": ("Guias pagas (DARF/GPS)", ["competência", "código de pagamento", "valor", "autenticação ou comprovante de pagamento"]),
    "ltcat": ("Laudo ambiental (LTCAT/PGR)", ["função e setor", "agentes e medições", "limite de tolerância", "data e assinatura do engenheiro ou médico do trabalho"]),
    "lista_funcoes": ("Lista de funções/quadro", ["função e setor", "quantidade de pessoas", "nascimento e sexo (para idade do quadro)"]),
    "ppp": ("PPP", ["períodos e funções", "agentes e intensidade", "EPI e CA", "responsável técnico e assinatura"]),
    "auto_infracao": ("Auto de infração", ["número do auto/processo", "data da ciência", "competências cobradas", "principal, multa e juros", "relatório fiscal"]),
    "carta_inss": ("Carta de concessão", ["espécie e número do benefício", "DER e DIB", "salário de benefício", "renda mensal inicial", "tempo considerado"]),
    "cnis": ("CNIS", ["vínculos com início e fim", "remunerações mês a mês", "indicadores de pendência"]),
    "ctps": ("Carteira de Trabalho", ["contratos com admissão e saída", "função", "anotações de salário"]),
    "extrato_pagamento": ("Extrato de pagamento", ["competência", "valor bruto e líquido", "descontos"]),
    "laudo": ("Laudo médico", ["nome do paciente", "doença e CID", "data do início da doença", "nome, assinatura e CRM", "serviço médico oficial (para o pedido administrativo)"]),
    "informe_rendimentos": ("Informe de rendimentos", ["ano-calendário", "CNPJ da fonte pagadora", "rendimento tributável", "imposto retido"]),
    "declaracao_ir": ("Declarações do IR e recibos", ["ano", "rendimentos declarados", "número do recibo (necessário para retificar)"]),
    "contracheques": ("Contracheques de cada vínculo", ["competência", "empregador", "remuneração", "INSS descontado"]),
}


for _e in ESQUEMAS.values():
    for _f in _e.get("campos", []) + _e.get("tabela", []):
        ROTULOS.setdefault(_f["id"], re.sub(r"\s*\(.*\)$", "", _f["rotulo"]))


def esquema(motor: str) -> dict:
    e = ESQUEMAS[motor]
    return {**{k: v for k, v in e.items() if k != "docs"}, "documentos": [{"kind": k, "nome": DOC_REQ[k][0], "deve_conter": DOC_REQ[k][1]} for k in e["docs"]]}


_FUN = {"folha_esocial": folha_esocial, "retencao": retencao, "desoneracao": desoneracao, "compensacao": compensacao, "passivo": passivo,
        "envelhecimento": envelhecimento, "exposicao": exposicao, "auto": auto, "carta": carta, "pagamento": pagamento,
        "pagamento_requerimento": lambda d, h: pagamento(d, h, True), "requerimento_beneficio": requerimento_beneficio,
        "isencao_ir": isencao_ir, "restituicao_teto": restituicao_teto}


def rodar(motor: str, dados: dict, hoje: date, selic: dict | None = None) -> dict:
    r = guia_atraso(dados, hoje, selic) if motor == "guia_atraso" else _FUN[motor](dados, hoje)
    r["documentos"] = esquema(motor)["documentos"]
    r["base_legal"] = BASE_LEGAL.get(motor, []) + ([f"Tabela de {hoje.year}: {norma_de((hoje.year, hoje.month))}"] if motor in USA_TABELA else [])
    return r


# serviço (slug do catálogo) -> motor
MOTOR_DE = {"conferencia-evento-folha": "folha_esocial", "conferencia-retencao": "retencao", "simulacao-desoneracao": "desoneracao", "conferencia-compensacao": "compensacao",
            "diagnostico-passivo": "passivo", "mapa-envelhecimento": "envelhecimento", "auditoria-exposicao": "exposicao", "mapa-auto-infracao": "auto",
            "conferencia-carta": "carta", "conferencia-pagamento": "pagamento", "requerimento-pagamento": "pagamento_requerimento",
            "requerimento-beneficio-trabalhador": "requerimento_beneficio",
            "isencao-ir-doenca-grave": "isencao_ir", "restituicao-teto": "restituicao_teto", "guia-contribuicao-atraso": "guia_atraso"}


def prompt_leitura(motor: str, n: int = 1) -> str:
    """Leitura do documento enviado: preenche o formulário e confere se o documento tem o que precisa."""
    e = ESQUEMAS[motor]
    campos = [f["id"] for f in e.get("campos", [])]
    cols = [f["id"] for f in e.get("tabela", [])]
    sentido = "; ".join(f"{f['id']} = {f['rotulo']}" for f in e.get("campos", []) + e.get("tabela", []))
    req = [f"{DOC_REQ[k][0]}: {', '.join(DOC_REQ[k][1])}" for k in e["docs"]]
    return ((f"São {n} documentos (podem ser páginas ou tipos diferentes): junte os dados de todos num só formulário, uma linha da tabela por mês/item, sem repetir. " if n > 1 else "") +
            "Leia o documento e responda SOMENTE um JSON: {\"tipo_documento\":\"\",\"dados\":{" + ",".join(f'"{c}":""' for c in campos) +
            (',"linhas":[{' + ",".join(f'"{c}":""' for c in cols) + "}]" if cols else "") + "},\"conferencia\":[{\"item\":\"\",\"ok\":true,\"observacao\":\"\"}]}. "
            "Regras: nunca invente; o que não aparece fica vazio. Datas em dd/mm/aaaa, competências em MM/AAAA, valores como no documento. "
            f"Significado de cada campo: {sentido}. "
            f"Em 'conferencia', diga item a item se o documento traz o que é exigido: {' | '.join(req)}. Opções válidas: " +
            "; ".join(f"{f['id']} = {', '.join(o['v'] for o in f['opcoes'])}" for f in e.get("campos", []) + e.get("tabela", []) if f.get("opcoes")))


# ---------------------------------------------------------------- planejamento previdenciário do empresário
FORMAS = {"pro_labore": "Pró-labore (sócio)", "autonomo": "Autônomo (contribuinte individual 20%)", "mei": "MEI (5% do salário mínimo)"}


def _custo_mensal(forma: str, base: float, simples: bool, mn: float) -> float:
    if forma == "mei":
        return round(mn * .05, 2)
    if forma == "autonomo":
        return round(base * .20, 2)
    return round(base * .11 + (0 if simples else base * .20), 2)  # 11% do sócio + 20% patronal fora do Simples (no Simples, exceto anexo IV, a CPP está no DAS)


def planejamento(d, hoje):
    nasc = _data(d.get("nascimento"))
    sexo = "f" if str(d.get("sexo") or "").lower().startswith("f") else "m"
    anos, media, desejado = _n(d.get("tempo_anos")), _n(d.get("media_atual")), _n(d.get("valor_desejado"))
    forma = d.get("forma") if d.get("forma") in FORMAS else "pro_labore"
    base_atual = _n(d.get("contribuicao_atual"))
    simples = str(d.get("simples") or "").lower().startswith("s")
    obj = {"valor": "meta"}.get(d.get("objetivo") or "meta", d.get("objetivo") or "meta")  # meta | maior | custo | cedo
    per = d.get("periodicidade_pag") if d.get("periodicidade_pag") in ("mensal", "trimestral", "semestral") else "mensal"
    orc = _n(d.get("orcamento"))
    if not nasc or anos < 0 or media <= 0 or (obj == "meta" and desejado <= 0):
        raise Entrada("Informe nascimento, tempo de contribuição, média atual dos salários" + (" e o valor que deseja receber." if obj == "meta" else "."))
    c = (hoje.year, hoje.month)
    tt, mn = teto(c) or 0, sm(c) or 0
    if obj != "meta" or desejado <= 0:  # menor custo: contribuir sobre o mínimo; maior valor: sobre o teto
        desejado = mn if obj == "custo" else tt
    desejado = min(desejado, tt)  # a meta fica dentro do teto do INSS
    if not tt:
        raise Entrada("Tabela do ano atual não cadastrada: peça à equipe para atualizar a portaria.")
    tc = int(anos * 12 + _n(d.get("tempo_meses")))
    meses_desde_ec = max(0, (hoje.year - 2019) * 12 + hoje.month - 11)
    tc_ec = int(_n(d.get("tempo_2019_anos")) * 12) if str(d.get("tempo_2019_anos") or "").strip() else max(0, tc - meses_desde_ec)
    sim = _sim.simular(sexo, nasc, tc, min(tc_ec, tc), hoje, True, int(media * 100), "geral", {})
    regras = [r for r in sim["regras"] if r.get("cumpre_em")]
    if not regras:
        raise Entrada("Com esses dados não há regra cumprida nos próximos 45 anos; confira o tempo e a data de nascimento.")
    alvo_idade = int(_n(d.get("idade_pretendida")))
    alvo = date(nasc.year + alvo_idade, nasc.month, min(nasc.day, 28)) if alvo_idade else None
    r0 = regras[0]
    data_ap = max(date.fromisoformat(r0["cumpre_em"]), alvo) if alvo else date.fromisoformat(r0["cumpre_em"])
    M = max((data_ap.year - hoje.year) * 12 + data_ap.month - hoje.month, 0)
    anos_ap = (tc + M) // 12
    coef = min(.60 + .02 * max(anos_ap - (15 if sexo == "f" else 20), 0), 1.0)
    N = min(tc, max(0, (hoje.year - 1994) * 12 + hoje.month - 7))  # salários desde 07/1994 entram na média

    def beneficio(base):
        mf = (media * N + min(base, tt) * M) / (N + M) if N + M else base
        return round(min(max(mf * coef, mn), tt), 2)

    if M:
        nec = ((desejado / coef) * (N + M) - media * N) / M
        alcanca = nec <= tt
        base_meta = min(max(nec, mn), tt)
    else:  # já cumpre a regra: a média de hoje define o valor
        alcanca, base_meta = beneficio(media) >= desejado, media
    if obj == "maior":  # maior valor: contribuir sobre o teto; a meta passa a ser o que o teto entrega
        base_meta, alcanca, desejado = tt, True, beneficio(tt)
    elif obj == "custo":
        base_meta, alcanca, desejado = mn, True, beneficio(mn)
    cen = [("Contribuição atual", base_atual or mn), ("Para a meta", base_meta), ("Salário mínimo", mn), ("Teto", tt)]
    linhas = []
    for nome, b in cen:
        for f in FORMAS:
            bb = mn if f == "mei" else b
            cm = _custo_mensal(f, bb, simples, mn)
            ben = mn if f == "mei" else beneficio(bb)
            linhas.append([nome, FORMAS[f], _brl(bb), _brl(cm), _brl(cm * M), _brl(ben), f"{(cm * M / ben / 12):.1f} anos".replace(".", ",") if ben and M else "-"])
    mei = forma == "mei"
    forma_meta = "pro_labore" if mei else forma  # MEI só paga sobre o salário mínimo: a meta acima dele exige contribuir como sócio
    cm_meta = _custo_mensal(forma_meta, base_meta, simples, mn)
    ben_meta = beneficio(base_meta)
    cm_mei = _custo_mensal("mei", mn, simples, mn)
    achados = [_a("ok", f"Data provável: {_dt(data_ap)} ({r0['nome'] if not alvo or data_ap == date.fromisoformat(r0['cumpre_em']) else f'idade pretendida de {alvo_idade} anos'}), em {M // 12} anos e {M % 12} meses."),
               _a("ok" if alcanca else "erro", (f"Já cumpre a regra: a estimativa de hoje é {_brl(beneficio(media))}, acima da meta de {_brl(desejado)}." if not M else
                                                f"Para receber {_brl(desejado)}, contribua sobre {_brl(base_meta)} por mês até lá" + (" como sócio (pró-labore)." if mei else "."))
                  if alcanca else ((f"Já cumpre a regra: a estimativa de hoje é {_brl(beneficio(media))}, abaixo da meta de {_brl(desejado)}" +
                                    ("; o percentual já é 100%: só uma média maior aumentaria o valor." if coef >= 1 else "; cada ano a mais de contribuição soma 2% no percentual.")) if not M else
                                   f"Mesmo contribuindo sobre o teto, a estimativa chega a {_brl(beneficio(tt))}; a meta de {_brl(desejado)} não é alcançável só pelo INSS.")),
               _a("alerta", f"Custo para a meta ({FORMAS[forma_meta]}): {_brl(cm_meta)} por mês, {_brl(cm_meta * M)} até a aposentadoria (valores de hoje, sem correção).")]
    if mei:
        achados.insert(1, _a("erro" if desejado > mn else "ok", f"Como MEI você paga {_brl(cm_mei)} por mês e recebe 1 salário mínimo ({_brl(mn)}) por idade" +
                             (f"; para chegar a {_brl(desejado)}, passe a contribuir como sócio (pró-labore) ou complemente." if desejado > mn else ".")))
    if forma == "mei" or base_atual and base_atual <= mn:
        achados.append(_a("alerta", "MEI e plano de 11% dão direito só a aposentadoria de 1 salário mínimo por idade; para mais, contribua como sócio (pró-labore) ou complemente (código 1910 para MEI)."))
    if obj == "cedo":
        achados.append(_a("alerta", "Objetivo de se aposentar cedo: confira a regra dos pontos e a de idade progressiva na simulação completa; cada ano a mais de contribuição soma 2% no valor."))
    elif obj == "maior":
        achados.append(_a("alerta", f"Objetivo de maior valor: contribuir sobre o teto ({_brl(tt)}) leva a estimativa a {_brl(beneficio(tt))}; acima do teto não aumenta a aposentadoria."))
    elif obj == "custo":
        achados.append(_a("alerta", "Objetivo de menor custo: no Simples Nacional (exceto anexo IV) o pró-labore custa só os 11% do sócio, porque a parte patronal já está no DAS."))
    achados.append(_a("alerta", "Contribuir acima do teto não aumenta a aposentadoria. A média usa todos os salários desde 07/1994; o que falta juntar pesa menos quanto mais tempo já existe."))
    # forma que mais compensa para a meta: menor custo por real de benefício (MEI só se a meta for 1 salário mínimo)
    opc = [(f, _custo_mensal(f, mn if f == "mei" else base_meta, simples, mn), mn if f == "mei" else beneficio(base_meta)) for f in FORMAS if f != "mei" or desejado <= mn]
    melhor = min(opc, key=lambda x: x[1] / x[2] if x[2] else 9e9)
    achados.insert(1, _a("ok", f"Forma que mais compensa para a meta: {FORMAS[melhor[0]]}, com {_brl(melhor[1])} por mês para um benefício estimado de {_brl(melhor[2])}."))
    # regras de aposentadoria possíveis, da mais próxima à mais distante
    reg = {"titulo": "Regras de aposentadoria possíveis", "itens": [{"rotulo": r["nome"], "valor": f"{_dt(date.fromisoformat(r['cumpre_em']))} · {r.get('percentual') or '-'}% da média"
                                                                   + (f" · cerca de {_brl(min(max(r['valor_estimado_centavos'] / 100, mn), tt))}" if r.get("valor_estimado_centavos") else "")} for r in regras[:5]]}
    # esperar mais: cada ano a mais soma 2% no percentual (até 100%)
    adia = {"titulo": "Se esperar mais para pedir", "itens": []}
    for k in (1, 2, 3, 5):
        ck = min(coef + .02 * k, 1.0)
        mf = (media * N + min(base_meta, tt) * (M + 12 * k)) / (N + M + 12 * k) if N + M + 12 * k else base_meta
        adia["itens"].append({"rotulo": f"+{k} ano{'s' if k > 1 else ''} ({_dt(date(data_ap.year + k, data_ap.month, min(data_ap.day, 28)))})",
                              "valor": f"{ck * 100:.0f}% · cerca de {_brl(min(max(mf * ck, mn), tt))} por mês · custo extra {_brl(cm_meta * 12 * k)}"})
    resumo_exec = {"titulo": "Resumo executivo", "itens": [
        {"rotulo": "Hoje", "valor": f"{anos:.0f} anos de contribuição, média de {_brl(media)}, contribuindo como {FORMAS[forma].split(' (')[0].lower()}."},
        {"rotulo": "Objetivo", "valor": {"meta": f"receber {_brl(desejado)} por mês", "maior": "o maior valor possível (contribuir sobre o teto)", "cedo": "aposentar o quanto antes", "custo": "gastar o mínimo com o INSS"}.get(obj, f"receber {_brl(desejado)} por mês")},
        {"rotulo": "Recomendação", "valor": (f"contribuir sobre {_brl(base_meta)} como {FORMAS[melhor[0]].split(' (')[0].lower()} até {_dt(data_ap)}" if M and alcanca else
                                            "pedir a aposentadoria já, na regra indicada" if not M else "contribuir sobre o teto e complementar com previdência privada")},
        {"rotulo": "Investimento total", "valor": f"{_brl(cm_meta * M)} até aposentar; o benefício devolve esse valor em cerca de {f'{cm_meta * M / ben_meta / 12:.1f}'.replace('.', ',')} anos" if M and ben_meta else "sem custo adicional"}]}
    protecao = {"titulo": "Proteção enquanto contribui", "itens": [
        {"rotulo": "Incapacidade", "valor": "contribuindo em dia, o empresário mantém direito a auxílio por incapacidade e aposentadoria por invalidez (carência de 12 meses)."},
        {"rotulo": "Família", "valor": "a pensão por morte para os dependentes depende da qualidade de segurado: não deixe passar mais de 12 meses sem contribuir."},
        {"rotulo": "Distribuição de lucros", "valor": "lucro distribuído não paga INSS, mas também não conta para a aposentadoria; só o pró-labore entra na média."}]}
    # simulação de pagamento: mensal, trimestral ou semestral, sempre mantendo a qualidade de segurado
    meses_p = {"mensal": 1, "trimestral": 3, "semestral": 6}
    forma_s = forma_meta if forma_meta != "mei" else "pro_labore"
    cen_p = [("Menor custo (salário mínimo)", mn), ("Maior valor (teto)", tt), ] + ([(f"Objetivo de {_brl(desejado)}", base_meta)] if obj == "meta" else [])
    if orc > 0:  # até quanto quer investir por mês: a maior base que cabe no orçamento
        aliq = _custo_mensal(forma_s, 1000.0, simples, mn) / 1000.0 or .2
        cen_p.append((f"Orçamento de {_brl(orc)} por mês", min(max(orc / aliq, mn), tt)))
    pag = {"titulo": f"Simulação de pagamento ({per})", "itens": []}
    for nome, b in cen_p:
        cm = _custo_mensal(forma_s, b, simples, mn)
        pag["itens"].append({"rotulo": nome, "valor": f"base {_brl(b)} · {_brl(cm)} por mês" + (f" · {_brl(cm * meses_p[per])} a cada {meses_p[per]} meses" if per != "mensal" else "")
                             + f" · benefício de cerca de {_brl(beneficio(b))}"})
    if orc > 0:
        bo = min(max(orc / (_custo_mensal(forma_s, 1000.0, simples, mn) / 1000.0 or .2), mn), tt)
        achados.append(_a("ok" if beneficio(bo) >= desejado else "alerta", f"Com até {_brl(orc)} por mês, a maior base possível é {_brl(bo)}, para um benefício de cerca de {_brl(beneficio(bo))}"
                          + ("; cobre o objetivo." if beneficio(bo) >= desejado else f"; para o objetivo de {_brl(desejado)} seriam {_brl(cm_meta)} por mês.")))
    pag["itens"].append({"rotulo": "Qualidade de segurado", "valor": "pague cada parcela até o vencimento: assim você nunca fica mais de 12 meses sem contribuir e mantém a proteção de incapacidade e a pensão da família."})
    if per != "mensal":
        pag["itens"].append({"rotulo": "Atenção", "valor": f"o pagamento {per} na guia só vale para quem contribui sobre o salário mínimo (contribuinte individual ou facultativo); acima do mínimo, a guia é mensal. Pagar adiantado vários meses de uma vez é permitido."})
    cron = {"titulo": "Cronograma", "itens": [{"rotulo": "Agora", "valor": "ajustar o pró-labore ou a guia para a base indicada"},
                                             {"rotulo": "Todo ano (janeiro)", "valor": "refazer o planejamento com o novo teto e o CNIS atualizado"},
                                             {"rotulo": _dt(date(max(data_ap.year - 1, hoje.year), data_ap.month, 1)), "valor": "conferir o CNIS e corrigir pendências antes do pedido"},
                                             {"rotulo": _dt(data_ap), "valor": "pedir a aposentadoria no Meu INSS"}]}
    return _res("Planejamento previdenciário do empresário" + (f" — {d['cliente']}" if d.get("cliente") else ""),
                [("Aposenta em", _dt(data_ap)), ("Faltam", f"{M // 12} anos e {M % 12} meses"), ("Percentual do benefício", f"{coef * 100:.0f}%"),
                 ("Base mensal para a meta", "já cumpre a regra" if not M else (_brl(base_meta) + (" (como sócio)" if mei else "")) if alcanca else "acima do teto"),
                 ("Custo mensal" + (" (como sócio)" if mei else ""), _brl(cm_meta) if M else "sem custo: já pode pedir"), ("Custo até aposentar", _brl(cm_meta * M)),
                 ("Benefício estimado" + (" contribuindo para a meta" if mei else ""), _brl(ben_meta))] +
                ([("Benefício como MEI", _brl(mn)), ("Custo como MEI até aposentar", _brl(cm_mei * M))] if mei else []) + [("Média atual", _brl(media))],
                achados, [_p("Meu INSS", "Baixe o CNIS com remunerações para confirmar o tempo e a média usados aqui."),
                          _p("Contabilidade", "Ajuste o pró-labore (ou o salário de contribuição do autônomo) para a base indicada; no pró-labore, a empresa retém 11% e recolhe pela DCTFWeb."),
                          _p("Autônomo", "Sem pró-labore: pague a GPS código 1007 (20%) até o dia 15 do mês seguinte."),
                          _p("Revisão anual", "Refaça o planejamento todo ano, com a portaria nova e o CNIS atualizado."),
                          _p("Antes de pedir", "Perto da data, simule de novo e peça a aposentadoria no Meu INSS na data em que a regra for cumprida.")],
                {"colunas": ["Cenário", "Forma", "Base", "Custo mensal", "Custo até aposentar", "Benefício estimado", "Retorno do custo"], "linhas": linhas},
                aviso="Estimativa com a regra de transição mais próxima, valores de hoje (sem correção nem reajuste) e coeficiente da EC 103/2019.",
                blocos=[resumo_exec, pag, reg, adia, protecao, cron])


_FUN["planejamento"] = planejamento
MOTOR_DE["planejamento-empresario"] = "planejamento"
ESQUEMAS["planejamento"] = {"intro": "Seus dados de hoje, o objetivo e o valor que deseja receber: o simulador mostra quando, quanto custa e por quanto contribuir.",
                            "campos": [{"id": "cliente", "rotulo": "Nome do empresário (para a proposta)", "tipo": "texto"},
                                       {"id": "objetivo", "rotulo": "Objetivo", "tipo": "opcao", "opcoes": [{"v": "meta", "r": "Alcançar um valor (digito quanto quero receber)"}, {"v": "maior", "r": "Maior valor possível"}, {"v": "custo", "r": "Menor custo"}, {"v": "cedo", "r": "Aposentar o quanto antes"}]},
                                       {"id": "periodicidade_pag", "rotulo": "Como prefere pagar", "tipo": "opcao", "opcoes": [{"v": "mensal", "r": "Mensal"}, {"v": "trimestral", "r": "Trimestral"}, {"v": "semestral", "r": "Semestral"}]},
                                       {"id": "orcamento", "rotulo": "Até quanto quer investir por mês (opcional)", "tipo": "moeda"},
                                       {"id": "sexo", "rotulo": "Sexo", "tipo": "opcao", "opcoes": [{"v": "m", "r": "Masculino"}, {"v": "f", "r": "Feminino"}]},
                                       {"id": "nascimento", "rotulo": "Nascimento", "tipo": "data"},
                                       {"id": "tempo_anos", "rotulo": "Tempo de contribuição hoje (anos)", "tipo": "numero"}, {"id": "tempo_meses", "rotulo": "e meses", "tipo": "numero"},
                                       {"id": "tempo_2019_anos", "rotulo": "Tempo em 13/11/2019 (anos, opcional)", "tipo": "numero"},
                                       {"id": "media_atual", "rotulo": "Média atual dos salários (CNIS)", "tipo": "moeda"},
                                       {"id": "valor_desejado", "rotulo": "Aposentadoria que deseja por mês (no objetivo de alcançar um valor; até o teto)", "tipo": "moeda"},
                                       {"id": "forma", "rotulo": "Como contribui hoje", "tipo": "opcao", "opcoes": [{"v": k, "r": v} for k, v in FORMAS.items()]},
                                       {"id": "contribuicao_atual", "rotulo": "Pró-labore ou salário de contribuição atual", "tipo": "moeda"},
                                       {"id": "simples", "rotulo": "Empresa no Simples Nacional (exceto anexo IV)?", "tipo": "opcao", "opcoes": _sn},
                                       {"id": "idade_pretendida", "rotulo": "Idade em que pretende se aposentar (opcional)", "tipo": "numero"}],
                            "docs": ["cnis"]}
for _f in ESQUEMAS["planejamento"]["campos"]:
    ROTULOS.setdefault(_f["id"], re.sub(r"\s*\(.*\)$", "", _f["rotulo"]))

# ---------------------------------------------------------------- base normativa de cada serviço (mostrada no resultado e na tela da equipe)
USA_TABELA = {"retencao", "restituicao_teto", "guia_atraso", "carta", "planejamento"}
BASE_LEGAL = {
    "folha_esocial": ["Lei 8.212/1991, arts. 22, 28 e 32", "Decreto 3.048/1999, art. 225", "IN RFB 2.005/2021 (DCTFWeb)", "Leiautes do eSocial S-1200 e S-1299"],
    "retencao": ["Lei 8.212/1991, arts. 20, 28 e 33, § 5º", "EC 103/2019, art. 28 (alíquotas progressivas)", "Decreto 3.048/1999, art. 216, § 26 (múltiplos vínculos)"],
    "desoneracao": ["Lei 12.546/2011, arts. 7º a 9º", "Lei 14.973/2024 (reoneração gradual 2025–2028)", "IN RFB 2.053/2021"],
    "compensacao": ["Lei 8.212/1991, art. 89", "CTN, arts. 165 e 168", "Lei 9.430/1996, art. 74", "IN RFB 2.055/2021"],
    "passivo": ["Lei 8.212/1991, art. 22, II", "Lei 8.213/1991, art. 57, §§ 6º e 7º", "Lei 9.430/1996, art. 44 (multa de ofício)", "CTN, art. 173 (decadência)"],
    "envelhecimento": ["EC 103/2019, arts. 15 a 20 (regras de transição)", "Lei 8.213/1991, art. 48"],
    "exposicao": ["Lei 8.213/1991, arts. 57 e 58", "Decreto 3.048/1999, Anexo IV", "NR-15 e NR-1 (PGR)", "STF, Tema 555 (ARE 664.335)"],
    "auto": ["Decreto 70.235/1972, arts. 15 a 17", "Lei 8.218/1991, art. 6º (redução da multa)", "CTN, arts. 150, § 4º, e 173, I", "STJ, Tema 478"],
    "carta": ["EC 103/2019, art. 26 (cálculo do benefício)", "Lei 8.213/1991, arts. 29, 33 e 103", "Decreto 3.048/1999, art. 32"],
    "pagamento": ["Lei 8.213/1991, arts. 41-A e 103, parágrafo único", "Decreto 3.048/1999, art. 166"],
    "pagamento_requerimento": ["Lei 8.213/1991, arts. 41-A e 103, parágrafo único", "Lei 9.784/1999, art. 49 (prazo de decisão)"],
    "requerimento_beneficio": ["Lei 8.213/1991, arts. 42 a 80", "Decreto 3.048/1999, art. 176", "Portaria DIRBEN/INSS 991/2022"],
    "isencao_ir": ["Lei 7.713/1988, art. 6º, XIV e XXI", "Lei 9.250/1995, art. 30", "Decreto 9.580/2018 (RIR), art. 35, II, b", "STJ, Súmulas 598 e 627; Tema 1.037", "STF, ADI 6.025"],
    "restituicao_teto": ["Lei 8.212/1991, arts. 28, § 5º, e 89", "Decreto 3.048/1999, art. 216, § 26", "CTN, arts. 165 e 168", "IN RFB 2.055/2021"],
    "guia_atraso": ["Lei 8.212/1991, arts. 21, 30, II, e 45-A", "Lei 9.430/1996, art. 61 (multa e juros)", "Lei 8.213/1991, art. 27, II (carência)", "Decreto 3.048/1999, arts. 216 e 239"],
    "planejamento": ["EC 103/2019, arts. 15 a 20 e 26", "Lei 8.212/1991, arts. 21, 22 e 28", "LC 123/2006, art. 13, VI (CPP no Simples)", "LC 123/2006, art. 18-A, § 3º, IV (MEI)"],
}
