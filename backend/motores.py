"""Motores dos serviços que ainda só consumiam crédito (contador, empresa e conferências do advogado) e dos serviços novos:
isenção de IR por doença grave, restituição de contribuição acima do teto e guia de contribuição em atraso.

Entrada estruturada (preenchida à mão ou pela leitura do documento), cálculo determinístico, roteiro passo a passo e
conferência dos documentos. Nada é inventado: o que falta vira aviso; valores de tabela vêm das portarias anuais.
"""
import calendar
import re
from contextlib import suppress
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
TABELA_TETO_VERSAO = "Portaria MPS 1/2026 · vigência 01/2026"
TETO_TXT = "8.475,55"  # teto do RGPS em 2026 (Portaria Interministerial MPS/MF 13/2026)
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
    todo = " ".join([titulo, aviso or "", *(x.get("texto", "") for x in achados), *(f"{x.get('onde', '')} {x.get('texto', '')}" for x in roteiro),
                     *(f"{i.get('rotulo', '')} {i.get('valor', '')}" for b in blocos for i in b.get("itens", []))])
    gl = [{"rotulo": t, "valor": v} for t, rx, v in GLOSSARIO if re.search(rx, todo)]
    if gl:
        blocos.append({"titulo": "Palavras deste relatório, em linguagem simples", "itens": gl})
    return {"titulo": titulo, "resumo": [{"rotulo": a, "valor": b} for a, b in resumo], "achados": achados, "roteiro": roteiro,
            "tabela": tabela, "texto": texto, "precedentes": precedentes or [], "aviso": aviso, "blocos": blocos}


GLOSSARIO = [  # termo, onde aparece, explicação simples (vai no fim de todo relatório que usar o termo)
    ("CNIS", r"\bCNIS\b", "o extrato do INSS com todos os seus empregos e contribuições. Baixe no Meu INSS."),
    ("CTPS", r"\bCTPS\b|[Cc]arteira de [Tt]rabalho", "a carteira de trabalho, de papel ou digital, onde ficam os contratos de emprego."),
    ("PPP", r"\bPPP\b", "formulário que a empresa preenche contando os riscos do trabalho (barulho, química, eletricidade, hospital). Faz esse tempo contar a mais."),
    ("Tempo especial", r"[Tt]empo especial|[Aa]posentadoria especial|[Aa]tividade especial", "tempo de trabalho com risco à saúde, que pode contar a mais ou antecipar a aposentadoria."),
    ("Qualidade de segurado", r"qualidade de segurado", "estar protegido pelo INSS: quem para de contribuir perde essa proteção depois de alguns meses."),
    ("Carência", r"\bcarência\b", "número mínimo de meses pagos para ter direito a um benefício."),
    ("Teto do INSS", r"\bteto\b", f"o maior valor que o INSS considera para desconto e para benefício (R$ {TETO_TXT} em 2026)."),
    ("Salário de contribuição", r"[Ss]alário de contribuição", "o valor sobre o qual o INSS é descontado ou pago todo mês."),
    ("Meu INSS", r"Meu INSS", "app e site do governo (meu.inss.gov.br) onde se pedem benefícios e documentos, com a conta gov.br."),
    ("e-CAC", r"e-CAC", "site da Receita Federal (cav.receita.fazenda.gov.br) para pedidos, respostas e declarações, com a conta gov.br."),
    ("DIRPF / declaração retificadora", r"DIRPF|retificadora", "a declaração do Imposto de Renda; a retificadora é a mesma declaração enviada de novo, corrigida."),
    ("PER/DCOMP", r"PER/DCOMP", "pedido de devolução (restituição) ou compensação de imposto pago a mais, feito no site da Receita."),
    ("Malha fina / intimação", r"[Mm]alha|[Ii]ntimação", "quando a Receita separa a declaração para conferir e pede documentos; tem prazo para responder."),
    ("Exigência", r"[Ee]xigência", "pedido de documento feito pelo INSS ou pela Receita durante a análise; sem resposta no prazo (em regra 30 dias), o pedido pode ser encerrado."),
    ("DTC", r"\bDTC\b", "Declaração de Tempo de Contribuição: o RH da prefeitura ou órgão público declara o tempo em que você contribuiu para o INSS."),
    ("CTC", r"\bCTC\b", "Certidão de Tempo de Contribuição: o regime próprio dos servidores certifica o tempo para levar ao INSS."),
    ("Regime próprio (RPPS)", r"RPPS|[Rr]egime próprio", "a previdência própria dos servidores efetivos (instituto de previdência do município, estado ou União), separada do INSS."),
    ("Pró-labore", r"[Pp]ró-labore", "a retirada mensal do sócio pelo trabalho na empresa; sobre ela se paga o INSS."),
    ("DAS / PGDAS-D", r"\bDAS\b|PGDAS", "a guia única do Simples Nacional e o sistema onde ela é calculada todo mês."),
    ("RBT12", r"RBT12", "o faturamento somado dos últimos 12 meses, que define a faixa do Simples."),
    ("Fator R", r"Fator R", "a folha de pagamento (com pró-labore) dividida pelo faturamento; acima de 28% o imposto do Simples fica menor."),
    ("DCTFWeb / eSocial", r"DCTFWeb|eSocial", "sistemas do governo onde a empresa informa a folha e os impostos sobre ela."),
    ("CBS e IBS", r"\bCBS\b|\bIBS\b", "os novos impostos da reforma tributária que substituem PIS, COFINS, ICMS e ISS aos poucos, até 2033."),
    ("Selic", r"Selic", "a taxa de juros oficial; corrige o valor que a Receita devolve."),
]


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
                 _a("alerta", "A opção vale para o ano inteiro e é feita no pagamento de janeiro (Lei 12.546/2011, art. 9º, § 13). Confira se a atividade está entre as que podem optar.")]
                + ([_a("alerta", "Reforma tributária: a CBS e o IBS destacados na nota não entram na receita bruta da CPRB, como já ocorre com IPI e ICMS-ST (LC 214/2025). "
                              + ("Em 2026 PIS, Cofins, ICMS e ISS continuam normais." if ano == 2026 else "Desde 2027 PIS e Cofins viraram CBS; ICMS e ISS seguem até 2032."))] if ano >= 2026 else []),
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
    resumo = [("Coeficiente aplicável", f"{coef * 100:.0f}%"), ("Renda esperada", _brl(esperado)), ("Renda da carta", _brl(rmi)), ("Diferença mensal", _brl(dif))]
    # revisão pelo melhor benefício: refaz todas as regras NA DATA DA APOSENTADORIA (DIB) com o tempo e as médias lidas (CNIS, CTPS, PPP/LTCAT)
    melhor = None
    if d.get("nascimento") and (_n(d.get("media_atual")) or _n(d.get("media_80")) or sb):
        with suppress(Entrada, KeyError, ValueError, TypeError):
            ben = "especial" if esp == "especial" or _n(d.get("tempo_especial_anos")) >= 15 else "idade" if esp == "idade" else "tempo"
            sim = requerimento_beneficio({"beneficio": ben, "nascimento": d["nascimento"], "sexo": "m" if h else "f", "media_atual": d.get("media_atual") or sb,
                                          "media_80": d.get("media_80"), "tempo_anos": d.get("tempo_anos"), "tempo_2019_anos": d.get("tempo_2019_anos") or d.get("tempo_anos"),
                                          "tempo_especial_anos": d.get("tempo_especial_anos"), "grau_especial": d.get("grau_especial") or "25"}, dib)
            melhor = sim.get("cumprimento")
    if melhor and melhor.get("valor"):
        ganho = round(melhor["valor"] - rmi, 2)
        resumo.append(("Melhor regra na DIB", f"{melhor['regra']}: {_brl(melhor['valor'])}"))
        if ganho > 1:
            achados.insert(0, _a("erro", f"POSITIVO PARA A REVISÃO: na data da aposentadoria ({_dt(dib)}) a regra mais vantajosa era '{melhor['regra']}', com {_brl(melhor['valor'])} por mês — "
                                         f"{_brl(ganho)} a mais que a carta ({_brl(rmi)}). Direito ao melhor benefício (STF, Tema 334; Lei 8.213/1991, art. 122)."))
        else:
            achados.insert(0, _a("ok", f"Revisão não indicada pelo melhor benefício: na DIB nenhuma regra dava valor maior que a carta ({_brl(rmi)})."))
        if _n(d.get("tempo_especial_anos")) and esp != "especial":
            achados.append(_a("alerta", f"Há {_n(d.get('tempo_especial_anos')):g} ano(s) com possibilidade de enquadramento especial (PPP/LTCAT): convertido em comum até 13/11/2019, aumenta o tempo e pode aumentar o valor (Lei 8.213/1991, art. 57, § 5º)."))
    out = _res("Conferência da carta de concessão e revisão", resumo, achados,
                [_p("Meu INSS", "Baixe a carta de concessão com a memória de cálculo e o CNIS com remunerações."),
                 _p("Conferência", "Compare salário a salário do período básico de cálculo; salário faltando muda a média."),
                 _p("Meu INSS", "Divergência confirmada: Novo pedido > 'Revisão' — prazo de 10 anos do primeiro pagamento (Lei 8.213/1991, art. 103)."),
                 _p("Recurso", "Benefício concedido há menos de 30 dias: cabe recurso à Junta de Recursos.")])
    if melhor:
        out.update({k: sim[k] for k in ("regras_analise", "grafico", "cumprimento", "tabela") if sim.get(k)})
    return out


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
    "professor": ("Aposentadoria do professor", ["Documento com foto e CPF", "CNIS", "Carteira de Trabalho", "Declaração da escola com o tempo de magistério (educação infantil, fundamental ou médio)", "Diploma ou habilitação"]),
    "rural": ("Aposentadoria rural por idade", ["Documento com foto e CPF", "Autodeclaração do segurado especial (rural)", "Documentos do período rural (bloco de notas, ITR, contrato de arrendamento, ficha do sindicato)"]),
    "hibrida": ("Aposentadoria híbrida (rural + urbana)", ["Documento com foto e CPF", "CNIS", "Carteira de Trabalho", "Autodeclaração rural e documentos do período rural"]),
    "pcd": ("Aposentadoria da pessoa com deficiência", ["Documento com foto e CPF", "CNIS", "Carteira de Trabalho", "Laudos médicos com CID e data de início da deficiência", "Relatórios de tratamento e exames"]),
    "especial": ("Aposentadoria especial", ["Documento com foto e CPF", "CNIS", "Carteira de Trabalho", "PPP de cada empresa", "LTCAT, se a empresa fornecer"]),
    "incapacidade": ("Benefício por incapacidade", ["Documento com foto e CPF", "Laudo médico com CID, data e CRM", "Exames e atestados", "Carteira de Trabalho"]),
    "pensao": ("Pensão por morte", ["Certidão de óbito", "Documento do dependente", "Certidão de casamento ou prova de união estável", "Documentos do falecido"]),
    "maternidade": ("Salário-maternidade", ["Documento com foto e CPF", "Certidão de nascimento ou termo de adoção", "Atestado médico (afastamento antes do parto)"]),
    "bpc": ("Benefício assistencial (BPC/LOAS)", ["Documento com foto e CPF de todos da casa", "Cadastro Único atualizado", "Laudos médicos (pessoa com deficiência)"]),
}


# ---------------------------------------------------------------- BPC/LOAS (Lei 8.742/1993, arts. 20 a 21-A)
def bpc(d, hoje):
    c = (hoje.year, hoje.month)
    mn = sm(c) or 0
    pessoas, renda = max(1, int(_n(d.get("pessoas")) or 1)), _n(d.get("renda_familia"))
    nasc, tipo = _data(d.get("nascimento")), d.get("tipo") or ""
    if tipo not in ("idoso", "deficiencia"):
        raise Entrada("Escolha se o pedido é por idade (65 anos ou mais) ou por deficiência.")
    if tipo == "idoso" and not nasc:
        raise Entrada("Informe a data de nascimento: o BPC do idoso exige 65 anos ou mais.")
    per = round(renda / pessoas, 2)
    idade = (_meses(nasc, hoje) // 12) if nasc else None
    ach, resumo = [], [("Valor do benefício", f"{_brl(mn)} por mês (1 salário mínimo)"), ("Renda por pessoa da família", _brl(per)), ("Limite", f"{_brl(mn / 4)} (1/4 do salário mínimo)")]
    if tipo == "idoso":
        ach.append(_a("ok" if idade is not None and idade >= 65 else "erro", f"Idade: {idade if idade is not None else '?'} anos. O BPC do idoso exige 65 anos ou mais (art. 20)."))
    else:
        ach.append(_a("alerta", "Deficiência: o INSS faz perícia médica e avaliação social. Leve laudos com CID, exames e relatórios que mostrem a dificuldade no dia a dia (impedimento de longo prazo, 2 anos ou mais)."))
    if per <= mn / 4:
        ach.append(_a("ok", f"A renda por pessoa ({_brl(per)}) está dentro do limite de 1/4 do salário mínimo: o critério de renda é cumprido."))
    elif per <= mn / 2:
        ach.append(_a("alerta", f"A renda por pessoa ({_brl(per)}) passa de 1/4, mas fica até 1/2 salário mínimo: ainda é possível, provando gastos com remédios, fraldas, tratamento e alimentação especial e o grau de vulnerabilidade (art. 20, §11, e art. 20-B)."))
    else:
        ach.append(_a("erro", f"A renda por pessoa ({_brl(per)}) passa de 1/2 salário mínimo: o pedido tende a ser negado. Confira quem entra na conta: não somam BPC ou aposentadoria de 1 salário mínimo de outro idoso ou pessoa com deficiência da casa (art. 20, §14)."))
    ach.append(_a("ok" if d.get("cadunico") == "sim" else "erro", "Cadastro Único (CadÚnico): " + ("feito; confira se foi atualizado nos últimos 2 anos." if d.get("cadunico") == "sim" else "obrigatório antes do pedido. Faça ou atualize no CRAS da sua cidade.")))
    ach.append(_a("alerta", "O BPC não paga 13º nem deixa pensão. Não pode ser recebido junto com aposentadoria ou pensão (exceto pensão especial de natureza indenizatória)."))
    return _res("BPC/LOAS: benefício de 1 salário mínimo", resumo, ach,
                [_p("CRAS", "Faça ou atualize o Cadastro Único da família com CPF de todos da casa."),
                 _p("Meu INSS", f"Toque em 'Novo pedido' e pesquise 'Benefício Assistencial {'ao Idoso' if tipo == 'idoso' else 'à Pessoa com Deficiência'}'."),
                 _p("Meu INSS", "Anexe documento com foto e CPF de todos, comprovante de residência" + (" e laudos médicos com CID." if tipo == "deficiencia" else ".")),
                 _p("Depois", "Acompanhe em 'Consultar pedidos'. " + ("Compareça à perícia médica e à avaliação social nas datas marcadas." if tipo == "deficiencia" else "Responda exigências em até 30 dias."))])


# ---------------------------------------------------------------- auxílio-acidente (Lei 8.213/1991, art. 86)
def auxilio_acidente(d, hoje):
    cat, seq = d.get("categoria") or "", d.get("sequela") or ""
    media = _n(d.get("media_atual"))
    cess = _data(d.get("data_cessacao"))
    ach = []
    if cat in ("individual", "facultativo"):
        ach.append(_a("erro", "Contribuinte individual (autônomo, MEI, empresário) e facultativo não têm direito ao auxílio-acidente pela lei atual (Lei 8.213/1991, art. 18, §1º)."))
    else:
        ach.append(_a("ok", "Sua categoria tem direito: empregado, empregado doméstico, trabalhador avulso e segurado especial (rural)."))
    ach.append(_a("ok" if seq == "sim" else "erro", "Sequela: " + ("o acidente deixou sequela que reduz a capacidade para o trabalho que você fazia. É isso que dá direito, mesmo continuando a trabalhar." if seq == "sim" else "sem sequela que reduza a capacidade para o seu trabalho não há auxílio-acidente.")))
    ach.append(_a("alerta", "Vale para acidente de qualquer natureza (trabalho, trânsito, em casa) e para doença do trabalho. Não precisa de carência."))
    resumo = [("Valor", f"50% do salário de benefício{f': {_brl(round(media * 0.5, 2))} por mês' if media else ''}")]
    if cess:
        resumo.append(("Começa em", _dt(cess + timedelta(days=1)) + " (dia seguinte ao fim do auxílio por incapacidade)"))
        anos = _meses(cess, hoje) // 12
        ach.append(_a("alerta" if anos >= 5 else "ok", f"Atrasados: pedindo agora, você pode receber até 5 anos para trás{' (parte mais antiga já prescreveu)' if anos >= 5 else ''} (art. 103, parágrafo único)."))
    ach.append(_a("ok", "Pode receber junto com o salário. O valor para quando você se aposentar (e entra na média da aposentadoria)."))
    return _res("Auxílio-acidente: indenização por sequela", resumo, ach,
                [_p("Separe", "CAT (se foi no trabalho), laudos e exames com a sequela, comunicado de fim do auxílio por incapacidade e carteira de trabalho."),
                 _p("Meu INSS", "Toque em 'Novo pedido' e pesquise 'Auxílio-Acidente'. Se o INSS negou na alta do auxílio, peça recurso em até 30 dias."),
                 _p("Perícia", "Na perícia, mostre o que mudou no seu trabalho depois do acidente (força, movimento, visão, audição)."),
                 _p("Depois", "Se o INSS negar, o recurso ou a ação judicial são caminhos comuns nesse benefício.")])


# pontos que o INSS confere no PPP e no LTCAT (IN PRES/INSS 128/2022; Decreto 3.048/1999, art. 68 e anexo IV; NR-15; NHO-01 e NHO-06 da Fundacentro)
LTCAT_PONTOS = [
    "LTCAT: o laudo precisa ser assinado por engenheiro de segurança ou médico do trabalho, com data, setor, função e o agente de risco medido. O PPP deve repetir o que está no laudo.",
    "Ruído: conta como especial acima de 80 dB até 05/03/1997, 90 dB até 18/11/2003 e 85 dB depois. A partir de 19/11/2003 a medição deve seguir a NHO-01 (dose/NEN), e o PPP precisa dizer a técnica usada.",
    "Calor e químicos: calor medido pelo IBUTG (NHO-06); químicos com o nome do produto e a concentração (ou avaliação qualitativa para os cancerígenos, como benzeno e amianto).",
    "EPI: para ruído, o protetor não tira o direito (STF, Tema 555). Para os demais agentes, se o PPP marcar 'EPI eficaz: S', o INSS pode negar: guarde provas de que o equipamento não eliminava o risco.",
    "Habitual e permanente: o PPP deve mostrar que a exposição era parte da rotina do trabalho, não ocasional. Confira também se há responsável pelos registros ambientais em cada período.",
]



def _tempo_reforma(d: dict, tc: int, hoje: date) -> tuple:
    """Tempo em 13/11/2019: o do CNIS (ou informado) vale como está; identifica contribuição contínua ou meses vazios depois da Reforma.
    Sem esse dado, estima supondo contribuição contínua e avisa."""
    desde = _meses(date(2019, 11, 13), hoje)  # meses passados desde a Reforma
    if not str(d.get("tempo_2019_anos") or "").strip():
        return max(0, tc - desde), [_a("alerta", "Sem o tempo até 13/11/2019, supomos que você contribuiu todo mês desde a Reforma. Se houve meses sem pagar, o tempo até a Reforma é maior e o pedágio muda: "
                                                 "envie o CNIS ou informe esse tempo para a conta exata.")]
    tc_ec, av = int(round(_n(d.get("tempo_2019_anos")) * 12)), []
    if tc_ec > tc:
        av.append(_a("alerta", f"O tempo até a Reforma ({_mtxt(tc_ec)}) é maior que o tempo total ({_mtxt(tc)}): usamos o tempo total. Confira os dois no CNIS."))
        tc_ec = tc
    pos = tc - tc_ec  # tempo contribuído depois da Reforma
    if pos > desde + 1:
        av.append(_a("alerta", f"O tempo depois da Reforma ({_mtxt(pos)}) passa dos {_mtxt(desde)} que se passaram desde 13/11/2019: confira o tempo total e o tempo até a Reforma "
                               "(dois trabalhos no mesmo mês contam uma vez só)."))
    elif pos >= desde - 1:
        av.append(_a("ok", f"Contribuição contínua desde a Reforma: {_mtxt(pos)} pagos depois de 13/11/2019, sem meses vazios. As regras de transição contam esse tempo seguido "
                           "e as datas futuras supõem que você continua contribuindo todo mês."))
    else:
        av.append(_a("alerta", f"Depois da Reforma há {_mtxt(desde - pos)} sem contribuição (pagou {_mtxt(pos)} dos {_mtxt(desde)} desde 13/11/2019). A simulação usa o tempo do CNIS "
                               f"({_mtxt(tc_ec)} até a Reforma + {_mtxt(pos)} depois). As datas futuras supõem que você volta a contribuir todo mês: cada mês sem pagar adia as regras. "
                               "Se houver trabalho nesses meses que não aparece no CNIS, peça o acerto para somar o tempo."))
    return tc_ec, av

def _cumprimento(regras, m, grau, gd, tc, tc_ec, esp, pcd, nasc, hoje, mag=0, rur=0) -> dict:
    """Regra mais vantajosa (maior valor; empate: a que chega antes) e quanto falta de cada requisito: carência, tempo e idade."""
    ok_v = [r for r in regras if r.get("valor_estimado_centavos")] or regras
    bv = max(ok_v, key=lambda r: (r.get("valor_estimado_centavos") or 0, -int(r["cumpre_em"].replace("-", ""))))
    return {"regra": bv["nome"], "data": "já cumpre" if bv.get("ja_cumpre") else _dt(date.fromisoformat(bv["cumpre_em"])),
            "valor": (bv.get("valor_estimado_centavos") or 0) / 100, "percentual": bv.get("percentual"),
            "itens": _requisitos(bv, m, grau, gd, tc, tc_ec, esp, pcd, nasc, hoje, mag, rur)}


# artigo de cada regra (o que fundamenta tempo, idade e pontos) e da carência
ART_REGRA = {"idade": "EC 103/2019, art. 18", "idade_progressiva": "EC 103/2019, art. 16", "pontos": "EC 103/2019, art. 15", "pedagio_50": "EC 103/2019, art. 17",
             "pedagio_100": "EC 103/2019, art. 20", "especial_pontos": "EC 103/2019, art. 21", "especial_idade": "EC 103/2019, art. 19, § 1º, I",
             "pcd_tempo": "LC 142/2013, art. 3º, I a III", "pcd_idade": "LC 142/2013, art. 3º, IV", "rural": "Lei 8.213/1991, art. 48, § 1º", "hibrida": "Lei 8.213/1991, art. 48, § 3º",
             "adq_85_95": "Lei 8.213/1991, art. 29-C; EC 103/2019, art. 3º", "adq_tempo": "Lei 8.213/1991, arts. 29, I, e 52; EC 103/2019, art. 3º",
             "adq_idade": "Lei 8.213/1991, arts. 48 e 50; EC 103/2019, art. 3º", "adq_proporcional": "EC 20/1998, art. 9º; EC 103/2019, art. 3º",
             "adq_especial": "Lei 8.213/1991, art. 57; EC 103/2019, art. 3º", "adq_professor_pontos": "Lei 8.213/1991, art. 29-C, § 3º; EC 103/2019, art. 3º",
             "adq_professor": "Lei 8.213/1991, art. 56; EC 103/2019, art. 3º", "adq_rural": "Lei 8.213/1991, art. 48, § 1º; EC 103/2019, art. 3º"}
ART_CARENCIA = "Lei 8.213/1991, arts. 24 e 25, II"


def _art_regra(k: str) -> str:
    k = (k or "").replace("_conv", "")
    if k in ART_REGRA:
        return ART_REGRA[k]
    if "prof" in k:
        return "EC 103/2019, arts. 15, § 3º, 16, § 2º, 19, § 1º, II, e 20, § 1º"
    if "rural" in k:
        return ART_REGRA["rural"]
    return "EC 103/2019, arts. 15 a 21"


def _regras_analise(regras, m, grau, gd, tc, tc_ec, esp, pcd, nasc, hoje, mag=0, rur=0, media=0.0, media_80=0.0) -> list:
    """Todas as regras analisadas: hoje cumpre ou não, o que falta em cada requisito, quando cumpre e a média de salários usada no valor."""
    out = []
    for r in regras:
        antiga = bool(r.get("adquirido"))  # direito adquirido: média dos 80% maiores salários desde 07/1994; regras novas: 100% dos salários (EC 103/2019, art. 26)
        mb = media_80 if antiga and media_80 else media
        media_txt = ("salário mínimo (rural)" if r.get("rural_sm") or r.get("salario_minimo") else
                     f"{_brl(mb)} — " + ("80% maiores salários desde 07/1994 (regra antiga, Lei 9.876/1999)" if antiga and media_80 else
                                          "média informada; a regra antiga usa os 80% maiores salários, o que costuma dar mais" if antiga else
                                          "100% dos salários desde 07/1994 (EC 103/2019, art. 26)")) if (mb or r.get("rural_sm")) else "informe a média dos salários"
        its = _requisitos(r, m, grau, gd, tc, tc_ec, esp, pcd, nasc, hoje, mag, rur)
        cumpre = bool(r.get("ja_cumpre") or r.get("adquirido")) or all(i["ok"] for i in its)
        quando = "já cumpre" if cumpre else (f"cumpre em {_dt(date.fromisoformat(r['cumpre_em']))}" if r.get("cumpre_em") else "não cumpre nos próximos anos")
        art = _art_regra(r.get("regra"))
        for i in its:  # o artigo de cada requisito
            i["artigo"] = ART_CARENCIA if i["rotulo"] == "Carência" else art
        out.append({"regra": r["nome"], "cumpre": cumpre, "quando": quando, "detalhe": r.get("detalhe") or "", "artigo": art,
                    "nao_cumpridos": [f"{i['rotulo']} ({i['artigo']}): tem {i['tem']}, precisa {i['precisa']}" + (f", faltam {i['falta']}" if i.get("falta") else "") for i in its if not i["ok"]],
                    "valor": (r.get("valor_estimado_centavos") or 0) / 100, "percentual": r.get("percentual"), "itens": its,
                    "media": mb, "media_texto": media_txt, "fator": r.get("fator"),
                    "falta": [f"{i['rotulo']}: faltam {i['falta']}" for i in its if not i["ok"] and i.get("falta")]})
    out.sort(key=lambda x: (not x["cumpre"], x["quando"] == "não cumpre nos próximos anos"))
    return out


def _requisitos(bv, m, grau, gd, tc, tc_ec, esp, pcd, nasc, hoje, mag=0, rur=0) -> list:
    """Requisitos de uma regra (carência, tempo, idade e pontos), com o que tem hoje, o que precisa e o que falta."""
    k, ano_c, idade = bv.get("regra", ""), int((bv.get("cumpre_em") or hoje.isoformat())[:4]), _meses(nasc, hoje)
    if bv.get("adquirido"):  # direito adquirido: requisitos conferidos com a idade e o tempo de 13/11/2019
        idade, tc = _meses(nasc, date(2019, 11, 13)), tc_ec
    idade_req = {"idade": 62 if m else 65, "pedagio_100": 57 if m else 60, "pcd_idade": 55 if m else 60, "adq_idade": 60 if m else 65, "adq_proporcional": 48 if m else 53,
                 "idade_progressiva": _sim._idade_progressiva(ano_c, m) / 12, "especial_idade": {15: 55, 20: 58, 25: 60}.get(grau, 60)}.get(k)
    tempo_req = {"idade": 15, "pcd_idade": 15, "adq_idade": 15, "pedagio_100": (30 if m else 35) + max(0, (30 if m else 35) * 12 - tc_ec) / 12,
                 "especial_pontos": grau, "especial_idade": grau, "adq_especial": grau, "adq_proporcional": 25 if m else 30, "pcd_tempo": {"grave": 20, "moderada": 24, "leve": 28}[gd] + (0 if m else 5)}.get(k, 30 if m else 35)
    if "rural" in k or k == "hibrida":
        tempo_req, idade_req = 15, (55 if m else 60) if "rural" in k else (62 if m else 65)
    elif "prof" in k:
        tempo_req = 25 if m else 30
    k = k.replace("_conv", "")
    tipo = "especial" if "especial" in k else "pcd" if k.startswith("pcd") else "rural" if "rural" in k else "hibrida" if k == "hibrida" else "professor" if "prof" in k else ""
    tem_t = {"especial": esp, "pcd": pcd, "rural": rur, "hibrida": tc + rur, "professor": mag}.get(tipo, tc)
    car = tc + rur if tipo in ("rural", "hibrida") else tc  # atividade rural conta como carência (Lei 8.213/1991, art. 39, I, e art. 48, §§ 2º e 3º)
    fmt = lambda a: _mtxt(int(round(a * 12)))
    its = [{"rotulo": "Carência", "tem": f"{car} " + ("meses (contribuições + atividade rural)" if tipo in ("rural", "hibrida") else "contribuições"), "precisa": "180 meses (15 anos)", "ok": car >= 180,
            "pct": min(100, round(car / 180 * 100)), "falta": f"{180 - car} contribuições" if car < 180 else ""},
           {"rotulo": {"especial": "Tempo de contribuição especial", "pcd": "Tempo de contribuição com deficiência", "rural": "Tempo rural", "hibrida": "Tempo rural + urbano", "professor": "Tempo de magistério"}.get(tipo, "Tempo de contribuição"), "tem": _mtxt(tem_t), "precisa": fmt(tempo_req),
            "ok": tem_t >= tempo_req * 12, "pct": min(100, round(tem_t / max(1, tempo_req * 12) * 100)), "falta": _mtxt(int(round(tempo_req * 12 - tem_t))) if tem_t < tempo_req * 12 else ""},
           {"rotulo": "Idade", "tem": _mtxt(idade), "precisa": fmt(idade_req) if idade_req else "não exige idade mínima" + (" (soma pontos: idade + tempo)" if "pontos" in k else ""),
            "ok": (not idade_req) or idade >= idade_req * 12, "pct": min(100, round(idade / (idade_req * 12) * 100)) if idade_req else 100,
            "falta": _mtxt(int(round(idade_req * 12 - idade))) if idade_req and idade < idade_req * 12 else ""}]
    pts_req = _sim._pontos_exigidos(hoje.year, m) if k == "pontos" else {15: 66, 20: 76, 25: 86}.get(grau) if k == "especial_pontos" else None
    if pts_req:  # regra de pontos: idade + tempo somados (EC 103/2019, arts. 15 e 21)
        pts = (idade + (esp if k == "especial_pontos" else tc)) / 12
        its.append({"rotulo": "Pontos (idade + tempo)", "tem": f"{pts:.1f}".replace(".", ",") + " pontos", "precisa": f"{pts_req} pontos em {hoje.year}", "ok": pts >= pts_req,
                    "pct": min(100, round(pts / pts_req * 100)), "falta": (f"{pts_req - pts:.1f}".replace(".", ",") + " pontos") if pts < pts_req else ""})
    return its


def requerimento_beneficio(d, hoje):
    b = BENEFICIOS.get(d.get("beneficio"))
    if not b:
        raise Entrada("Escolha o benefício.")
    nome, docs = b
    resumo, est, tabela, grafico, out_cumpr, analise = [("Benefício", nome), ("Documentos", str(len(docs)))], [], None, None, None, None
    grau, gd, esp, pcd, tc_ec = 25, "leve", 0, 0, 0
    media, anos, sexo = _n(d.get("media_atual")), _n(d.get("tempo_anos")), str(d.get("sexo") or "")
    if d.get("beneficio") in ("idade", "tempo", "especial", "pcd", "professor", "rural", "hibrida"):
        nasc = _data(d.get("nascimento"))
        so_rural = d.get("beneficio") == "rural" and _n(d.get("tempo_rural_anos")) > 0  # trabalhador rural: 1 salário mínimo, sem média nem tempo urbano
        if ((media > 0 and anos > 0) or so_rural) and sexo in ("m", "f") and nasc:
            tc = int(round(anos * 12))
            tc_ec, av = _tempo_reforma(d, tc, hoje)
            est += av
            grau = int(d.get("grau_especial") or 25) if str(d.get("grau_especial") or "25") in ("15", "20", "25") else 25
            esp = min(int(round(_n(d.get("tempo_especial_anos")) * 12)), tc) if d.get("beneficio") == "especial" else 0  # nunca maior que o tempo total
            if esp and esp < grau * 12:
                est.append(_a("alerta", f"Faltam {_mtxt(grau * 12 - esp)} de trabalho com risco para completar os {grau} anos da aposentadoria especial. A conta das regras especiais supõe que você "
                                        f"continua nesse trabalho, com PPP, até completar; se parar antes, valem só as regras gerais (o tempo com risco ainda conta a mais até 13/11/2019)."))
            # regra especial: 15, 20 ou 25 anos com risco + pontos ou idade mínima (EC 103/2019, arts. 19 e 21; Decreto 3.048/1999, anexo IV)
            pcd = min(int(round(_n(d.get("tempo_pcd_anos")) * 12)), tc) if d.get("beneficio") == "pcd" else 0  # LC 142/2013
            gd = d.get("grau_deficiencia") if d.get("grau_deficiencia") in ("grave", "moderada", "leve") else "leve"
            mag = min(int(round(_n(d.get("tempo_magisterio_anos")) * 12)), tc) if d.get("beneficio") == "professor" else 0
            rur = int(round(_n(d.get("tempo_rural_anos")) * 12)) if d.get("beneficio") in ("rural", "hibrida") else 0
            cat, ex = (("especial", {"esp": esp, "grau_especial": grau}) if esp else ("pcd", {"pcd": pcd, "grau_deficiencia": gd}) if pcd
                       else ("professor", {"mag": mag}) if mag else ("rural", {"rur": rur, "segue_rural": d.get("beneficio") == "rural"}) if rur else ("geral", {}))
            if _n(d.get("tempo_1998_anos")):
                ex["tc98"] = min(int(round(_n(d.get("tempo_1998_anos")) * 12)), tc_ec)
            if d.get("beneficio") == "pcd":
                est.append(_a("alerta", "Pessoa com deficiência (LC 142/2013): por tempo, 20/24/28 anos (mulher) ou 25/29/33 (homem) conforme o grau grave/moderado/leve, sem idade mínima e com 100% da média; "
                                        "por idade, 55 (mulher) ou 60 (homem) com 15 anos de contribuição na condição de deficiência. O grau é definido na avaliação médica e social do INSS." + ("" if pcd else " Informe o tempo com deficiência para ver essas regras.")))
            todas = _sim.simular(sexo, nasc, tc, tc_ec, hoje, True, int(media * 100), cat, ex)["regras"]
            regras = [r for r in todas if r.get("cumpre_em") and _meses(nasc, date.fromisoformat(r["cumpre_em"])) <= 80 * 12]  # regra só alcançada depois dos 80 anos não ajuda
            fora_80 = [r for r in todas if r not in regras]  # aparecem na análise como "não cumpre nos próximos anos"
            if esp:  # conversão do tempo especial em comum até 13/11/2019 (EC 103/2019, art. 25, § 2º; Decreto 3.048/1999, art. 70): soma o tempo a mais nas regras gerais
                f = {25: (1.4, 1.2), 20: (1.75, 1.5), 15: (2.33, 2.0)}[grau][1 if sexo == "f" else 0]
                esp_ec = min(max(0, esp - (tc - tc_ec)), tc_ec)  # tempo especial até 13/11/2019 (o que passou depois não converte)
                bonus = int(round(esp_ec * (f - 1)))
                if bonus:
                    conv = [dict(r, nome=r["nome"] + " (com tempo especial convertido)", regra=r.get("regra", "") + "_conv") for r in _sim.simular(sexo, nasc, tc + bonus, tc_ec + bonus, hoje, True, int(media * 100), "geral", {})["regras"]
                            if r.get("cumpre_em") and _meses(nasc, date.fromisoformat(r["cumpre_em"])) <= 80 * 12]  # inclui direito adquirido com o tempo convertido
                    regras += conv
                    est.append(_a("ok", f"Conversão do tempo especial: {_mtxt(esp_ec)} com risco até 13/11/2019 × {str(f).replace('.', ',')} = mais {_mtxt(bonus)} de contribuição nas regras gerais "
                                        "(EC 103/2019, art. 25, § 2º; Decreto 3.048/1999, art. 70). Depois da Reforma o tempo especial não é mais convertido."))
            m80 = _n(d.get("media_80"))
            for r in regras:  # direito adquirido: o valor usa a média dos 80% maiores salários (Lei 9.876/1999), quando informada ou lida
                if r.get("adquirido") and m80 and r.get("percentual") and not r.get("salario_minimo"):
                    r["valor_estimado_centavos"] = int(round(m80 * 100 * r["percentual"] / 100))
            for r in regras:  # data exata: o mês da regra, no dia do aniversário (as regras contam idade e tempo mês a mês)
                if r.get("adquirido") or r.get("ja_cumpre"):
                    continue
                y, m, _ = map(int, r["cumpre_em"].split("-"))
                r["cumpre_em"] = date(y, m, min(nasc.day, calendar.monthrange(y, m)[1])).isoformat()
            c = (hoje.year, hoje.month)
            for r in regras:  # o benefício fica entre o salário mínimo e o teto do INSS (Lei 8.213/1991, arts. 29, §2º, e 33)
                if ("rural" in (r.get("regra") or "") or r.get("salario_minimo")) and not r.get("valor_estimado_centavos") and r.get("percentual") is None and "rural" in (r.get("regra") or ""):  # rural: 1 salário mínimo
                    r["valor_estimado_centavos"], r["percentual"], r["rural_sm"] = int(round((sm(c) or 0) * 100)), None, True
                if r.get("valor_estimado_centavos"):  # regra com fator previdenciário: valor depende do fator (sem estimativa)
                    r["valor_estimado_centavos"] = int(round(max(sm(c) or 0, min(teto(c) or 1e9, (r.get("valor_estimado_centavos") or 0) / 100)) * 100))
            regras.sort(key=lambda r: (r["cumpre_em"], -(r.get("percentual") or 0)))
            if regras:
                b = next((r for r in regras if r.get("valor_estimado_centavos")), regras[0])  # a primeira regra com valor estimado (regra com fator não tem)
                v = (b.get("valor_estimado_centavos") or 0) / 100
                resumo.append(("Valor estimado da aposentadoria", f"{_brl(v)} por mês ({b['nome']}, a partir de {_dt(date.fromisoformat(b['cumpre_em']))})"))
                tabela = {"titulo": "Média e valor estimado em cada regra", "colunas": ["Regra", "Quando cumpre", "Média usada", "Percentual", "Valor estimado"],
                          "linhas": [[r["nome"], "já cumpre" if r.get("ja_cumpre") else _dt(date.fromisoformat(r["cumpre_em"])),
                                      "salário mínimo" if r.get("rural_sm") else (_brl(m80) + " (80% maiores)" if r.get("adquirido") and m80 else _brl(media) + (" (100% dos salários)" if not r.get("adquirido") else " (informada)")) if media else "—", (f"{str(r['percentual']).replace('.', ',')}% (fator {str(r['fator']).replace('.', ',')})" if r.get("fator") else f"{r['percentual']}%") if r.get("percentual") is not None else "salário mínimo" if r.get("rural_sm") else "fator previdenciário",
                                      _brl(r["valor_estimado_centavos"] / 100) if r.get("valor_estimado_centavos") else "informe a média dos salários" if not media else "depende do fator"] for r in regras]}
                if media > 0:
                    est.append(_a("ok", f"Estimativa com os documentos enviados (idade, {int(anos)} ano{'s' if int(anos) != 1 else ''} de contribuição e média de {_brl(media)}): veja a tabela com cada regra de transição "
                                        "(idade, idade mínima progressiva, pontos e pedágio). O valor final é calculado pelo INSS e muda se faltar vínculo ou salário no CNIS (EC 103/2019, arts. 15 a 20 e 26)."))
                else:
                    est.append(_a("ok", f"Estimativa com {_mtxt(rur)} de atividade rural: o trabalhador rural (segurado especial) recebe um salário mínimo. Para ver a híbrida (rural + urbana), informe o tempo urbano e a média dos salários."))
                grafico = [{"regra": r["nome"], "data": "já cumpre" if r.get("ja_cumpre") else _dt(date.fromisoformat(r["cumpre_em"])),
                            "valor": (r.get("valor_estimado_centavos") or 0) / 100, "percentual": r.get("percentual") or 0, "sm": bool(r.get("rural_sm"))} for r in regras if r.get("valor_estimado_centavos")]
                out_cumpr = _cumprimento(regras, sexo == "f", grau, gd, tc, tc_ec, esp, pcd, nasc, hoje, mag, rur)
                analise = _regras_analise(regras + [dict(r, cumpre_em=None) for r in fora_80], sexo == "f", grau, gd, tc, tc_ec, esp, pcd, nasc, hoje, mag, rur, media, _n(d.get("media_80")))
                resumo.append(("Regra mais vantajosa", f"{out_cumpr['regra']}: " + (f"{_brl(out_cumpr['valor'])} por mês" if out_cumpr["valor"] else "valor pelo fator previdenciário")))
                if d.get("beneficio") == "especial":
                    est += [_a("alerta", x) for x in LTCAT_PONTOS]
                if d.get("beneficio") in ("rural", "hibrida") and not rur:
                    est.append(_a("alerta", "Informe o tempo de atividade rural para ver as regras rural e híbrida (o INSS exige prova: autodeclaração e documentos do período)."))
                if d.get("beneficio") == "professor" and not mag:
                    est.append(_a("alerta", "Informe o tempo de magistério (educação infantil, fundamental ou médio) para ver as regras do professor."))
                if d.get("beneficio") == "especial" and not esp:
                    est.append(_a("alerta", f"Informe o tempo de trabalho com risco (com PPP ou pela função até 28/04/1995) para incluir a aposentadoria especial de {grau} anos na comparação."))
            else:
                est.append(_a("alerta", "Com esses dados nenhuma regra é cumprida nos próximos anos: confira o tempo e a data de nascimento."))
        else:
            est.append(_a("alerta", "Envie o CNIS com remunerações (ou preencha nascimento, tempo e média) para ver o valor estimado em cada regra."))
    out = _res(f"Requerimento: {nome}", resumo,
                est + [_a("alerta", "A data do pedido (DER) define o início dos atrasados: pedir cedo protege o trabalhador, mesmo com documento faltando.")] +
                [_a("alerta", f"Separe: {x}.") for x in docs],
                [_p("Meu INSS", "Entre com a conta gov.br do trabalhador (ou com procuração cadastrada)."),
                 _p("Meu INSS", f"Toque em 'Novo pedido' e pesquise '{nome}'."),
                 _p("Meu INSS", "Atualize telefone e e-mail; marque se há atividade especial, rural ou deficiência."),
                 _p("Meu INSS", "Anexe os documentos em PDF legível, um por arquivo, e envie."),
                 _p("Meu INSS", "Anote o número do protocolo e acompanhe em 'Consultar pedidos'; responda exigência em até 30 dias.")], tabela)
    if grafico:
        out["grafico"] = grafico  # comparação visual: data e valor de cada regra lado a lado
    if out_cumpr:
        out["cumprimento"] = out_cumpr  # requisitos da regra mais vantajosa: carência, tempo, idade e valor
    if analise:
        out["regras_analise"] = analise  # todas as regras: cumpre ou não e o que falta em cada requisito
    return out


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
        if ano >= 2026 and rend and rend / 12 <= 5000:
            itens.append({"rotulo": "IR 2026 (Lei 15.270/2025)", "valor": "Com renda até R$ 5.000 por mês, o imposto já é zerado pela redução da tabela; a isenção por doença ainda protege o 13º e as rendas acima disso"})
        itens.append({"rotulo": "Resultado esperado", "valor": f"Restituição de cerca de {_brl(v)} neste ano (mais a Selic), se não houver outra renda tributável"})
        blocos.append({"titulo": f"Retificadora {ano + 1} (ano-calendário {ano})", "itens": itens})
    achados.insert(0, _a("ok" if tot else "alerta", f"Restituição estimada: {_brl(tot)} desde {_dt(dl)}, mais a Selic que a Receita acrescenta." if tot else "Não há imposto a restituir nos anos informados."))
    achados += [_a("alerta", "A isenção vale para aposentadoria, pensão e reforma. Salário de quem ainda trabalha continua tributado (STJ, Tema 1.037)."),
                _a("alerta", "No ano do laudo, a conta é proporcional aos meses a partir do mês do laudo; confira os informes mês a mês se a renda variou.")]
    achados.append(_a("ok", "Desde janeiro de 2026, quem ganha até R$ 5.000 por mês já não paga IR, e entre R$ 5.000,01 e R$ 7.350 paga menos (Lei 15.270/2025). "
                      "A isenção por doença grave continua valendo para qualquer valor de aposentadoria, pensão ou reforma (Lei 7.713/1988, art. 6º, XIV)."))
    if ult:
        achados.append(_a("ok", f"Daqui em diante, deixa de ser retido cerca de {_brl(ult / 12)} por mês."))
    sit = d.get("situacao_receita") or "normal"
    pz = _data(d.get("prazo_exigencia"))
    exig = {"titulo": "Exigências da Receita e do INSS", "itens": [
        {"rotulo": "Laudo", "valor": "Laudo de serviço médico oficial com CID, data do início da doença e validade (se a doença for controlável). Sem ele o INSS e a Receita negam a isenção."},
        {"rotulo": "Para cada ano retificado", "valor": "Informe de rendimentos do ano, recibo da declaração original e a retificadora transmitida (guarde os três juntos)."},
        {"rotulo": "Pedido no INSS", "valor": "Protocolo do pedido de isenção no Meu INSS; a fonte para de reter a partir do mês seguinte à aprovação."}]}
    if sit in ("malha", "intimacao"):
        resta = (pz - hoje).days if pz else None
        exig["itens"].insert(0, {"rotulo": "Situação", "valor": ("Declaração retida em malha: aguarde a intimação ou antecipe a entrega dos documentos no e-CAC (Meu Imposto de Renda > Pendências de malha)."
                                                                if sit == "malha" else "Intimação recebida: responda no e-CAC (Processos Digitais) ou no endereço indicado, dentro do prazo.")
                                                               + (f" Prazo: {_dt(pz)} ({'vencido' if resta < 0 else f'faltam {resta} dias'})." if pz else "")})
        achados.insert(0, _a("erro" if pz and (pz - hoje).days <= 5 else "alerta", "Exigência da Receita em aberto: responda com o laudo oficial, os informes e a retificadora de cada ano"
                             + (f" até {_dt(pz)}." if pz else ".")))
    exig["itens"].append({"rotulo": "Se a Receita discordar", "valor": "Apresente impugnação em até 30 dias da notificação de lançamento, com o laudo e as súmulas do STJ (598 e 627) (Decreto 70.235/1972, art. 15)."})
    blocos.insert(0, exig)
    return _res("Isenção de IR por doença grave", [("Doença", d["doenca"]), ("Desde", _dt(dl)), ("Restituição estimada", _brl(tot))], achados,
                [_p("Médico", "Obtenha laudo de serviço médico oficial (SUS, INSS, perícia do Estado/Município) com CID, data do início da doença e, se for controlável, prazo de validade (Lei 9.250/1995, art. 30)."),
                 _p("Meu INSS ou fonte pagadora", "Peça a isenção: no Meu INSS, Novo pedido > 'Isenção de Imposto de Renda' e anexe o laudo. Previdência privada ou regime próprio: peça ao RH/fundo (Lei 7.713/1988, art. 6º, XIV)."),
                 _p("Programa do IR", "Para cada ano a restituir, faça a declaração retificadora: mova os proventos para 'Rendimentos Isentos' > item 'Pensão, proventos de aposentadoria ou reforma por moléstia grave' (IN RFB 1.500/2014, art. 6º, II)."),
                 _p("Programa do IR", "Em 'Rendimentos Tributáveis', mantenha a fonte pagadora com rendimento zero e o imposto retido do informe: é ele que volta (CTN, art. 165)."),
                 _p("e-CAC", "Acompanhe em 'Meu Imposto de Renda'; a restituição sai nos lotes, com Selic (Lei 9.250/1995, art. 39, § 4º)."),
                 _p("Se negar", "Negada a isenção ou passados os 5 anos administrativos (CTN, art. 168), cabe ação na Justiça Federal; lá o laudo particular serve (STJ, Súmula 598).")],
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
    sit, pz = d.get("situacao_receita") or "normal", _data(d.get("prazo_exigencia"))
    exig = {"titulo": "Exigências da Receita e retificações", "itens": [
        {"rotulo": "Para o pedido", "valor": "Contracheques ou folha de cada vínculo, guias pagas e o CNIS com remunerações de cada mês pedido (IN RFB 2.055/2021)."},
        {"rotulo": "Retificar a DIRPF", "valor": "Se a contribuição foi deduzida na declaração do IR, faça a retificadora do ano depois que a restituição for paga: a parte devolvida deixa de ser dedução (Lei 9.250/1995, art. 8º, II, d)."},
        {"rotulo": "Retificar a GFIP/DCTFWeb", "valor": "Se o excesso veio de erro da empresa (desconto acima do teto), peça a ela a retificação da DCTFWeb/eSocial do mês antes do pedido (IN RFB 2.005/2021)."}]}
    if sit in ("malha", "intimacao"):
        exig["itens"].insert(0, {"rotulo": "Situação", "valor": ("Pedido em análise com pendência: responda no e-CAC (Processos Digitais) com os documentos de cada mês." if sit == "malha" else "Intimação recebida: responda no e-CAC, dentro do prazo, com contracheques, guias e CNIS.")
                                                               + (f" Prazo: {_dt(pz)} ({'vencido' if (pz - hoje).days < 0 else f'faltam {(pz - hoje).days} dias'})." if pz else "")})
        achados.insert(0, _a("erro" if pz and (pz - hoje).days <= 5 else "alerta", "Exigência da Receita em aberto: responda com os documentos de cada mês" + (f" até {_dt(pz)}." if pz else ".")))
    ci_aliq = sorted({f"{(_n(x.get('aliquota')) or 20):g}" for rs in por.values() for x in rs if str(x.get("tipo") or "").startswith("contribuinte")})
    memoria = {"titulo": "Memória de cálculo", "itens": [
        {"rotulo": "Tabela de teto", "valor": TABELA_TETO_VERSAO + " (tetos anuais do RGPS de 2019 a 2026; mês fora da tabela não é conferido)"},
        {"rotulo": "Apurado em", "valor": _dt(hoje)},
        {"rotulo": "Documento de origem", "valor": str(d.get("documento_origem") or "Remunerações e descontos informados (CNIS, contracheques ou folha)")
                                                 + (f", pág. {d['pagina_origem']}" if d.get("pagina_origem") else "")},
        {"rotulo": "Alíquota aplicada", "valor": "Empregado: tabela progressiva da competência, limitada ao teto" + (f"; contribuinte individual: {', '.join(ci_aliq)}%" if ci_aliq else "")},
        {"rotulo": "Selic aplicada", "valor": "Nenhuma: os valores estão sem a Selic, que a Receita soma ao pagar"},
        {"rotulo": "Itens", "valor": f"{len(linhas)} competência(s), uma por linha na tabela: remuneração total, teto, devido, descontado e excesso"}]}
    exig["itens"].append({"rotulo": "Se a Receita negar", "valor": "Apresente manifestação de inconformidade em até 30 dias da ciência do despacho, com a planilha mês a mês deste relatório (Lei 9.430/1996, art. 74, § 9º)."})
    return _res("Restituição de contribuição acima do teto", [("Meses conferidos", str(len(linhas))), ("A restituir", _brl(tot))], achados,
                [_p("Documentos", "Junte os contracheques (ou a folha) de cada vínculo e as guias pagas, mês a mês (Lei 8.212/1991, art. 28, § 5º: o desconto somado para no teto)."),
                 _p("e-CAC", "Faça o pedido de restituição de contribuição previdenciária paga a maior na Receita Federal (PER/DCOMP Web, ou processo digital no e-CAC com o formulário de restituição) (IN RFB 2.055/2021, art. 3º)."),
                 _p("Prazo", "Peça até 5 anos de cada pagamento; meses mais antigos estão prescritos (CTN, art. 168, I)."),
                 _p("Exigência", "Se a Receita pedir documentos, responda no e-CAC dentro do prazo, mês a mês, com contracheque, guia e CNIS (IN RFB 2.055/2021)."),
                 _p("Programa do IR", "Recebida a restituição, retifique a DIRPF do ano em que a contribuição foi deduzida, reduzindo a dedução pelo valor devolvido (Lei 9.250/1995, art. 8º, II, d)."),
                 _p("Daqui em diante", "Entregue a cada empregador a declaração da remuneração do outro vínculo: o desconto passa a parar no teto (IN RFB 2.110/2022).")],
                {"colunas": ["Competência", "Vínculos", "Remuneração total", "Teto", "Devido", "Descontado", "Excesso", "Situação"], "linhas": linhas}, aviso=AVISO_TAB, blocos=[memoria, exig])


# ---------------------------------------------------------------- guia de contribuição em atraso (GPS)
CATEGORIAS = {"socio_20": ("1007", "Sócio com pró-labore (contribuinte individual) — 20%", .20), "ci_20": ("1007", "Contribuinte individual — 20%", .20), "ci_11": ("1163", "Contribuinte individual — plano simplificado 11%", .11),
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
    media_ind = _n(d.get("media_indenizacao"))
    t_hoje, ind_tot = teto((hoje.year, hoje.month)) or 0, 0.0
    for r in sorted(rows, key=lambda x: _comp(x["competencia"])):
        c = _comp(r["competencia"])
        if date(c[0] + 5, c[1], 28) < pg and media_ind and aliq >= .20:  # mais de 5 anos: indenização (Lei 8.212/1991, art. 45-A)
            venc = _vencimento(c)
            princ = round(min(media_ind, t_hoje) * .20, 2)
            meses = (pg.year - venc.year) * 12 + pg.month - venc.month
            juros, multa = round(princ * min(meses * .005, .50), 2), round(princ * .10, 2)
            ind_tot += princ + juros + multa
            linhas.append([_ct(c), _brl(min(media_ind, t_hoje)), _brl(princ), _brl(multa), _brl(juros), _brl(princ + juros + multa), _dt(venc), "indenização: peça o cálculo no Meu INSS"])
            continue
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
    if ind_tot:
        tot += ind_tot
        achados.append(_a("alerta", f"Meses com mais de 5 anos: estimativa de indenização de {_brl(ind_tot)} (20% da sua média, juros de 0,5% ao mês até 50% e multa de 10%). "
                                    "Não se paga por guia comum: peça no Meu INSS 'Cálculo de contribuição em atraso (indenização)' com as provas do trabalho (Lei 8.212/1991, art. 45-A, §§ 1º a 3º)."))
    if d.get("categoria") == "socio_20":
        achados.append(_a("alerta", "Sócio: o INSS não presume que a própria empresa descontou; o tempo só conta depois de pago e com prova do pró-labore (contrato social, recibos, extratos). "
                                    "A empresa também fica devendo os 20% dela sobre o pró-labore, se não estiver no Simples: acerte com o contador (Lei 8.212/1991, arts. 22, III, e 45-A)."))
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
                         {"id": "media_calculada", "rotulo": "Sua média dos salários (opcional)", "tipo": "moeda"},
                         {"id": "nascimento", "rotulo": "Data de nascimento (para comparar todas as regras na DIB)", "tipo": "data", "opcional": True},
                         {"id": "tempo_2019_anos", "rotulo": "Tempo até 13/11/2019 (anos, opcional)", "tipo": "numero", "opcional": True},
                         {"id": "media_atual", "rotulo": "Média de 100% dos salários (opcional)", "tipo": "moeda", "opcional": True},
                         {"id": "media_80", "rotulo": "Média dos 80% maiores salários (opcional)", "tipo": "moeda", "opcional": True},
                         {"id": "tempo_especial_anos", "rotulo": "Tempo com possibilidade de enquadramento especial (anos, PPP/LTCAT, opcional)", "tipo": "numero", "opcional": True}],
              "docs": ["carta_inss", "cnis", "ctps", "ppp", "ltcat"]},
    "pagamento": {"intro": "Uma linha por mês do extrato de pagamento.",
                  "campos": [{"id": "inicio", "rotulo": "Desde (MM/AAAA, opcional)", "tipo": "competencia"}],
                  "tabela": [_comp_f, {"id": "bruto", "rotulo": "Valor bruto", "tipo": "moeda"}, {"id": "liquido", "rotulo": "Valor líquido", "tipo": "moeda"}], "docs": ["extrato_pagamento", "carta_inss"]},
    "pagamento_requerimento": {"intro": "Uma linha por mês do extrato; o requerimento sai pronto para o Meu INSS.",
                               "campos": [{"id": "titular", "rotulo": "Nome do titular", "tipo": "texto"}, {"id": "nb", "rotulo": "Número do benefício", "tipo": "texto"},
                                          {"id": "inicio", "rotulo": "Desde (MM/AAAA, opcional)", "tipo": "competencia"}],
                               "tabela": [_comp_f, {"id": "bruto", "rotulo": "Valor bruto", "tipo": "moeda"}, {"id": "liquido", "rotulo": "Valor líquido", "tipo": "moeda"}], "docs": ["extrato_pagamento"]},
    "bpc": {"intro": "Responda sobre a família e a renda: o app mostra se cabe o BPC (1 salário mínimo) e o passo a passo.", "docs": [],
            "campos": [{"id": "tipo", "rotulo": "O pedido é por", "tipo": "opcao", "opcoes": [{"v": "idoso", "r": "Idade (65 anos ou mais)"}, {"v": "deficiencia", "r": "Deficiência"}]},
                       {"id": "nascimento", "rotulo": "Data de nascimento", "tipo": "data"},
                       {"id": "pessoas", "rotulo": "Quantas pessoas moram na casa (contando você)", "tipo": "numero"},
                       {"id": "renda_familia", "rotulo": "Renda total da família por mês (R$)", "tipo": "moeda"},
                       {"id": "cadunico", "rotulo": "Tem Cadastro Único (CadÚnico) atualizado?", "tipo": "opcao", "opcoes": [{"v": "sim", "r": "Sim"}, {"v": "nao", "r": "Não"}]}]},
    "auxilio_acidente": {"intro": "Responda sobre o acidente e a sequela: o app mostra se tem direito, o valor e como pedir.", "docs": ["cnis", "ctps"],
                         "instrucao": "Do CNIS, tire a média dos salários de contribuição desde 07/1994 e a data de fim do último auxílio por incapacidade.",
                         "campos": [{"id": "categoria", "rotulo": "Como você trabalhava no acidente", "tipo": "opcao", "opcoes": [{"v": "empregado", "r": "Empregado(a) com carteira"}, {"v": "domestico", "r": "Empregado(a) doméstico(a)"}, {"v": "avulso", "r": "Avulso"}, {"v": "especial", "r": "Rural (segurado especial)"}, {"v": "individual", "r": "Autônomo, MEI ou empresário"}, {"v": "facultativo", "r": "Facultativo"}]},
                                    {"id": "sequela", "rotulo": "Ficou sequela que atrapalha o seu trabalho?", "tipo": "opcao", "opcoes": [{"v": "sim", "r": "Sim"}, {"v": "nao", "r": "Não"}]},
                                    {"id": "data_cessacao", "rotulo": "Quando terminou o auxílio por incapacidade (se recebeu)", "tipo": "data"},
                                    {"id": "media_atual", "rotulo": "Média dos salários de contribuição (R$)", "tipo": "moeda"}]},
    "requerimento_beneficio": {"intro": "Escolha o benefício: sai a lista de documentos, o passo a passo do pedido e, nas aposentadorias, o valor estimado em cada regra (envie o CNIS para preencher).",
                               "campos": [{"id": "beneficio", "rotulo": "Benefício", "tipo": "opcao", "opcoes": [{"v": k, "r": v[0]} for k, v in BENEFICIOS.items()]},
                                          {"id": "sexo", "rotulo": "Sexo", "tipo": "opcao", "opcoes": [{"v": "m", "r": "Masculino"}, {"v": "f", "r": "Feminino"}], "se": {"beneficio": ["idade", "tempo", "especial", "pcd", "professor", "rural", "hibrida"]}},
                                          {"id": "nascimento", "rotulo": "Nascimento", "tipo": "data", "se": {"beneficio": ["idade", "tempo", "especial", "pcd", "professor", "rural", "hibrida"]}},
                                          {"id": "tempo_anos", "rotulo": "Tempo de contribuição hoje (anos)", "tipo": "numero", "se": {"beneficio": ["idade", "tempo", "especial", "pcd", "professor", "rural", "hibrida"]}},
                                          {"id": "media_atual", "rotulo": "Média dos salários de contribuição (R$)", "tipo": "moeda", "se": {"beneficio": ["idade", "tempo", "especial", "pcd", "professor", "rural", "hibrida"]}},
                                          {"id": "media_80", "rotulo": "Média dos 80% maiores salários (R$, opcional: regras antigas)", "tipo": "moeda", "opcional": True, "se": {"beneficio": ["idade", "tempo", "especial", "pcd", "professor", "rural", "hibrida"]}},
                                          {"id": "tempo_especial_anos", "rotulo": "Tempo de trabalho com risco (anos, com PPP ou enquadramento)", "tipo": "numero", "se": {"beneficio": ["especial"]}},
                                          {"id": "grau_especial", "rotulo": "Tipo de risco (anos exigidos)", "tipo": "opcao", "se": {"beneficio": ["especial"]},
                                           "opcoes": [{"v": "25", "r": "25 anos: ruído, calor, químicos, hospital, eletricidade (o mais comum)"}, {"v": "20", "r": "20 anos: amianto ou mina de superfície"}, {"v": "15", "r": "15 anos: mina subterrânea, na frente de trabalho"}]},
                                          {"id": "tempo_magisterio_anos", "rotulo": "Tempo de magistério (anos de sala de aula)", "tipo": "numero", "se": {"beneficio": ["professor"]}},
                                          {"id": "tempo_rural_anos", "rotulo": "Tempo de atividade rural (anos)", "tipo": "numero", "se": {"beneficio": ["rural", "hibrida"]}},
                                          {"id": "tempo_2019_anos", "rotulo": "Tempo de contribuição até 13/11/2019, data da Reforma (anos, opcional: sai do CNIS)", "tipo": "numero", "se": {"beneficio": ["idade", "tempo", "especial", "pcd", "professor", "rural", "hibrida"]}},
                                          {"id": "tempo_1998_anos", "rotulo": "Tempo de contribuição até 16/12/1998 (anos, opcional: sai do CNIS e analisa a proporcional)", "tipo": "numero", "se": {"beneficio": ["tempo", "professor"]}},
                                          {"id": "tempo_pcd_anos", "rotulo": "Tempo de contribuição com a deficiência (anos)", "tipo": "numero", "se": {"beneficio": ["pcd"]}},
                                          {"id": "grau_deficiencia", "rotulo": "Grau da deficiência (o INSS confirma na avaliação)", "tipo": "opcao", "se": {"beneficio": ["pcd"]},
                                           "opcoes": [{"v": "grave", "r": "Grave"}, {"v": "moderada", "r": "Moderada"}, {"v": "leve", "r": "Leve"}]}],
                               "docs": ["cnis", "ctps"], "instrucao": "Do CNIS, tire o nascimento, o tempo total de contribuição em anos, a média de todos os salários de contribuição desde 07/1994, "
                                                              "o tempo de contribuição somado até 13/11/2019 (tempo_2019_anos) e até 16/12/1998 (tempo_1998_anos), em anos com uma casa decimal, contando só os períodos dos vínculos até essas datas."},
    "isencao_ir": {"intro": "Informe a doença, a data de início que está no laudo e, de cada ano, o imposto retido no informe de rendimentos da aposentadoria ou pensão.",
                   "campos": [{"id": "doenca", "rotulo": "Doença", "tipo": "opcao", "opcoes": [{"v": x, "r": x} for x in DOENCAS]},
                              {"id": "data_laudo", "rotulo": "Início da doença no laudo (data do diagnóstico; se não houver, a data do laudo)", "tipo": "data"},
                              {"id": "nome_fonte", "rotulo": "Fonte pagadora (vazio = INSS)", "tipo": "texto"}, {"id": "cnpj_fonte", "rotulo": "CNPJ da fonte pagadora (vazio = INSS)", "tipo": "texto"},
                              {"id": "tem_65", "rotulo": "Tem 65 anos ou mais?", "tipo": "opcao", "opcoes": _sn},
                              {"id": "situacao_receita", "rotulo": "Situação na Receita", "tipo": "opcao", "opcoes": [{"v": "normal", "r": "Normal (sem pendência)"}, {"v": "malha", "r": "Declaração em malha fina"}, {"v": "intimacao", "r": "Recebi intimação ou exigência"}]},
                              {"se": {"situacao_receita": ["malha", "intimacao"]}, "id": "prazo_exigencia", "rotulo": "Prazo para responder (se houver)", "tipo": "data"}],
                   "tabela_titulo": "Imposto retido em cada ano", "tabela_ajuda": "Um ano por linha, com os valores do informe de rendimentos. A leitura do informe preenche sozinha.",
                   "tabela": [{"id": "ano", "rotulo": "Ano", "tipo": "numero"}, {"id": "rendimento", "rotulo": "Rendimento tributável da aposentadoria", "tipo": "moeda"},
                              {"id": "ir_retido", "rotulo": "IR retido no ano", "tipo": "moeda"}, {"id": "decimo_terceiro", "rotulo": "13º salário (opcional)", "tipo": "moeda"},
                              {"id": "ir_13", "rotulo": "IR retido no 13º (opcional)", "tipo": "moeda"}], "docs": ["laudo", "informe_rendimentos", "declaracao_ir"]},
    "restituicao_teto": {"intro": "Uma linha por vínculo e competência, com a remuneração e o INSS descontado (ou pago na guia).",
                         "campos": [{"id": "situacao_receita", "rotulo": "Situação na Receita", "tipo": "opcao", "opcoes": [{"v": "normal", "r": "Ainda não pedi ou sem pendência"}, {"v": "malha", "r": "Pedido com pendência"}, {"v": "intimacao", "r": "Recebi intimação ou exigência"}]},
                                     {"se": {"situacao_receita": ["malha", "intimacao"]}, "id": "prazo_exigencia", "rotulo": "Prazo para responder (se houver)", "tipo": "data"}],
                         "tabela": [_comp_f, {"id": "tipo", "rotulo": "Tipo", "tipo": "opcao", "opcoes": [{"v": "empregado", "r": "Empregado"}, {"v": "contribuinte", "r": "Contribuinte individual"}]},
                                    {"id": "vinculo", "rotulo": "Empregador", "tipo": "texto"}, {"id": "remuneracao", "rotulo": "Remuneração", "tipo": "moeda"}, {"id": "descontado", "rotulo": "INSS descontado/pago", "tipo": "moeda"},
                                    {"id": "aliquota", "rotulo": "Alíquota CI (20 ou 11)", "tipo": "numero"}], "docs": ["contracheques", "guias"]},
    "guia_atraso": {"intro": "Escolha a categoria e as competências em atraso; sai a guia preenchida e o passo a passo para pagar.",
                    "campos": [{"id": "categoria", "rotulo": "Categoria", "tipo": "opcao", "opcoes": [{"v": k, "r": v[1]} for k, v in CATEGORIAS.items()]},
                               {"id": "nome", "rotulo": "Nome completo (campo 1 da guia)", "tipo": "texto"}, {"id": "contato", "rotulo": "Telefone e endereço (campo 1)", "tipo": "texto"},
                               {"id": "nit", "rotulo": "NIT/PIS", "tipo": "texto"}, {"id": "data_pagamento", "rotulo": "Vai pagar em (dd/mm/aaaa)", "tipo": "data"},
                               {"se": {"categoria": ["socio_20", "ci_20"]}, "id": "media_indenizacao", "rotulo": "Sua média de salários (para meses com mais de 5 anos; está no extrato do INSS)", "tipo": "moeda"}],
                    "tabela": [_comp_f, {"id": "salario", "rotulo": "Salário de contribuição (20%)", "tipo": "moeda"}], "docs": ["cnis", "guias"]},
}

# o que cada documento precisa ter (análise do documento enviado e lista "o que separar")
DOC_REQ = {
    "dtc": ("DTC e DTS (prefeitura ou órgão público)", ["períodos de entrada e saída", "cargo", "assinatura do responsável do RH", "dados do órgão (CNPJ)"]),
    "ctc": ("CTC do regime próprio (servidor)", ["períodos certificados", "tempo líquido em dias", "assinatura e homologação do instituto de previdência"]),
    "folha": ("Folha de pagamento", ["competência", "nome e CPF de cada trabalhador", "remuneração e base de INSS", "desconto de INSS"]),
    "esocial": ("Relatório de eventos do eSocial/DCTFWeb", ["competência", "base de cálculo declarada", "contribuição declarada", "recibo de transmissão"]),
    "guias": ("Guias pagas (DARF/GPS)", ["competência", "código de pagamento", "valor", "autenticação ou comprovante de pagamento"]),
    "ltcat": ("Laudo ambiental (LTCAT/PGR)", ["função e setor", "agentes e medições", "limite de tolerância", "data e assinatura do engenheiro ou médico do trabalho"]),
    "lista_funcoes": ("Lista de funções/quadro", ["função e setor", "quantidade de pessoas", "nascimento e sexo (para idade do quadro)"]),
    "ppp": ("PPP", ["períodos e funções", "agentes e intensidade", "EPI e CA", "responsável técnico e assinatura"]),
    "auto_infracao": ("Auto de infração", ["número do auto/processo", "data da ciência", "competências cobradas", "principal, multa e juros", "relatório fiscal"]),
    "carta_inss": ("Carta de concessão", ["espécie e número do benefício", "DER e DIB", "salário de benefício", "renda mensal inicial", "tempo considerado"]),
    "cnis": ("CNIS com remunerações", ["vínculos com início e fim", "remunerações mês a mês", "indicadores de pendência"]),
    "ctps": ("Carteira de Trabalho (foto das páginas do modelo físico ou PDF da digital)", ["contratos com admissão e saída", "função", "anotações de salário"]),
    "extrato_pagamento": ("Extrato de pagamento", ["competência", "valor bruto e líquido", "descontos"]),
    "laudo": ("Laudo médico", ["nome do paciente", "doença e CID", "data do início da doença", "nome, assinatura e CRM", "serviço médico oficial (para o pedido administrativo)"]),
    "informe_rendimentos": ("Informe de rendimentos", ["ano-calendário", "CNPJ da fonte pagadora", "rendimento tributável", "imposto retido"]),
    "declaracao_ir": ("Declarações do IR e recibos", ["ano", "rendimentos declarados", "número do recibo (necessário para retificar)"]),
    "contracheques": ("Contracheques de cada vínculo", ["competência", "empregador", "remuneração", "INSS descontado"]),
}


for _e in ESQUEMAS.values():
    for _f in _e.get("campos", []) + _e.get("tabela", []):
        ROTULOS.setdefault(_f["id"], re.sub(r"\s*\(.*\)$", "", _f["rotulo"]))


COMO_OBTER = {"dtc": ["O que é: a DTC (Declaração de Tempo de Contribuição) é feita pelo RH da prefeitura ou do órgão público e confirma o tempo em que você trabalhou lá contribuindo para o INSS (contratado, comissionado ou temporário).",
                       "A DTS (Declaração de Tempo de Serviço) vem junto: mostra o cargo, as datas de entrada e saída e as faltas ou licenças.",
                       "Como pedir: vá ao RH (Gestão de Pessoas) do órgão, ou ao protocolo da prefeitura, com RG, CPF e número do PIS/PASEP, e peça a DTC no modelo do INSS (Anexo IV da IN PRES/INSS 128/2022) e a DTS.",
                       "Confira se tem a assinatura do responsável, o carimbo ou assinatura gov.br e todos os períodos. Envie aqui e, depois, no Meu INSS junto do pedido."],
              "ctc": ["O que é: a CTC (Certidão de Tempo de Contribuição) é feita pelo regime próprio dos servidores (instituto de previdência do município, estado ou União) e leva o seu tempo de servidor efetivo para o INSS.",
                      "Como pedir: no instituto de previdência ou no RH do órgão, peça a CTC para averbar no INSS. Você pode pedir só uma parte do tempo (os anos que faltam para a regra).",
                      "Atenção: o tempo levado para o INSS sai do regime próprio e não pode ser usado nos dois lugares. Se ainda pensa em se aposentar como servidor, leve só o necessário.",
                      "Envie a CTC aqui e, depois, no Meu INSS, no pedido de aposentadoria ou de 'Averbação de tempo de contribuição'."],
              "ctps": ["Carteira digital: abra o app Carteira de Trabalho Digital (ou o site gov.br/trabalho) e entre com a conta gov.br.",
                        "Toque em 'Contratos', depois no ícone de compartilhar (ou 'Enviar/Exportar') e escolha 'PDF'. Envie esse PDF aqui.",
                        "Carteira física (de papel): fotografe a página da foto, a de qualificação e cada página de contrato, com boa luz e sem cortar as bordas.",
                        "Pode enviar até 6 arquivos de uma vez; a leitura preenche os vínculos sozinha e você só confere.",
                        "Confira cada emprego: algumas empresas assinam a carteira mas não pagam o INSS, e esse emprego não aparece no extrato do Meu INSS (CNIS). Se for o seu caso, marque 'Não' em 'Aparece no extrato do INSS?' para o app mostrar como corrigir."],
              "ppp": ["O que é: o PPP é um formulário que a empresa preenche contando os riscos do seu trabalho (barulho, produtos químicos, eletricidade, hospital). Com ele, esse tempo pode contar a mais para a aposentadoria.",
                      "Pelo celular (empregos de 2023 em diante): no app Meu INSS, procure 'PPP' e baixe o PDF que a empresa enviou.",
                      "Empregos mais antigos ou se não aparecer: peça o PPP por escrito ao RH da empresa. A empresa é obrigada a entregar (Lei 8.213/1991, art. 58, § 4º).",
                      "Empresa fechada: peça ajuda ao sindicato da sua profissão; também dá para usar o laudo de uma empresa com o mesmo tipo de trabalho."],
              "cnis": ["Entre no Meu INSS (app ou meu.inss.gov.br) com a conta gov.br.", "Toque em 'Extrato de Contribuição (CNIS)' e escolha o extrato COM REMUNERAÇÕES ('Relações Previdenciárias e Remunerações'); o extrato simples, sem os salários, não serve.", "Baixe o PDF e envie aqui."]}


def esquema(motor: str) -> dict:
    e = ESQUEMAS[motor]
    return {**{k: v for k, v in e.items() if k not in ("docs", "instrucao")}, "usa_ia": False, "como_obter": {k: COMO_OBTER[k] for k in e["docs"] if k in COMO_OBTER}, "documentos": [{"kind": k, "nome": DOC_REQ[k][0], "deve_conter": DOC_REQ[k][1]} for k in e["docs"]]}


_FUN = {"folha_esocial": folha_esocial, "retencao": retencao, "desoneracao": desoneracao, "compensacao": compensacao, "passivo": passivo,
        "envelhecimento": envelhecimento, "exposicao": exposicao, "auto": auto, "carta": carta, "pagamento": pagamento,
        "pagamento_requerimento": lambda d, h: pagamento(d, h, True), "requerimento_beneficio": requerimento_beneficio, "bpc": bpc, "auxilio_acidente": auxilio_acidente,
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
            "requerimento-beneficio-trabalhador": "requerimento_beneficio", "requerimento-beneficio-cliente": "requerimento_beneficio", "requerimento-beneficio": "requerimento_beneficio", "bpc-loas": "bpc", "auxilio-acidente": "auxilio_acidente",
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
            "O layout muda: o documento pode ser de outra versão ou modelo (CNIS antigo ou novo, carteira física ou digital, PPP de qualquer modelo, holerite de qualquer empresa), "
            "com colunas em outra ordem, rótulos com outro nome, tabelas que continuam na página seguinte e páginas fora de ordem. Ache cada dado pelo significado e pelo conteúdo, "
            "não pela posição; leia todas as páginas antes de responder. "
            "Cruzamento: inclua no JSON a chave \"cruzamento\":[{\"assunto\":\"\",\"documentos\":\"\",\"usado\":\"\",\"prova\":\"\",\"divergencia\":\"\",\"motivo\":\"\"}] "
            "comparando entre os documentos enviados o que se repete: nome, data de nascimento e CPF (certidões e documentos pessoais); vínculos, datas e salários (CNIS x carteira); "
            "empresa, cargo/função e período do PPP e do LTCAT x CNIS e carteira; salários e contribuições de holerites e carnês x CNIS (o que falta no CNIS). "
            "Quando divergirem, em 'usado' ponha o dado MAIS FAVORÁVEL ao segurado, em 'prova' o documento que sustenta esse dado e em 'divergencia' os valores de cada documento; "
            "use esse mesmo dado nos campos do formulário. Com um documento só, deixe cruzamento vazio. "
            f"Significado de cada campo: {sentido}. " + (e.get("instrucao", "") + " " if e.get("instrucao") else "") +
            (("Comparação carteira x CNIS: se entre os documentos houver a carteira de trabalho (CTPS) E o extrato do INSS (CNIS), monte em 'linhas' os vínculos da carteira e marque no_cnis='sim' quando o mesmo emprego (mesma empresa e datas parecidas) aparece no CNIS e no_cnis='nao' quando não aparece. "
              "Inclua também no JSON a chave \"comparacao\":[{\"empresa\":\"\",\"inicio\":\"\",\"fim\":\"\",\"situacao\":\"\",\"observacao\":\"\"}] com situacao = falta_no_cnis (só na carteira), datas_diferentes (está nos dois, mas início ou fim não batem), "
              "sem_remuneracao (está no CNIS sem salários de algum período) ou confere. Se só houver um dos dois documentos, deixe comparacao vazia. "
              "Quando carteira e CNIS divergirem, use em 'linhas' o dado MAIS VANTAJOSO para a pessoa (início mais antigo, fim mais recente, vínculo que só aparece em um deles) "
              "e acrescente na linha a chave \"divergencia\" descrevendo os dois valores (ex.: 'Carteira: 01/02/1995 a 10/10/2005; CNIS: 01/03/1995 a 10/10/2004'). ") if "no_cnis" in cols else "") +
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


def _mtxt(m: int) -> str:
    a, mm = m // 12, m % 12
    ta, tm = f"{a} ano{'s' if a != 1 else ''}", f"{mm} {'mês' if mm == 1 else 'meses'}"
    return (ta + (f" e {tm}" if mm else "")) if a else tm


import re as _re
# funções que contam como tempo especial só pelo nome anotado na carteira, até 28/04/1995 (enquadramento: Decretos 53.831/1964 e 83.080/1979)
ENQ_FUNCOES = _re.compile(r"(?!guarda[- ]livros)(?:motorista de (onibus|ônibus|caminh|carreta)|cobrador de (onibus|ônibus)|tratorista|vigilante|vigia|guarda|enfermeir|auxiliar de enfermagem|t[eé]cnic[oa] de enfermagem|m[eé]dic|dentista|odont|eletricista|soldador|forneiro|fundidor|metal[uú]rgic|mineiro|minera[cç]|qu[ií]mic|laboratorista|bombeiro|aeronauta|piloto|comiss[aá]ri[oa] de bordo|telefonista|torneiro|pintor a pistola|jateador)", _re.I)
# funções com risco provável depois de 1995: o tempo especial só conta com o formulário PPP da empresa
RISCO_FUNCOES = _re.compile(ENQ_FUNCOES.pattern + r"|motorista|frentista|mec[aâ]nic|pintor|caldeir|serralheir|marcene|operador de (m[aá]quina|empilhadeira|caldeira|prensa)|prensista|produ[cç][aã]o|hospital|laborat|coletor|gari|agente de sa[uú]de|radiolog|raio|frigor[ií]fic|a[cç]ougue|galvan|petroqu|refinaria|usina", _re.I)
FIM_ENQ = date(1995, 4, 28)


def _meses(a, b) -> int:
    return max(0, (b.year - a.year) * 12 + b.month - a.month)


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
    tc = int(round(anos * 12 + _n(d.get("tempo_meses"))))
    tc_ec, aviso_reforma = _tempo_reforma(d, tc, hoje)
    # condições que reduzem o tempo: atividade especial, deficiência (LC 142/2013), professor ou rural
    # tempo especial: o app identifica pelos vínculos lidos do CNIS e da carteira (função); o cliente só diz se manda o PPP
    # a função anotada (lida ou digitada) já indica: até 28/04/1995 conta por enquadramento (sem PPP); depois, só com o PPP
    vinc_esp = []
    for v in d.get("linhas") or []:
        func = str(v.get("funcao") or "")
        marcado = str(v.get("especial") or "").lower().startswith("s")
        if not (marcado or RISCO_FUNCOES.search(func)) or str(v.get("especial") or "").lower().startswith("n"):
            continue
        ini, fim = _data(v.get("inicio")), _data(v.get("fim")) or hoje
        if ini and fim > ini:
            enq = _meses(ini, min(fim, FIM_ENQ)) if ENQ_FUNCOES.search(func) and ini <= FIM_ENQ else 0
            vinc_esp.append({**v, "meses": _meses(ini, fim), "enq_m": enq, "ini": ini, "fim": fim, "auto": not marcado,
                             "com_ppp": str(v.get("ppp") or "").startswith("enviar")})
    com_algum = any(v["com_ppp"] for v in vinc_esp)  # PPP misto: o cálculo usa só os vínculos com PPP
    enq_m = min(sum(v["enq_m"] for v in vinc_esp), tc)  # enquadramento: entra no cálculo sem precisar de PPP
    esp_m = min(sum(v["enq_m"] + ((v["meses"] - v["enq_m"]) if (v["com_ppp"] or not com_algum) else 0) for v in vinc_esp), tc)
    sem_ppp = [v for v in vinc_esp if not v["com_ppp"] and v["meses"] > v["enq_m"]]
    esp_tipo = "ppp" if esp_m else None
    grau = 25
    pcd_g = d.get("pcd") if d.get("pcd") in ("leve", "moderada", "grave") else None
    if d.get("pcd") == "nao_sei":  # estimativa pelas respostas de funcionalidade (o grau oficial sai da avaliação do INSS, IF-BrA)
        pts = sum({"sozinho": 3, "adaptacao": 2, "ajuda": 1, "depende": 0}.get(str(d.get(k) or ""), 3) for k in ("pcd_cuidados", "pcd_locomocao", "pcd_trabalho"))
        pcd_g = "grave" if pts <= 3 else "moderada" if pts <= 5 else "leve" if pts <= 8 else None
    laudo = _data(d.get("pcd_laudo"))
    pcd_m = min(tc, max(0, (hoje.year - laudo.year) * 12 + hoje.month - laudo.month)) if pcd_g and laudo else 0
    red = d.get("categoria_reduzida") if d.get("categoria_reduzida") in ("professor", "rural") else None
    red_m = min(int(round(_n(d.get("reduzida_anos")) * 12)), tc) if red else 0
    fator = {25: (1.4, 1.2), 20: (1.75, 1.5), 15: (2.33, 2.0)}[grau][1 if sexo == "f" else 0]
    esp_ec = min(esp_m, tc_ec)  # só o tempo especial até 13/11/2019 pode ser convertido em comum
    bonus = int(round(esp_ec * (fator - 1)))
    continua = not str(d.get("ainda_na_condicao") or "s").lower().startswith("n")
    parados = () if continua else ("esp", "mag", "pcd", "rur")
    orgao = str(d.get("orgao_publico") or "nao")
    rpps_m = int(round(_n(d.get("rpps_anos")) * 12)) if orgao in ("rpps", "ambos") and str(d.get("rpps_trazer") or "") in ("sim", "parte") else 0
    cenarios = [("Regra comum (sem condição especial)", "geral", tc, tc_ec, {})]
    socio_m = int(round(_n(d.get("socio_anos")) * 12)) if str(d.get("socio_sem_inss") or "") == "sim" and str(d.get("socio_remunerado") or "") == "sim" else 0
    if socio_m:
        cenarios.append((f"Pagando o INSS atrasado do tempo de sócio (+{_mtxt(socio_m)}, precisa pagar e provar)", "geral", tc + socio_m, tc_ec + socio_m, {}))
    if rpps_m:
        cenarios.append((f"Com o tempo de servidor trazido do regime próprio (+{_mtxt(rpps_m)}, precisa de CTC)", "geral", tc + rpps_m, tc_ec + rpps_m, {}))
    if esp_m:
        prova = "por enquadramento da função, com a carteira" if esp_m == enq_m else "precisa de PPP"
        if bonus:
            cenarios.append((f"Com o tempo de trabalho com risco contando a mais (+{_mtxt(bonus)}, {prova})", "geral", tc + bonus, tc_ec + bonus, {}))
        cenarios.append((f"Aposentadoria especial: 25 anos de trabalho com risco ({prova})", "especial", tc, tc_ec, {"esp": esp_m, "grau_especial": grau, "parados": parados}))
        if enq_m and esp_m != enq_m:  # parte já garantida pela carteira (enquadramento até 28/04/1995): o resultado principal pode usar sem PPP
            b_enq = int(round(min(enq_m, tc_ec) * (fator - 1)))
            if b_enq:
                cenarios.append((f"Com o tempo especial por enquadramento contando a mais (+{_mtxt(b_enq)}, por enquadramento da função, com a carteira)", "geral", tc + b_enq, tc_ec + b_enq, {}))
    if pcd_m:
        cenarios.append((f"Pessoa com deficiência ({pcd_g})", "pcd", tc, tc_ec, {"pcd": pcd_m, "grau_deficiencia": pcd_g, "parados": parados}))
    if red_m:
        cenarios.append(("Professor(a) da educação básica" if red == "professor" else "Trabalhador(a) rural", red, tc, tc_ec, {"mag": red_m, "parados": parados} if red == "professor" else {"rur": red_m, "parados": parados}))
    sims = []
    for nome_c, cat, t1, t2, ex in cenarios:
        rs = [x for x in _sim.simular(sexo, nasc, t1, t2, hoje, True, int(media * 100), cat, ex)["regras"] if x.get("cumpre_em")]
        if rs:
            sims.append((nome_c, sorted(rs, key=lambda x: (x["cumpre_em"], -(x.get("percentual") or 0))), t1))
    if not sims:
        raise Entrada("Com esses dados não há regra cumprida nos próximos 45 anos; confira o tempo e a data de nascimento.")
    base_c = sims[0]
    # rural paga 1 salário mínimo: só vira a regra usada quando o objetivo é aposentar cedo ou gastar menos
    escolha = [x for x in sims if obj in ("cedo", "custo") or not x[0].startswith("Trabalhador(a) rural")] or sims
    if sem_ppp and not com_algum:  # sem nenhum PPP o tempo especial não foi analisado: o resultado principal fica sem ele
        escolha = [x for x in escolha if "precisa de PPP" not in x[0]] or escolha
    escolha = [x for x in escolha if "precisa de CTC" not in x[0] and "precisa pagar e provar" not in x[0]] or escolha  # o tempo do regime próprio só entra se o cliente decidir trazer
    melhor_c = min(escolha, key=lambda x: (x[1][0]["cumpre_em"], -(x[1][0].get("percentual") or 0)))
    regras, tc_calc = melhor_c[1], melhor_c[2]
    alvo_idade = int(_n(d.get("idade_pretendida")))
    alvo = date(nasc.year + alvo_idade, nasc.month, min(nasc.day, 28)) if alvo_idade else None
    r0 = regras[0]
    data_ap = max(date.fromisoformat(r0["cumpre_em"]), alvo) if alvo else date.fromisoformat(r0["cumpre_em"])
    M = max((data_ap.year - hoje.year) * 12 + data_ap.month - hoje.month, 0)
    anos_ap = (tc_calc + M) // 12
    coef = (r0["percentual"] / 100) if r0.get("percentual") else min(.60 + .02 * max(anos_ap - (15 if sexo == "f" else 20), 0), 1.0)
    coef = min(max(coef, .6), 1.0)

    _meses_txt = _mtxt
    d0 = date.fromisoformat(base_c[1][0]["cumpre_em"])
    infl = {"titulo": "Influência das condições especiais", "itens": []}
    opc = ("precisa de CTC", "precisa pagar e provar")  # cenários que dependem de decisão do cliente: não são "condição especial"
    cond = [x for x in sims if not any(o in x[0] for o in opc)]
    for nome_c, rs, _t in sims:
        dc = date.fromisoformat(rs[0]["cumpre_em"])
        dif = (d0.year - dc.year) * 12 + d0.month - dc.month
        infl["itens"].append({"rotulo": nome_c + (" — a que mais antecipa" if (nome_c, rs, _t) == melhor_c and len(cond) > 1 else ""),
                              "valor": f"{_dt(dc)} ({rs[0]['nome']}) · " + (f"{rs[0]['percentual']}% da média" if rs[0].get("percentual") else "1 salário mínimo") + (f" · {_meses_txt(dif)} antes da regra comum" if dif > 0 else " · sem antecipação" if nome_c != base_c[0] else "")})
    if len(cond) > 1:
        infl["itens"].append({"rotulo": "Premissa", "valor": "considera que você continua na condição especial até a data" if continua else "considera só o tempo já cumprido na condição especial (não continua nela)"})
    if len(cond) == 1:
        infl["itens"].append({"rotulo": "Nenhuma situação que antecipa", "valor": "trabalho com risco à saúde, deficiência, ser professor ou trabalhar no campo podem antecipar a aposentadoria e aumentar o valor; informe se for o seu caso."})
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
    comp_fac = None
    if str(d.get("socio_sem_inss") or "") == "sim" and str(d.get("socio_remunerado") or "") == "nao":
        # sócio que não trabalha na empresa (só cotista, sem pró-labore): pode contribuir como facultativo
        bases = [("Plano simplificado (11% do mínimo)", mn, .11), ("20% sobre o salário mínimo", mn, .20)] + \
                ([("20% sobre a base da meta", base_meta, .20)] if mn + 1 < base_meta < tt - 1 else []) + [("20% sobre o teto", tt, .20)]
        comp_fac = {"titulo": "Sócio que não trabalha na empresa: contribuir como facultativo", "itens": [
            {"rotulo": "Quem pode", "valor": "o sócio que só tem cotas, sem trabalhar nem receber pró-labore, não é obrigado a pagar INSS, mas pode pagar como facultativo e voltar a contar tempo (Lei 8.212/1991, art. 14; Decreto 3.048/1999, art. 11)."}]
            + [{"rotulo": nome, "valor": f"{_brl(round(b * al, 2))} por mês" + (f" · {_brl(round(b * al * M, 2))} até aposentar" if M else "")
                + (" · dá direito só à aposentadoria por idade, de 1 salário mínimo; para usar o tempo em outras regras, complemente 9% depois" if al == .11 else f" · aposentadoria estimada de {_brl(beneficio(b))}")} for nome, b, al in bases]
            + [{"rotulo": "Sem contribuir", "valor": "o tempo para de contar e, depois de 6 meses sem pagar, você perde a proteção do INSS (auxílio por incapacidade e pensão para a família) (Lei 8.213/1991, art. 15, VI)."},
               {"rotulo": "Como pagar", "valor": "guia GPS no Meu INSS ou no site sal.rfb.gov.br, todo mês até o dia 15: código 1406 (20%) ou 1473 (11%), com o seu NIT. Não dá para pagar meses passados como facultativo."}]}
        fac_txt = (f"Como facultativo, contribuir sobre o mínimo custa {_brl(round(mn * .11, 2))} (11%, só aposentadoria por idade) ou {_brl(round(mn * .20, 2))} (20%) por mês; sobre o teto, {_brl(round(tt * .20, 2))}. Veja o quadro 'contribuir como facultativo'.")
    achados = [_a("ok", f"Data provável: {_dt(data_ap)} ({r0['nome'] if not alvo or data_ap == date.fromisoformat(r0['cumpre_em']) else f'idade pretendida de {alvo_idade} anos'}), em {_mtxt(M) if M else '0 meses'}."),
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
    achados += aviso_reforma
    achados.append(_a("alerta", "Contribuir acima do teto não aumenta a aposentadoria. A média usa todos os salários desde 07/1994; o que falta juntar pesa menos quanto mais tempo já existe."))
    extra_rot = []
    if pcd_g and not pcd_m:
        achados.append(_a("alerta", "Você marcou deficiência, mas a data do primeiro laudo está vazia ou no futuro: informe a data para o tempo entrar no cálculo."))
    if red and not red_m:
        achados.append(_a("alerta", "Você marcou categoria com tempo reduzido, mas não informou os anos nela: o tempo não entrou no cálculo."))
    if comp_fac:
        achados.append(_a("ok", fac_txt))
    if orgao in ("rgps", "ambos"):
        achados.append(_a("alerta", "Você trabalhou em prefeitura ou órgão público contribuindo para o INSS: peça ao RH a DTC (Declaração de Tempo de Contribuição) e a DTS (Declaração de Tempo de Serviço). "
                                    "Muitas vezes esse tempo não aparece certo no extrato do INSS (IN PRES/INSS 128/2022, Anexo IV)."))
        extra_rot.append(_p("RH da prefeitura ou órgão", "Peça a DTC e a DTS de cada período, assinadas pelo responsável, e anexe no Meu INSS junto do pedido (IN PRES/INSS 128/2022, Anexo IV)."))
    if orgao in ("rpps", "ambos"):
        trazer = str(d.get("rpps_trazer") or "")
        if trazer in ("sim", "parte"):
            extra_rot.append(_p("Instituto de previdência do servidor", f"Peça a CTC (Certidão de Tempo de Contribuição) {'só dos ' + _mtxt(rpps_m) + ' que vai trazer' if trazer == 'parte' else 'do tempo de servidor'} para averbar no INSS (Lei 8.213/1991, art. 94; Portaria MTP 1.467/2022)."))
            extra_rot.append(_p("Meu INSS", "Com a CTC em mãos, peça 'Averbação de tempo de contribuição' ou anexe no pedido de aposentadoria (Decreto 3.048/1999, art. 130)."))
        else:
            achados.append(_a("ok", "Você tem tempo de servidor no regime próprio e escolheu não trazer agora: ele continua lá para a aposentadoria de servidor. Se quiser trazer depois, é preciso a CTC."))
    if str(d.get("socio_sem_inss") or "") == "sim":
        if socio_m:
            achados.append(_a("alerta", f"Os {_mtxt(socio_m)} como sócio sem INSS só contam se você pagar as contribuições atrasadas e provar que trabalhou e recebia pela empresa (pró-labore ou retirada). "
                                        "Para o sócio, administrador ou não, o INSS não presume o desconto na própria empresa (Lei 8.212/1991, art. 45-A; Lei 10.666/2003, art. 4º)."))
            achados.append(_a("alerta", "Esse tempo conta para a aposentadoria, mas não conta como carência (meses mínimos), porque foi pago em atraso (Lei 8.213/1991, art. 27, II). "
                                        "E gera dívida (passivo) para a empresa: os 20% de INSS dela sobre o pró-labore dos últimos 5 anos, com multa e juros, se ela não estiver no Simples."))
            extra_rot.append(_p("Meu INSS", "Peça 'Cálculo de contribuições em atraso (indenização)' do período de sócio, anexando o contrato social, as alterações e as provas do pró-labore ou das retiradas (IN PRES/INSS 128/2022; Lei 8.212/1991, art. 45-A)."))
            extra_rot.append(_p("Aqui no app", "Abra 'Guia de contribuição em atraso', escolha 'Sócio com pró-labore' e inclua cada mês: sai o valor mês a mês com multa e juros e a guia pronta para pagar (Lei 8.212/1991, art. 35)."))
            extra_rot.append(_p("Contabilidade", "Peça ao contador o cálculo do passivo da empresa sobre o pró-labore não declarado (20% patronal dos últimos 5 anos, com multa e juros) e a regularização na DCTFWeb (Lei 8.212/1991, art. 22, III; CTN, art. 173)."))
        else:
            achados.append(_a("ok", "Sócio que não trabalhava na empresa nem recebia pró-labore não tinha obrigação de pagar INSS: esse tempo não conta e não dá para pagar atrasado. Daqui em diante, pode contribuir como facultativo (Lei 8.212/1991, art. 12, V, f)."))
    diverg = [v for v in d.get("linhas") or [] if str(v.get("divergencia") or "").strip()]
    if diverg:
        achados.insert(0, _a("alerta", f"Carteira e CNIS não batem em {len(diverg)} trabalho{'s' if len(diverg) > 1 else ''}. O cálculo usou o dado mais vantajoso para você ("
                             + "; ".join(f"{v.get('empresa') or 'vínculo'}: {str(v['divergencia'])[:160]}" for v in diverg[:5])
                             + "). Esse resultado só vale se o INSS aceitar a correção: comprove com a carteira, holerites ou termo de rescisão antes de pedir a aposentadoria."))
        extra_rot.append(_p("Meu INSS", "Peça 'Atualização de vínculos e remunerações' para cada trabalho com datas diferentes, anexando a carteira, holerites, termo de rescisão ou declaração da empresa (Decreto 3.048/1999, art. 19; IN PRES/INSS 128/2022)."))
    fora = [v for v in d.get("linhas") or [] if str(v.get("no_cnis") or "") == "nao"]
    for v in (fora + [x for x in diverg if x not in fora])[:10]:  # pedido de acerto pronto, um por trabalho, para colar no Meu INSS
        acao = "a inclusão do vínculo" if v in fora else "a correção das datas do vínculo"
        extra_rot.append(_p("Pedido pronto", f"Copie no Meu INSS > 'Atualização de vínculos e remunerações': \"Solicito {acao} com a empresa {v.get('empresa') or '(nome da empresa)'}"
                             + (f", função {v.get('funcao')}" if v.get("funcao") else "") + f", de {v.get('inicio') or '__/__/____'} a {v.get('fim') or 'atual'}, conforme a carteira de trabalho"
                             + " e os documentos anexos (holerites, termo de rescisão ou declaração da empresa), com o cômputo do tempo e das remunerações no CNIS (Decreto 3.048/1999, art. 19).\""))
    if fora:
        achados.insert(0, _a("alerta", f"{len(fora)} vínculo{'s' if len(fora) > 1 else ''} da carteira não aparece{'m' if len(fora) > 1 else ''} no CNIS (" + "; ".join(str(v.get("empresa") or "vínculo") for v in fora[:5])
                             + "): a empresa pode ter registrado sem recolher. Confirme e peça o acerto no Meu INSS com a carteira e os holerites; até lá o tempo pode não contar."))
        extra_rot.append(_p("Meu INSS", "Peça 'Atualização de vínculos e remunerações' para cada vínculo fora do CNIS, anexando carteira, holerites ou termo de rescisão (Decreto 3.048/1999, art. 19)."))
    if enq_m:
        achados.insert(0, _a("ok", f"Tempo especial por enquadramento: {_mtxt(enq_m)} já usado no cálculo, pela função anotada até 28/04/1995 ("
                             + "; ".join(f"{v.get('empresa') or 'vínculo'} — {v.get('funcao')}" for v in vinc_esp if v["enq_m"])[:400]
                             + "). Para esse período basta a carteira de trabalho; não precisa do PPP (Decretos 53.831/1964 e 83.080/1979; Lei 9.032/1995)."))
    if sem_ppp:
        achados.insert(0, _a("alerta", f"Envie o PPP de {len(sem_ppp)} emprego{'s' if len(sem_ppp) > 1 else ''} com possível trabalho com risco depois de 28/04/1995 ("
                             + "; ".join(f"{v.get('empresa') or 'vínculo'}" for v in sem_ppp[:5]) + "). Anexe acima: o app lê o PPP sozinho e refaz a conta do tempo especial."))
    if vinc_esp:
        achados.append(_a("alerta", f"Pela função anotada na carteira, {len(vinc_esp)} emprego{'s' if len(vinc_esp) > 1 else ''} pode{'m' if len(vinc_esp) > 1 else ''} ter sido de trabalho com risco à saúde ({_meses_txt(esp_m)}). Esse tempo pode contar a mais para a aposentadoria (é o chamado tempo especial), mas a empresa precisa confirmar os riscos num formulário chamado PPP: "
                          + "; ".join(f"{v.get('empresa') or 'vínculo'} ({_dt(v['ini'])} a {_dt(v['fim'])}{', ' + v['funcao'] if v.get('funcao') else ''})" for v in vinc_esp[:6]) + "."))
        if any(v["ini"] < date(1995, 4, 29) for v in vinc_esp):
            achados.append(_a("ok", "Até 28/04/1995, algumas profissões contam a mais só pelo que está escrito na carteira, mesmo sem o formulário PPP (Decretos 53.831/1964 e 83.080/1979)."))
        extra_rot.append(_p("Aqui no app", "Peça à empresa o formulário PPP de cada emprego marcado (ou baixe no Meu INSS) e envie na Análise do PPP: o app confere se o risco e a medição estão certos para o tempo contar a mais (Lei 8.213/1991, art. 58)."))
    if sem_ppp:
        achados.insert(0, _a("alerta", f"Atenção: o tempo de trabalho com risco à saúde não foi conferido, porque o formulário PPP não foi enviado ({len(sem_ppp)} emprego{'s' if len(sem_ppp) > 1 else ''}). " + ("O resultado principal conta a mais só os empregos com PPP; a conta dos demais" if com_algum else "O resultado principal já conta o tempo por enquadramento (até 28/04/1995); a conta com o restante do tempo a mais" if enq_m else "O resultado principal usa só o tempo normal; a conta com esse tempo a mais") + f" aparece na comparação e só vale se a empresa entregar o PPP."))
    if str(d.get("simples") or "") == "nao_sei":
        achados.append(_a("alerta", "Você não sabe se a empresa está no Simples: o custo foi calculado como fora dele (com os 20% da empresa). Confira no DAS ou com o contador; no Simples o custo costuma ser menor."))
    if esp_m and bonus:
        achados.append(_a("ok", f"O trabalho com risco à saúde até 13/11/2019 conta a mais: soma {_meses_txt(bonus)} ao seu tempo (multiplicado por {str(fator).replace('.', ',')}). Depois da Reforma da Previdência, esse acréscimo acabou."))
    if d.get("pcd") == "nao_sei" and not pcd_g:
        achados.append(_a("alerta", "Você marcou deficiência sem saber o grau, mas não respondeu as 3 perguntas: a deficiência não entrou no cálculo."))
    if pcd_m and d.get("pcd") == "nao_sei":
        achados.append(_a("alerta", f"Grau estimado pelas suas respostas: {pcd_g}. O grau oficial é dado pela avaliação médica e social do INSS (IF-BrA): leve, moderada ou grave conforme a pontuação das atividades do dia a dia."))
    if pcd_m:
        achados.append(_a("alerta", f"Tempo como pessoa com deficiência contado desde o primeiro laudo ({_dt(laudo)}): {_meses_txt(pcd_m)}. O grau ({pcd_g}) é confirmado na avaliação médica e social do INSS (LC 142/2013)."))
        extra_rot.append(_p("Laudos", "Junte o primeiro laudo e os seguintes, com CID e data: eles provam desde quando existe a deficiência (LC 142/2013, art. 4º)."))
    if red == "professor" and red_m:
        achados.append(_a("alerta", f"Magistério informado ({_meses_txt(red_m)}): só conta o tempo em sala de aula, direção ou coordenação na educação infantil, no ensino fundamental ou médio."))
        extra_rot.append(_p("Escola", "Peça a declaração do tempo de magistério com o cargo e o nível de ensino de cada período (CF, art. 201, § 8º)."))
    elif red == "rural" and red_m:
        achados.append(_a("alerta", f"Atividade rural informada ({_meses_txt(red_m)}): a aposentadoria rural é de 1 salário mínimo e o tempo precisa de documentos do período (notas, ITR, sindicato)."))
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
    comp_esp = None
    if vinc_esp:
        com = min([x for x in sims if "precisa de PPP" in x[0]] or [base_c], key=lambda x: x[1][0]["cumpre_em"])
        comp_esp = {"titulo": "Com e sem o tempo de trabalho com risco", "itens": []}
        n_com = len(vinc_esp) - len(sem_ppp)
        docs_com = (f"usa o PPP de {n_com} emprego{'s' if n_com > 1 else ''}; {len(sem_ppp)} sem PPP não conferido{'s' if len(sem_ppp) > 1 else ''}" if com_algum and sem_ppp
                    else f"precisa do formulário PPP de {len(vinc_esp)} emprego{'s' if len(vinc_esp) > 1 else ''}")
        for rot_c, (nm, rs, _t), docs in (("Só o tempo normal", base_c, "não precisa de documento a mais"), ("Com o tempo de risco contando a mais" + (" (empregos com PPP)" if com_algum and sem_ppp else ""), com, docs_com)):
            pc = (rs[0].get("percentual") or coef * 100) / 100
            comp_esp["itens"].append({"rotulo": rot_c, "valor": f"aposenta em {_dt(date.fromisoformat(rs[0]['cumpre_em']))} ({rs[0]['nome']}) · {pc * 100:.0f}% da média · {docs}"
                                      + (" · ainda não conferido (falta o PPP)" if rot_c.startswith("Com") and sem_ppp and not com_algum else "")})
    comp_socio = None
    sim_socio = next((x for x in sims if "precisa pagar e provar" in x[0]), None)
    if sim_socio:
        d_sem, d_com = date.fromisoformat(base_c[1][0]["cumpre_em"]), date.fromisoformat(sim_socio[1][0]["cumpre_em"])
        ganho_s = max(0, (d_sem.year - d_com.year) * 12 + d_sem.month - d_com.month)
        indeniz = round(media * .20 * socio_m * 1.6, 2)  # art. 45-A: 20% da média dos maiores salários, com juros (até 50%) e multa de 10%
        comp_socio = {"titulo": "Tempo de sócio sem INSS: vale pagar o atrasado?", "itens": [
            {"rotulo": "Sem pagar", "valor": f"aposenta em {_dt(d_sem)} ({base_c[1][0]['nome']})"},
            {"rotulo": f"Pagando {_mtxt(socio_m)} em atraso", "valor": f"aposenta em {_dt(d_com)} ({sim_socio[1][0]['nome']})" + (f" · antecipa {_mtxt(ganho_s)}" if ganho_s else " · não antecipa")},
            {"rotulo": "Custo estimado para você", "valor": f"cerca de {_brl(indeniz)} (20% da sua média por mês, com multa e juros); o valor exato sai no cálculo do Meu INSS"},
            {"rotulo": "Dívida da empresa (passivo)", "valor": "a empresa fica devendo os 20% dela sobre o pró-labore dos últimos 5 anos, com multa e juros (fora do Simples); acerte com o contador antes de pedir"},
            {"rotulo": "Sugestão", "valor": "vale a pena pagar só os meses que antecipam a regra." if ganho_s else "não compensa pagar: a data da aposentadoria não muda."}]}
    comp_rpps = None
    sim_rpps = next((x for x in sims if "precisa de CTC" in x[0]), None)
    if sim_rpps:
        d_sem, d_com = date.fromisoformat(base_c[1][0]["cumpre_em"]), date.fromisoformat(sim_rpps[1][0]["cumpre_em"])
        ganho_m = max(0, (d_sem.year - d_com.year) * 12 + d_sem.month - d_com.month)
        comp_rpps = {"titulo": "Trazer o tempo do regime próprio vale a pena?", "itens": [
            {"rotulo": "Sem trazer", "valor": f"aposenta em {_dt(d_sem)} ({base_c[1][0]['nome']})"},
            {"rotulo": f"Trazendo {_mtxt(rpps_m)} com a CTC", "valor": f"aposenta em {_dt(d_com)} ({sim_rpps[1][0]['nome']})"},
            {"rotulo": "Sugestão", "valor": (f"vale a pena: antecipa {_mtxt(ganho_m)}. Traga só o tempo que falta para a regra; o resto fica no regime próprio." if ganho_m else
                                             "não antecipa a aposentadoria no INSS: talvez seja melhor deixar o tempo no regime próprio.")},
            {"rotulo": "Cuidado", "valor": "o tempo trazido sai do regime próprio e muda a contagem para a aposentadoria de servidor; um mesmo período não conta nos dois lugares (Lei 8.213/1991, art. 96)."}]}
        if ganho_m:
            achados.append(_a("ok", f"Trazer {_mtxt(rpps_m)} do regime próprio com a CTC antecipa a aposentadoria no INSS em {_mtxt(ganho_m)}. Lembre: esse tempo deixa de contar como servidor."))
    resumo_exec = {"titulo": "Resumo executivo", "itens": [
        {"rotulo": "Hoje", "valor": f"{anos:.0f} anos de contribuição, média de {_brl(media)}, contribuindo como {FORMAS[forma].split(' (')[0].lower()}."},
        {"rotulo": "Regra usada", "valor": f"{melhor_c[0]}: {r0['nome']}" + (" (a condição que mais antecipa)" if melhor_c is not base_c else "")},
        {"rotulo": "Objetivo", "valor": {"meta": f"receber {_brl(desejado)} por mês", "maior": "o maior valor possível (contribuir sobre o teto)", "cedo": "aposentar o quanto antes", "custo": "gastar o mínimo com o INSS"}.get(obj, f"receber {_brl(desejado)} por mês")},
        {"rotulo": "Recomendação", "valor": (f"contribuir sobre {_brl(base_meta)} como {FORMAS[melhor[0]].split(' (')[0].lower()} até {_dt(data_ap)}" if M and alcanca else
                                            "pedir a aposentadoria já, na regra indicada" if not M else "contribuir sobre o teto e complementar com previdência privada")},
        {"rotulo": "Investimento total", "valor": f"{_brl(cm_meta * M)} até aposentar, pagos mês a mês ({_brl(cm_meta)} por mês, no vencimento); o benefício devolve esse valor em cerca de {f'{cm_meta * M / ben_meta / 12:.1f}'.replace('.', ',')} anos" if M and ben_meta else "sem custo adicional"}]}
    protecao = {"titulo": "Proteção enquanto contribui", "itens": [
        {"rotulo": "Incapacidade", "valor": "contribuindo em dia, o empresário mantém direito a auxílio por incapacidade e aposentadoria por invalidez (carência de 12 meses)."},
        {"rotulo": "Família", "valor": "a pensão por morte para os dependentes depende da qualidade de segurado: não deixe passar mais de 12 meses sem contribuir."},
        {"rotulo": "Distribuição de lucros", "valor": "lucro distribuído não paga INSS, mas também não conta para a aposentadoria; só o pró-labore entra na média (Lei 8.212/1991, art. 28)."},
        {"rotulo": "IR sobre lucros (desde 2026)", "valor": "acima de R$ 50 mil por mês da mesma empresa, a empresa retém 10% de IR sobre todo o valor pago no mês; e renda anual acima de R$ 600 mil paga imposto mínimo de até 10% na declaração (Lei 15.270/2025). Compare pró-labore e lucro com o seu contador."}]}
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
    pag["itens"].append({"rotulo": "Mês a mês, no vencimento", "valor": ("a contribuição é paga todo mês, até o dia 15 do mês seguinte (ou na folha do pró-labore)." if per == "mensal" else f"no {per} sobre o salário mínimo, cada guia vence no dia 15 do mês seguinte ao fim do período; nos demais casos, todo mês até o dia 15.") + " O valor do investimento não pode ser pago de uma vez: pago atrasado tem multa e juros e, depois da perda da qualidade de segurado, não conta para a carência (Lei 8.213/1991, art. 27, II)."})
    pag["itens"].append({"rotulo": "Como emitir a guia", "valor": "Autônomo ou facultativo: no site do SAL da Receita (sal.rfb.gov.br) ou no Meu INSS > 'Emitir guia de pagamento', informe o NIT, o código (contribuinte individual: 1007 = 20%, 1163 = 11% no mínimo; facultativo: 1406 = 20%, 1473 = 11%), a competência e o valor da base; pague no banco ou pelo Pix do código de barras. Sócio com pró-labore: a empresa desconta 11% e paga pela DCTFWeb (DARF) até o dia 20."})
    if per != "mensal":
        pag["itens"].append({"rotulo": "Atenção", "valor": f"o pagamento {per} na guia só vale para quem contribui sobre o salário mínimo (contribuinte individual ou facultativo); acima do mínimo, a guia é mensal. Mesmo no trimestral, cada competência tem o seu código e vencimento."})
    cron = {"titulo": "Cronograma", "itens": [{"rotulo": "Agora", "valor": "ajustar o pró-labore ou a guia para a base indicada"},
                                             {"rotulo": "Todo ano (janeiro)", "valor": "refazer o planejamento com o novo teto e o CNIS atualizado"},
                                             {"rotulo": _dt(date(max(data_ap.year - 1, hoje.year), data_ap.month, 1)), "valor": "conferir o CNIS e corrigir pendências antes do pedido"},
                                             {"rotulo": _dt(data_ap), "valor": "pedir a aposentadoria no Meu INSS"}]}
    return _res("Planejamento previdenciário do empresário" + (f" — {d['cliente']}" if d.get("cliente") else ""),
                [("Aposenta em", _dt(data_ap)), ("Faltam", _mtxt(M) if M else "já pode pedir"), ("Percentual do benefício", f"{coef * 100:.0f}%"),
                 ("Base mensal para a meta", "já cumpre a regra" if not M else (_brl(base_meta) + (" (como sócio)" if mei else "")) if alcanca else "acima do teto"),
                 ("Custo mensal" + (" (como sócio)" if mei else ""), _brl(cm_meta) if M else "sem custo: já pode pedir"), ("Custo até aposentar", _brl(cm_meta * M)),
                 ("Benefício estimado" + (" contribuindo para a meta" if mei else ""), _brl(ben_meta))] +
                ([("Benefício como MEI", _brl(mn)), ("Custo como MEI até aposentar", _brl(cm_mei * M))] if mei else []) + [("Média atual", _brl(media))],
                achados, [_p("Meu INSS", "Baixe o CNIS com remunerações para confirmar o tempo e a média usados aqui (Decreto 3.048/1999, art. 19).")] + extra_rot + [
                          _p("Contabilidade", "Ajuste o pró-labore (ou o salário de contribuição do autônomo) para a base indicada; no pró-labore, a empresa retém 11% e recolhe pela DCTFWeb (Lei 8.212/1991, art. 21 e Lei 10.666/2003, art. 4º)."),
                          _p("Autônomo", "Sem pró-labore: emita a guia todo mês no SAL da Receita (sal.rfb.gov.br) ou no Meu INSS > 'Emitir guia de pagamento': NIT, código 1007 (20%), competência e valor; pague até o dia 15 do mês seguinte. Não pague vários meses de uma vez (Lei 8.212/1991, arts. 21 e 30, II)."),
                          _p("Revisão anual", "Refaça o planejamento todo ano, com a portaria nova e o CNIS atualizado (Portaria Interministerial MPS/MF 13/2026)."),
                          _p("Antes de pedir", "Perto da data, simule de novo e peça a aposentadoria no Meu INSS na data em que a regra for cumprida (EC 103/2019, arts. 15 a 20).")],
                {"colunas": ["Cenário", "Forma", "Base", "Custo mensal", "Custo até aposentar", "Benefício estimado", "Retorno do custo"], "linhas": linhas},
                aviso="Estimativa com a regra de transição mais próxima, valores de hoje (sem correção nem reajuste) e coeficiente da EC 103/2019."
                + (" O tempo de trabalho com risco não foi conferido sem o formulário PPP: a conta com ele só vale se a empresa confirmar." if sem_ppp else ""),
                blocos=[resumo_exec, infl] + ([comp_esp] if comp_esp else []) + ([comp_rpps] if comp_rpps else []) + ([comp_socio] if comp_socio else []) + ([comp_fac] if comp_fac else []) + [pag, reg, adia, protecao, cron])


_FUN["planejamento"] = planejamento
MOTOR_DE["planejamento-empresario"] = "planejamento"
ESQUEMAS["planejamento"] = {"intro": "Seus dados de hoje, o objetivo e o valor que deseja receber: o simulador mostra quando, quanto custa e por quanto contribuir.",
                            "campos": [{"id": "cliente", "rotulo": "Nome do empresário (para a proposta)", "tipo": "texto"},
                                       {"id": "objetivo", "rotulo": "Objetivo", "tipo": "opcao", "opcoes": [{"v": "meta", "r": "Alcançar um valor (digito quanto quero receber)"}, {"v": "maior", "r": "Maior valor possível"}, {"v": "custo", "r": "Menor custo"}, {"v": "cedo", "r": "Aposentar o quanto antes"}]},
                                       {"id": "periodicidade_pag", "rotulo": "Como prefere pagar", "tipo": "opcao", "opcoes": [{"v": "mensal", "r": "Mensal"}, {"v": "trimestral", "r": "Trimestral"}, {"v": "semestral", "r": "Semestral"}]},
                                       {"id": "orcamento", "rotulo": "Até quanto quer investir por mês (opcional)", "tipo": "moeda"},
                                       {"id": "sexo", "rotulo": "Sexo", "tipo": "opcao", "opcoes": [{"v": "m", "r": "Masculino"}, {"v": "f", "r": "Feminino"}]},
                                       {"id": "nascimento", "rotulo": "Nascimento", "tipo": "data"},
                                       {"id": "tempo_anos", "rotulo": "Tempo de contribuição hoje (anos)", "tipo": "numero"}, {"id": "tempo_meses", "rotulo": "Meses além dos anos (1 a 12)", "tipo": "numero"},
                                       {"id": "tempo_2019_anos", "rotulo": "Tempo de contribuição em 13/11/2019, data da Reforma (anos, opcional: está no extrato do INSS)", "tipo": "numero"},
                                       {"id": "media_atual", "rotulo": "Média dos salários (está no extrato do Meu INSS, o CNIS)", "tipo": "moeda"},
                                       {"se": {"objetivo": ["meta"]}, "id": "valor_desejado", "rotulo": "Aposentadoria que deseja por mês (no objetivo de alcançar um valor; até o teto)", "tipo": "moeda"},
                                       {"id": "forma", "rotulo": "Como contribui hoje", "tipo": "opcao", "opcoes": [{"v": k, "r": v} for k, v in FORMAS.items()]},
                                       {"se": {"forma": ["pro_labore", "autonomo"]}, "id": "contribuicao_atual", "rotulo": "Pró-labore ou salário de contribuição atual", "tipo": "moeda"},
                                       {"se": {"forma": ["pro_labore"]}, "id": "simples", "rotulo": "A empresa paga o imposto pelo Simples Nacional (guia DAS)?", "tipo": "opcao", "opcoes": [
                                           {"v": "sim", "r": "Sim (comércio, indústria ou serviço como TI, saúde, consultoria, manutenção)"},
                                           {"v": "anexo4", "r": "Sim, e a atividade é construção, limpeza, vigilância ou advocacia"},
                                           {"v": "nao", "r": "Não (Lucro Presumido ou Real)"}, {"v": "nao_sei", "r": "Não sei (veja na guia DAS ou pergunte ao contador)"}]},
                                       {"id": "idade_pretendida", "rotulo": "Idade em que pretende se aposentar (opcional)", "tipo": "numero"},
                                       {"id": "pcd", "rotulo": "É pessoa com deficiência? (o INSS define o grau na avaliação médica e social)", "tipo": "opcao", "opcoes": [{"v": "nao", "r": "Não"},
                                           {"v": "leve", "r": "Leve: faz quase tudo sozinho, com pequenas adaptações (ex.: perda parcial de visão ou audição, amputação de dedos)"},
                                           {"v": "moderada", "r": "Moderada: precisa de adaptação ou ajuda em parte das tarefas (ex.: usa muleta ou prótese, baixa visão importante)"},
                                           {"v": "grave", "r": "Grave: depende de outra pessoa ou de equipamento na maior parte do dia (ex.: cadeira de rodas, cegueira total)"},
                                           {"v": "nao_sei", "r": "Tenho deficiência, mas não sei o grau: responda as 3 perguntas abaixo"}]},
                                       *[{"se": {"pcd": ["nao_sei"]}, "id": k, "rotulo": r, "tipo": "opcao", "opcoes": [{"v": "sozinho", "r": "Faço sozinho"}, {"v": "adaptacao", "r": "Faço com adaptação ou aparelho"},
                                                                                           {"v": "ajuda", "r": "Preciso de ajuda às vezes"}, {"v": "depende", "r": "Dependo de outra pessoa"}]}
                                         for k, r in (("pcd_cuidados", "Se não sabe o grau: cuidar de si (banho, vestir, comer)"), ("pcd_locomocao", "Se não sabe o grau: sair de casa e se locomover"),
                                                      ("pcd_trabalho", "Se não sabe o grau: trabalhar e se comunicar"))],
                                       {"se": {"pcd": ["leve", "moderada", "grave", "nao_sei"]}, "id": "pcd_laudo", "rotulo": "Data do primeiro laudo da deficiência", "tipo": "data"},
                                       {"id": "categoria_reduzida", "rotulo": "Categoria com tempo reduzido?", "tipo": "opcao", "opcoes": [{"v": "nao", "r": "Não"}, {"v": "professor", "r": "Professor(a) da educação infantil, fundamental ou médio"}, {"v": "rural", "r": "Trabalhador(a) rural"}]},
                                       {"se": {"categoria_reduzida": ["professor", "rural"]}, "id": "reduzida_anos", "rotulo": "Anos nessa categoria (magistério ou rural)", "tipo": "numero"},
                                       {"id": "socio_sem_inss", "rotulo": "Já foi sócio de empresa sem pagar INSS?", "tipo": "opcao", "opcoes": [{"v": "nao", "r": "Não"}, {"v": "sim", "r": "Sim"}]},
                                       {"se": {"socio_sem_inss": ["sim"]}, "id": "socio_remunerado", "rotulo": "Nesse tempo recebia pró-labore ou retirada pelo trabalho?", "tipo": "opcao", "opcoes": [{"v": "sim", "r": "Sim, recebia"}, {"v": "nao", "r": "Não, só era sócio (sem trabalhar ou sem receber)"}]},
                                       {"se": {"socio_remunerado": ["sim"]}, "id": "socio_anos", "rotulo": "Quantos anos trabalhou como sócio sem INSS", "tipo": "numero"},
                                       {"id": "orgao_publico", "rotulo": "Já trabalhou em prefeitura, estado ou outro órgão público?", "tipo": "opcao", "opcoes": [
                                           {"v": "nao", "r": "Não"}, {"v": "rgps", "r": "Sim, contratado, comissionado ou temporário (descontava INSS)"},
                                           {"v": "rpps", "r": "Sim, servidor concursado com previdência própria"}, {"v": "ambos", "r": "Sim, dos dois jeitos"}]},
                                       {"se": {"orgao_publico": ["rpps", "ambos"]}, "id": "rpps_trazer", "rotulo": "Quer trazer tempo de servidor para a aposentadoria no INSS?", "tipo": "opcao", "opcoes": [
                                           {"v": "sim", "r": "Sim, todo o tempo"}, {"v": "parte", "r": "Só uma parte (o que falta para a regra)"}, {"v": "nao", "r": "Não, vou deixar no regime próprio"}]},
                                       {"se": {"rpps_trazer": ["sim", "parte"]}, "id": "rpps_anos", "rotulo": "Quantos anos de servidor quer trazer", "tipo": "numero"},
                                       {"id": "ainda_na_condicao", "rotulo": "Ainda trabalha nessa situação (com risco à saúde, com a deficiência, como professor ou no campo)?", "tipo": "opcao", "opcoes": [{"v": "s", "r": "Sim, continuo"}, {"v": "n", "r": "Não, só o tempo que já tenho"}]}],
                            "tabela": [{"id": "empresa", "rotulo": "Empresa", "tipo": "texto"}, {"id": "inicio", "rotulo": "Início", "tipo": "data"}, {"id": "fim", "rotulo": "Fim (vazio se atual)", "tipo": "data"},
                                       {"id": "funcao", "rotulo": "Função na carteira", "tipo": "texto"},
                                       {"id": "especial", "rotulo": "Trabalho com risco à saúde? (barulho, química, eletricidade, hospital...)", "tipo": "opcao", "opcoes": [{"v": "sim", "r": "Sim, pode contar a mais"}, {"v": "nao", "r": "Não"}]},
                                       {"id": "no_cnis", "rotulo": "Aparece no extrato do INSS (CNIS)?", "tipo": "opcao", "opcoes": [{"v": "sim", "r": "Sim"}, {"v": "nao", "r": "Não (só na carteira)"}]},
                                       {"se": {"especial": ["sim"]}, "id": "ppp", "rotulo": "Formulário da empresa sobre os riscos (PPP)", "tipo": "opcao", "opcoes": [{"v": "enviar", "r": "Vou enviar o PPP"}, {"v": "sem", "r": "Seguir sem ele por enquanto"}]}],
                            "tabela_titulo": "Seus empregos", "tabela_ajuda": "O app preenche lendo o extrato do INSS e a carteira de trabalho, e marca os empregos que podem ter risco à saúde pela função. Esse tempo pode contar a mais, mas a empresa precisa confirmar num formulário chamado PPP. Em cada emprego marcado, diga se vai enviar o PPP ou seguir sem ele.",
                            "instrucao": ("Em 'linhas', liste cada vínculo do CNIS e da carteira (empresa, início, fim, função). Marque especial = sim quando a função ou a atividade costuma ter agente nocivo "
                                          "(ex.: soldador, eletricista, frentista, vigilante armado, enfermeiro, técnico de radiologia, motorista de caminhão ou ônibus até 1995, metalúrgico, mineiro, "
                                          "trabalho com ruído, químicos ou agentes biológicos) ou quando o CNIS traz indicador de atividade especial; senão, especial = nao. Marque no_cnis = nao quando o vínculo está na carteira mas não aparece no CNIS. Deixe ppp vazio."),
                            "docs": ["cnis", "ctps", "ppp", "dtc", "ctc"]}
for _f in ESQUEMAS["planejamento"]["campos"] + ESQUEMAS["planejamento"]["tabela"]:
    ROTULOS.setdefault(_f["id"], re.sub(r"\s*\(.*\)$", "", _f["rotulo"]))

# ---------------------------------------------------------------- base normativa de cada serviço (mostrada no resultado e na tela da equipe)
# normas do INSS usadas pelo sistema (dez/2026); a IN 128/2022 é a base geral e as Portarias DIRBEN 990 a 999/2022 são os "Livros" que a detalham
IN128 = "IN PRES/INSS 128/2022 (alterada pelas IN 170/2024, 188/2025 e 203/2026)"
NORMAS_INSS = {
    "IN PRES/INSS 128/2022": "Regras gerais de direito previdenciário: do CNIS à concessão, manutenção e revisão (substituiu a IN 77/2015).",
    "IN PRES/INSS 170/2024 e 188/2025": "Ajustes na IN 128: tempo de contribuição, atividade abaixo da idade legal, carência do salário-maternidade (ADI 2.110) e CTC.",
    "IN PRES/INSS 203/2026": "Ajuste na IN 128: limites para novo requerimento em situações específicas do processo administrativo.",
    "Portaria DIRBEN/INSS 990/2022 (Livro I)": "Cadastro, administração e retificação de informações do segurado no CNIS.",
    "Portaria DIRBEN/INSS 991/2022 (Livro II)": "Reconhecimento de direitos e concessão de benefícios do RGPS.",
    "Portaria DIRBEN/INSS 992/2022 (Livro III)": "Manutenção de benefícios: pagamento, prova de vida e bloqueios.",
    "Portaria DIRBEN/INSS 993/2022 (Livro IV)": "Processo administrativo previdenciário: procuração, exigências e prazos.",
    "Portaria DIRBEN/INSS 994/2022 (Livro V)": "Acumulação de benefícios.",
    "Portaria DIRBEN/INSS 995/2022 (Livro VI)": "Acordos internacionais de previdência.",
    "Portaria DIRBEN/INSS 996/2022 (Livro VII)": "Recursos administrativos ao CRPS.",
    "Portaria DIRBEN/INSS 997/2022 (Livro VIII)": "Revisão de benefícios.",
    "Portaria DIRBEN/INSS 998/2022 (Livro IX)": "Compensação previdenciária (COMPREV).",
    "Portaria DIRBEN/INSS 999/2022 (Livro X)": "Reabilitação profissional.",
    "IN PRES/INSS 138/2022": "Empréstimo e crédito consignado em benefícios (atualizada pelas IN 181, 190 e 191).",
    "IN INSS 74/2014": "Apuração e cobrança de valores devidos ao INSS (benefício pago indevidamente).",
}
USA_TABELA = {"retencao", "restituicao_teto", "guia_atraso", "carta", "planejamento"}
BASE_LEGAL = {
    "folha_esocial": ["Lei 8.212/1991, arts. 22, 28 e 32", "Decreto 3.048/1999, art. 225", "IN RFB 2.005/2021 (DCTFWeb)", "Leiautes do eSocial S-1200 e S-1299"],
    "retencao": ["Lei 8.212/1991, arts. 20, 28 e 33, § 5º", "EC 103/2019, art. 28 (alíquotas progressivas)", "Decreto 3.048/1999, art. 216, § 26 (múltiplos vínculos)"],
    "desoneracao": ["Lei 12.546/2011, arts. 7º a 9º", "Lei 14.973/2024 (reoneração gradual 2025–2028)", "IN RFB 2.053/2021", "LC 214/2025 (CBS e IBS)"],
    "compensacao": ["Lei 8.212/1991, art. 89", "CTN, arts. 165 e 168", "Lei 9.430/1996, art. 74", "IN RFB 2.055/2021"],
    "passivo": ["Lei 8.212/1991, art. 22, II", "Lei 8.213/1991, art. 57, §§ 6º e 7º", "Lei 9.430/1996, art. 44 (multa de ofício)", "CTN, art. 173 (decadência)"],
    "envelhecimento": ["EC 103/2019, arts. 15 a 20 (regras de transição)", "Lei 8.213/1991, art. 48", IN128, "Portaria DIRBEN/INSS 991/2022 (Livro II)"],
    "exposicao": ["Lei 8.213/1991, arts. 57 e 58", "Decreto 3.048/1999, Anexo IV", "NR-15 e NR-1 (PGR)", "STF, Tema 555 (ARE 664.335)", IN128 + " (atividade especial, PPP e LTCAT)"],
    "auto": ["Decreto 70.235/1972, arts. 15 a 17", "Lei 8.218/1991, art. 6º (redução da multa)", "CTN, arts. 150, § 4º, e 173, I", "STJ, Tema 478"],
    "carta": ["EC 103/2019, art. 26 (cálculo do benefício)", "Lei 8.213/1991, arts. 29, 33 e 103", "Decreto 3.048/1999, art. 32", IN128, "Portaria DIRBEN/INSS 997/2022 (Livro VIII, revisão)"],
    "pagamento": ["Lei 8.213/1991, arts. 41-A e 103, parágrafo único", "Decreto 3.048/1999, art. 166", "Portaria DIRBEN/INSS 992/2022 (Livro III, pagamento e bloqueios)", "IN PRES/INSS 138/2022 (consignado)", "IN INSS 74/2014 (cobrança de valores)"],
    "pagamento_requerimento": ["Lei 8.213/1991, arts. 41-A e 103, parágrafo único", "Lei 9.784/1999, art. 49 (prazo de decisão)", "Portaria DIRBEN/INSS 992/2022 (Livro III)", "Portaria DIRBEN/INSS 993/2022 (Livro IV, prazos e exigências)"],
    "bpc": ["Lei 8.742/1993, arts. 20 a 21-A", "Decreto 6.214/2007", "Lei 14.176/2021", IN128, "Portaria DIRBEN/INSS 991/2022 (Livro II)", "Portaria DIRBEN/INSS 994/2022 (Livro V, acumulação)"],
    "auxilio_acidente": ["Lei 8.213/1991, arts. 18, §1º, 26, I, 86 e 103", "Decreto 3.048/1999, art. 104", IN128, "Portaria DIRBEN/INSS 991/2022 (Livro II)", "Portaria DIRBEN/INSS 994/2022 (Livro V, acumulação)", "Portaria DIRBEN/INSS 999/2022 (Livro X, reabilitação)"],
    "requerimento_beneficio": ["Lei 8.213/1991, arts. 42 a 80", "Decreto 3.048/1999, art. 176", "Portaria DIRBEN/INSS 991/2022", "EC 103/2019, arts. 15 a 21 e 26", "Decreto 3.048/1999, art. 68 e Anexo IV (especial)", "LC 142/2013 (pessoa com deficiência)", IN128, "Portaria DIRBEN/INSS 993/2022 (Livro IV, processo administrativo)"],
    "isencao_ir": ["Lei 7.713/1988, art. 6º, XIV e XXI", "Lei 9.250/1995, art. 30", "Decreto 9.580/2018 (RIR), art. 35, II, b", "STJ, Súmulas 598 e 627; Tema 1.037", "STF, ADI 6.025"],
    "restituicao_teto": ["Lei 8.212/1991, arts. 28, § 5º, e 89", "Decreto 3.048/1999, art. 216, § 26", "CTN, arts. 165 e 168", "IN RFB 2.055/2021"],
    "guia_atraso": ["Lei 8.212/1991, arts. 21, 30, II, e 45-A", "Lei 9.430/1996, art. 61 (multa e juros)", "Lei 8.213/1991, art. 27, II (carência)", "Decreto 3.048/1999, arts. 216 e 239", IN128 + " (recolhimento em atraso e indenização)", "Portaria DIRBEN/INSS 990/2022 (Livro I, CNIS)"],
    "planejamento": ["EC 103/2019, arts. 15 a 20 e 26", "Lei 8.212/1991, arts. 21, 22 e 28", "LC 123/2006, art. 13, VI (CPP no Simples)", "LC 123/2006, art. 18-A, § 3º, IV (MEI)", IN128 + " (tempo de contribuição e CTC)", "Portaria DIRBEN/INSS 990/2022 (Livro I, acerto do CNIS)", "Portaria DIRBEN/INSS 998/2022 (Livro IX, COMPREV/CTC)"],
}


import enquadramento  # noqa: E402,F401  (registra o motor de enquadramento tributário)


# dez/2026 (auditoria das dicas): campos de nome genérico ganham dica própria por serviço
_AJUDAS = {
    ("desoneracao", "ano"): "Ano das competências que você está comparando (folha × receita bruta).",
    ("auto", "numero"): "Número do auto de infração ou do processo administrativo, no topo da primeira página do auto.",
    ("auto", "descricao"): "Copie a descrição da infração como está no auto (campo 'descrição dos fatos' ou 'infração').",
    ("guia_atraso", "nome"): "Seu nome completo, igual ao do CPF. Vai no campo 1 da guia (GPS).",
    ("guia_atraso", "contato"): "Telefone e endereço que vão no campo 1 da guia, junto com o nome.",
    ("guia_atraso", "categoria"): "Como você contribui: autônomo/contribuinte individual, facultativo (não trabalha) ou MEI. Define o código e a alíquota da guia.",
    ("auxilio_acidente", "categoria"): "Empregado, doméstico, avulso e rural (segurado especial) têm direito ao auxílio-acidente. Autônomo, MEI e facultativo, em regra, não têm.",
    ("bpc", "tipo"): "Idoso: 65 anos ou mais. Deficiência: impedimento de longo prazo (2 anos ou mais) avaliado pela perícia e pelo serviço social do INSS.",
}
for (_m, _id), _t in _AJUDAS.items():
    _s = ESQUEMAS.get(_m) or {}
    for _f in list(_s.get("campos") or []) + list(_s.get("tabela") or []) + [c for b in _s.get("blocos") or [] for c in b.get("campos") or []]:
        if _f.get("id") == _id and not _f.get("ajuda"):
            _f["ajuda"] = _t
