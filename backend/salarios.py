"""Salários de contribuição por competência: lançamento mês a mês, em lote e colado; média conforme a regra; teto e mínimo.
Apoio à conferência: valores nominais (sem correção monetária); não calcula o benefício oficial."""
import re
from datetime import date

import motores as M

MARCO = (1994, 7)    # Lei 9.876/1999 e EC 103/2019, art. 26: salários desde 07/1994
REFORMA = (2019, 11)  # EC 103/2019 (13/11/2019)
# Antes de 2019 (as tabelas de 2019 em diante vêm de motores): portarias anuais do MPS / leis do salário mínimo.
_SM_HIST = [((1994, 7), 64.79), ((1994, 9), 70.00), ((1995, 5), 100.00), ((1996, 5), 112.00), ((1997, 5), 120.00), ((1998, 5), 130.00), ((1999, 5), 136.00),
            ((2000, 4), 151.00), ((2001, 4), 180.00), ((2002, 4), 200.00), ((2003, 4), 240.00), ((2004, 5), 260.00), ((2005, 5), 300.00), ((2006, 4), 350.00),
            ((2007, 4), 380.00), ((2008, 3), 415.00), ((2009, 2), 465.00), ((2010, 1), 510.00), ((2011, 1), 540.00), ((2011, 3), 545.00), ((2012, 1), 622.00),
            ((2013, 1), 678.00), ((2014, 1), 724.00), ((2015, 1), 788.00), ((2016, 1), 880.00), ((2017, 1), 937.00), ((2018, 1), 954.00)]
_TETO_HIST = [((1994, 7), 582.86), ((1995, 5), 832.66), ((1996, 5), 957.56), ((1997, 6), 1031.87), ((1998, 6), 1081.50), ((1998, 12), 1200.00), ((1999, 6), 1255.32),
              ((2000, 6), 1328.25), ((2001, 6), 1430.00), ((2002, 6), 1561.56), ((2003, 6), 1869.34), ((2004, 1), 2400.00), ((2004, 5), 2508.72), ((2005, 5), 2668.15),
              ((2006, 4), 2801.56), ((2006, 8), 2801.82), ((2007, 4), 2894.28), ((2008, 3), 3038.99), ((2009, 2), 3218.90), ((2010, 1), 3467.40), ((2011, 1), 3691.74),
              ((2012, 1), 3916.20), ((2013, 1), 4159.00), ((2014, 1), 4390.24), ((2015, 1), 4663.75), ((2016, 1), 5189.82), ((2017, 1), 5531.31), ((2018, 1), 5645.80)]
REGRAS = {"ec103": "Regras após a Reforma (EC 103/2019): média de 100% dos salários desde 07/1994",
          "direito_adquirido": "Direito adquirido até 13/11/2019: média dos 80% maiores salários de 07/1994 a 11/2019",
          "pcd": "Pessoa com deficiência (LC 142/2013): média dos 80% maiores salários desde 07/1994",
          "rural": "Rural (segurado especial): benefício de um salário mínimo; a média não é usada"}


def _hist(tab, c):
    v = [x for ini, x in tab if c >= ini]
    return v[-1] if v else None


def sm(c):
    return M.sm(c) if c >= (2019, 1) else _hist(_SM_HIST, c)


def teto(c):
    return M.teto(c) if c >= (2019, 1) else _hist(_TETO_HIST, c)


def comp(v):
    return M._comp(v)


def ct(c) -> str:
    return M._ct(c)


def _meses(a, b):
    """Competências de a até b (tuplas), inclusive."""
    y, m = a
    while (y, m) <= b:
        yield (y, m)
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)


def _vinculo_de(item: dict, periodos: list):
    for p in periodos:
        if item.get("vinculo") and item["vinculo"] == p.get("pid"):
            return p
    emp = (item.get("empresa") or "").strip().lower()
    return next((p for p in periodos if emp and emp == (p.get("empresa") or "").strip().lower()), None)


def desconsiderado(item: dict, periodos: list) -> bool:
    p = _vinculo_de(item, periodos)
    return bool(item.get("desconsiderar") or (p and p.get("desconsiderar")))


def lote(de: str, ate: str, valor: float, reajuste: float, limitar_minimo: bool, aplicar_teto: bool) -> tuple:
    """Competências de `de` a `ate` com o valor mensal, reajustado a cada janeiro pelo percentual anual; piso no mínimo e/ou teto do mês."""
    a, b = comp(de), comp(ate)
    if not a or not b or b < a:
        raise M.Entrada("Informe De e Até no formato MM/AAAA, com Até depois de De.")
    if len(list(_meses(a, b))) > 600:
        raise M.Entrada("O lote aceita no máximo 600 competências (50 anos).")
    out, anos, v = [], [], float(valor)
    for c in _meses(a, b):
        if c[1] == 1 and c != a:
            v = round(v * (1 + reajuste / 100), 2)
        x, nota = v, ""
        if limitar_minimo and (sm(c) or 0) > x:
            x, nota = sm(c), "mínimo"
        if aplicar_teto and teto(c) and x > teto(c):
            x, nota = teto(c), "teto"
        out.append({"competencia": ct(c), "valor": round(x, 2), "nota": nota})
        if not anos or anos[-1]["ano"] != c[0]:
            anos.append({"ano": c[0], "valor": round(x, 2), "minimo": sm(c), "teto": teto(c)})
    return out, anos


_LINHA = re.compile(r"^\s*(\d{1,2})\s*/\s*(\d{4})\s*[;\t,| ]\s*(?:R\$\s*)?([\d.]+(?:,\d{1,2})?|\d+(?:\.\d{1,2})?)\s*(?:[;\t|]\s*(.*))?$")


def colar(texto: str) -> tuple:
    """Linhas 'MM/AAAA; valor' (ponto e vírgula, tabulação ou espaço; empresa opcional na 3ª coluna)."""
    ok, erros = [], []
    for i, ln in enumerate((texto or "").splitlines(), 1):
        if not ln.strip():
            continue
        m = _LINHA.match(ln)
        c = comp(f"{m[1]}/{m[2]}") if m else None
        if not c:
            erros.append(i)
            continue
        ok.append({"competencia": ct(c), "valor": round(M._n(m[3]), 2), "empresa": (m[4] or "").strip()[:160]})
    return ok, erros


def lacunas(periodos: list, itens: list, hoje: date) -> list:
    """Meses de vínculos registrados (não desconsiderados) sem nenhum salário lançado para aquele vínculo."""
    out = []
    for p in periodos:
        if p.get("desconsiderar"):
            continue
        try:
            a, b = (int(p["inicio"][:4]), int(p["inicio"][5:7])), (int(p["fim"][:4]), int(p["fim"][5:7]))
        except (KeyError, ValueError, TypeError):
            continue
        tem = {comp(x["competencia"]) for x in itens if _vinculo_de(x, [p]) is p or not _vinculo_de(x, periodos)}  # salário sem vínculo identificado cobre o mês
        for c in _meses(max(a, MARCO), min(b, (hoje.year, hoje.month))):
            if c not in tem:
                out.append({"competencia": ct(c), "vinculo": p["pid"], "empresa": p.get("empresa") or "", "minimo": sm(c)})
    return out


def resumo(itens: list, periodos: list, regra: str, hoje: date) -> dict:
    """Soma os vínculos da mesma competência, confere teto e mínimo e calcula a média pela regra escolhida (valores nominais)."""
    por = {}
    for x in itens:
        c = comp(x.get("competencia"))
        if c and not desconsiderado(x, periodos):
            por.setdefault(c, []).append(float(x.get("valor") or 0))
    linhas, alertas = [], []
    for c in sorted(por):
        vs, tt, mn = por[c], teto(c), sm(c)
        soma = round(sum(vs), 8 if c < (1994, 7) else 2)  # antes do Real: valores convertidos da moeda da época ficam bem pequenos
        acima = bool(tt and soma > tt + 0.005)
        abaixo = bool(c > REFORMA and mn and 0 < soma < mn - 0.005)
        exc = 0.0
        if acima and len(vs) > 1 and c >= (2019, 1):  # cada empresa desconta sozinha: a soma dos descontos passa do devido sobre o teto
            dev = M.contrib_empregado(tt, c) or 0
            exc = round(max(0.0, sum(M.contrib_empregado(min(v, tt), c) or 0 for v in vs) - dev), 2)
        linhas.append({"competencia": ct(c), "c": c, "vinculos": len(vs), "soma": soma, "teto": tt, "minimo": mn, "acima": acima, "abaixo": abaixo,
                       "considerado": min(soma, tt) if tt else soma, "restituivel": exc,
                       "prescrito": date(c[0] + 5, c[1], 28) < hoje})
    base = [x for x in linhas if x["c"] >= MARCO and x["soma"] > 0 and not x["abaixo"]]
    if regra == "direito_adquirido":
        base = [x for x in base if x["c"] <= REFORMA]
    vals = sorted((x["considerado"] for x in base), reverse=True)
    m100 = round(sum(vals) / len(vals), 2) if vals else 0.0
    top = vals[:max(1, int(len(vals) * 0.8))] if vals else []
    m80 = round(sum(top) / len(top), 2) if top else 0.0
    principal = {"ec103": m100, "direito_adquirido": m80, "pcd": m80, "rural": 0.0}.get(regra, m100)
    acima = [x for x in linhas if x["acima"]]
    abaixo = [x for x in linhas if x["abaixo"]]
    sem_tab = [x for x in linhas if x["teto"] is None]
    rest = round(sum(x["restituivel"] for x in acima if not x["prescrito"]), 2)
    alertas.append(f"A média muda conforme a regra da aposentadoria ou do pedido. Regra escolhida: {REGRAS.get(regra, REGRAS['ec103'])}.")
    alertas.append("Valores nominais, sem a correção monetária mês a mês feita pelo INSS: use para conferir, não como valor do benefício.")
    if acima:
        alertas.append(f"{len(acima)} competência(s) acima do teto: na média entra só até o teto (Lei 8.213/1991, art. 29, § 2º)."
                       + (f" Com mais de um vínculo, a contribuição paga a mais pode ser restituída (últimos 5 anos): estimativa {M._brl(rest)}." if rest else ""))
    if abaixo:
        alertas.append(f"{len(abaixo)} competência(s) depois de 13/11/2019 abaixo do salário mínimo não contam (EC 103/2019, art. 29): complemente ou agrupe.")
    if regra == "direito_adquirido" and not base:
        alertas.append("Nenhum salário entre 07/1994 e 11/2019: a média do direito adquirido fica zerada. Lance esses meses ou escolha outra regra.")
    if sem_tab:
        alertas.append(f"{len(sem_tab)} competência(s) fora das tabelas de teto (antes de 07/1994): não conferidas.")
    return {"_base": [{"competencia": x["competencia"]} for x in base], "linhas": [{k: v for k, v in x.items() if k != "c"} for x in linhas], "media": principal, "media_100": m100, "media_80": m80, "regra": regra,
            "regra_texto": REGRAS.get(regra, REGRAS["ec103"]), "competencias": len(linhas), "com_contribuicao": len([x for x in linhas if x["soma"] > 0]),
            "na_media": len(base), "acima_teto": len(acima), "abaixo_minimo": len(abaixo), "restituivel": rest, "alertas": alertas}


def indice_do_mes(c):
    """Índice de correção dos salários de contribuição (Lei 8.213/1991, art. 29-B, e leis anteriores): IPC-r até 06/1995
    (aqui aproximado pelo INPC), INPC de 07/1995 a 04/1996, IGP-DI de 05/1996 a 01/2004 e INPC desde 02/2004."""
    return "igpdi" if (1996, 5) <= c <= (2004, 1) else "inpc"


def corrigir(res: dict, dib: date, inpc: dict, igpdi: dict) -> dict:
    """Corrige o valor que entra na média (já limitado ao teto) de cada competência até o mês anterior à DIB e refaz as médias."""
    alvo = (dib.year, dib.month)
    meses = sorted({comp(x["competencia"]) for x in res["linhas"]})
    fatores, faltam = {}, []
    if meses:  # fator acumulado de trás para frente: f(c) = (1 + índice de c) × f(c + 1), até o mês anterior à DIB
        f, y, m = 1.0, alvo[0], alvo[1]
        todos = []
        while (y, m) > meses[0]:
            y, m = (y - 1, 12) if m == 1 else (y, m - 1)
            todos.append((y, m))
        for c in todos:
            tab = igpdi if indice_do_mes(c) == "igpdi" else inpc
            if c not in tab:
                faltam.append(ct(c))
            else:
                f *= 1 + tab[c] / 100
            fatores[c] = f
    linhas, vals = [], []
    base = {x["competencia"] for x in res.get("_base") or []}
    for x in res["linhas"]:
        c = comp(x["competencia"])
        fat = fatores.get(c, 1.0) if c < alvo else 1.0
        v = round(x["considerado"] * fat, 2)
        linhas.append({"competencia": x["competencia"], "fator": round(fat, 6), "corrigido": v})
        if x["competencia"] in base:
            vals.append(v)
    vals.sort(reverse=True)
    m100 = round(sum(vals) / len(vals), 2) if vals else 0.0
    top = vals[:max(1, int(len(vals) * 0.8))] if vals else []
    m80 = round(sum(top) / len(top), 2) if top else 0.0
    media = {"ec103": m100, "direito_adquirido": m80, "pcd": m80, "rural": 0.0}.get(res["regra"], m100)
    return {"dib": dib.isoformat(), "linhas": linhas, "media": media, "media_100": m100, "media_80": m80, "meses_sem_indice": faltam[:24],
            "completa": not faltam, "fonte": "INPC (série 188) e IGP-DI (série 190) do Banco Central; até 06/1995 o IPC-r foi aproximado pelo INPC"}
