"""Motor do cumprimento de sentença (dez/2026): atualiza as parcelas da condenação mês a mês, sem IA.

Critérios (Manual de Orientação de Procedimentos para os Cálculos na Justiça Federal, Res. CJF 784/2022, e CPC):
- previdenciario (INSS): correção pelo IGP-DI de 05/1996 a 08/2006 e INPC nos demais meses (Lei 11.430/2006; Tema 905/STJ);
  juros de mora desde a citação (parcelas anteriores) ou do vencimento (posteriores): 1% a.m. até 06/2009, 0,5% a.m. de 07/2009 a 04/2012
  e, depois, os da poupança (0,5% a.m. com Selic acima de 8,5% a.a.; senão 70% da Selic) — Lei 11.960/2009 e Lei 12.703/2012;
  a partir de 12/2021 incide só a Selic, uma única vez (EC 113/2021, art. 3º), somada mês a mês até o mês anterior ao cálculo + 1% no mês do cálculo.
- fazenda (Fazenda Pública não previdenciária, art. 534 do CPC): IPCA-E (Tema 810/STF) + juros da poupança desde a citação; Selic a partir de 12/2021.
- civel (devedor particular, art. 523 do CPC): correção pelo índice escolhido e juros de 1% a.m. desde a citação (CC, art. 406, e CTN, art. 161)
  até 08/2024; a partir de 30/08/2024, IPCA e juros = Selic − IPCA, nunca negativos (Lei 14.905/2024). Multa de 10% e honorários de 10% se não pagar em 15 dias (art. 523, § 1º).
- Honorários de sucumbência: percentual sobre as parcelas vencidas até a sentença (Súmula 111/STJ) ou sobre a condenação inteira.
"""
from __future__ import annotations

from datetime import date
from typing import Optional

EC113 = (2021, 12)
L14905 = (2024, 9)


def comp(s: str) -> tuple:
    m, y = s.split("/")
    return int(y), int(m)


def ct(c: tuple) -> str:
    return f"{c[1]:02d}/{c[0]}"


def mais(c: tuple, n: int = 1) -> tuple:
    y, m = c[0], c[1] + n
    while m > 12:
        y, m = y + 1, m - 12
    while m < 1:
        y, m = y - 1, m + 12
    return y, m


def meses(a: tuple, b: tuple) -> list:
    """Meses de a até b, inclusive."""
    out, c = [], a
    while c <= b:
        out.append(c)
        c = mais(c)
    return out


def _c(d: date) -> tuple:
    return d.year, d.month


def gerar_parcelas(rmi: float, dib: date, fim: date, reajuste: str, decimo: bool, sm: callable, inpc: dict, pagos: Optional[dict] = None) -> list:
    """Parcelas mensais a partir da renda inicial: reajuste em janeiro (salário mínimo ou INPC acumulado do ano anterior, proporcional no 1º ano)
    e 13º em dezembro proporcional aos meses do ano. pagos: competência -> valor já recebido."""
    out, v, ini = [], float(rmi), _c(dib)
    minimo = reajuste == "sm"
    acum = 1.0
    for c in meses(ini, _c(fim)):
        if c != ini and c[1] == 1:
            if minimo:
                v = sm(c) or v
            elif reajuste == "inss":
                v = round(v * acum, 2)
            acum = 1.0
        if reajuste == "inss":
            acum *= 1 + (inpc.get(c, 0.0) / 100)
        # 1º e último mês proporcionais aos dias
        f = 1.0
        if c == ini and dib.day > 1:
            f = (31 - min(dib.day, 30)) / 30
        if c == _c(fim) and fim.day < 30 and c != ini:
            f = min(fim.day, 30) / 30
        devido = round(v * f, 2)
        out.append({"competencia": ct(c), "devido": devido, "pago": round(float((pagos or {}).get(ct(c), 0)), 2)})
        if decimo and (c[1] == 12 or c == _c(fim)):
            ano_ini = ini if ini[0] == c[0] else (c[0], 1)
            n = len(meses(ano_ini, c))
            out.append({"competencia": f"13/{c[0]}", "devido": round(v * min(n, 12) / 12, 2), "pago": round(float((pagos or {}).get(f"13/{c[0]}", 0)), 2), "decimo": True})
    return out


def _poupanca(selic_m: float) -> float:
    anual = ((1 + selic_m / 100) ** 12 - 1) * 100
    return 0.5 if anual > 8.5 else round(selic_m * 0.7, 4)


def _juros_mes(tipo: str, c: tuple, selic: dict, juros_civel: float, ipca: dict) -> Optional[float]:
    if tipo == "civel":
        if c >= L14905:
            if c not in selic or c not in ipca:
                return None
            return max(0.0, selic[c] - ipca[c])
        return juros_civel
    if c <= (2012, 4):
        return 1.0 if tipo == "previdenciario" and c <= (2009, 6) else 0.5
    if c not in selic:
        return None
    return _poupanca(selic[c])


def _indice_corr(tipo: str, c: tuple, indice_civel: str, s: dict) -> tuple:
    if tipo == "previdenciario":
        nome = "igpdi" if (1996, 5) <= c <= (2006, 8) else "inpc"
    elif tipo == "fazenda":
        nome = "ipcae"
    else:
        nome = "ipca" if c >= L14905 else indice_civel
    return nome, s.get(nome, {}).get(c)


def calcular(e: dict, s: dict) -> dict:
    """e: tipo, parcelas [{competencia, devido, pago}], citacao, sentenca, data_calculo, honorarios_pct, honorarios_base (sumula111|total|nenhum),
    multa_523, honorarios_523, indice_civel, juros_civel_pct. s: séries mensais {inpc, igpdi, ipcae, ipca, selic}: (ano, mês) -> %."""
    tipo = e["tipo"]
    dc = date.fromisoformat(e["data_calculo"])
    cc = _c(dc)
    cit = _c(date.fromisoformat(e["citacao"])) if e.get("citacao") else None
    sent = _c(date.fromisoformat(e["sentenca"])) if e.get("sentenca") else None
    selic = s.get("selic", {})
    usa_selic = tipo in ("previdenciario", "fazenda")
    fim_corr = min(mais(EC113, -1), mais(cc, -1)) if usa_selic else mais(cc, -1)
    faltam: set = set()
    linhas = []
    tot = {"diferenca": 0.0, "corrigido": 0.0, "juros": 0.0, "selic": 0.0, "total": 0.0, "ate_sentenca": 0.0}
    for p in e["parcelas"]:
        dec = p.get("decimo") or p["competencia"].startswith("13/")
        c = (int(p["competencia"][3:]), 12) if dec else comp(p["competencia"])
        venc = mais(c, 1)  # a parcela do mês vence no mês seguinte (13º: em dezembro, tratado como janeiro seguinte)
        dif = round(float(p["devido"]) - float(p.get("pago") or 0), 2)
        # correção monetária até 11/2021 (ou até o mês anterior ao cálculo)
        fator, nomes = 1.0, set()
        for m in meses(venc, fim_corr):
            nome, v = _indice_corr(tipo, m, e.get("indice_civel") or "inpc", s)
            nomes.add(nome)
            if v is None:
                faltam.add(f"{nome.upper()} {ct(m)}")
                continue
            fator *= 1 + v / 100
        corr = round(dif * fator, 2)
        # juros de mora: da citação (ou do vencimento, se depois) até o fim do período anterior à Selic
        jpct = 0.0
        if cit:
            for m in meses(max(cit, venc), fim_corr):
                j = _juros_mes(tipo, m, selic, float(e.get("juros_civel_pct") or 1.0), s.get("ipca", {}))
                if j is None:
                    faltam.add(f"SELIC {ct(m)}")
                    continue
                jpct += j
        juros = round(corr * jpct / 100, 2)
        spct = 0.0
        if usa_selic and cc >= EC113:
            ini = max(EC113, venc)
            for m in meses(ini, mais(cc, -1)):
                if m not in selic:
                    faltam.add(f"SELIC {ct(m)}")
                    continue
                spct += selic[m]
            if ini <= cc:
                spct += 1.0  # mês do cálculo
        sel = round((corr + juros) * spct / 100, 2)
        total = round(corr + juros + sel, 2)
        linhas.append({"competencia": p["competencia"], "devido": round(float(p["devido"]), 2), "pago": round(float(p.get("pago") or 0), 2), "diferenca": dif,
                       "indice": "/".join(sorted(n.upper() for n in nomes)) or "—", "fator": round(fator, 6), "corrigido": corr, "juros_pct": round(jpct, 4),
                       "juros": juros, "selic_pct": round(spct, 4), "selic": sel, "total": total})
        for k, v in (("diferenca", dif), ("corrigido", corr), ("juros", juros), ("selic", sel), ("total", total)):
            tot[k] += v
        if not sent or c <= sent:
            tot["ate_sentenca"] += total
    tot = {k: round(v, 2) for k, v in tot.items()}
    pct = float(e.get("honorarios_pct") or 0)
    base_h = {"sumula111": tot["ate_sentenca"], "total": tot["total"]}.get(e.get("honorarios_base") or "sumula111", 0.0)
    hon = round(base_h * pct / 100, 2) if e.get("honorarios_base") != "nenhum" else 0.0
    debito = round(tot["total"] + hon, 2)
    multa = round(debito * 0.10, 2) if tipo == "civel" and e.get("multa_523") else 0.0
    hon523 = round(debito * 0.10, 2) if tipo == "civel" and e.get("honorarios_523") else 0.0
    geral = round(debito + multa + hon523, 2)
    return {"linhas": linhas, "totais": tot, "honorarios": hon, "honorarios_base_valor": round(base_h, 2), "debito": debito, "multa_523": multa,
            "honorarios_523": hon523, "total_geral": geral, "faltam_indices": sorted(faltam)[:40], "completo": not faltam,
            "criterios": criterios(tipo, e)}


def criterios(tipo: str, e: dict) -> list:
    if tipo == "previdenciario":
        out = ["Correção monetária: IGP-DI (05/1996 a 08/2006) e INPC nos demais meses — Manual de Cálculos da JF (Res. CJF 784/2022), Lei 11.430/2006 e Tema 905/STJ.",
               "Juros de mora desde a citação (ou do vencimento, se posterior): 1% a.m. até 06/2009, 0,5% a.m. até 04/2012 e taxa da poupança depois (Lei 11.960/2009; Lei 12.703/2012).",
               "A partir de 12/2021, só a Selic, uma única vez, sobre o valor atualizado (EC 113/2021, art. 3º).",
               "Abono anual (13º) proporcional aos meses do ano (Lei 8.213/1991, art. 40)."]
    elif tipo == "fazenda":
        out = ["Correção pelo IPCA-E (Tema 810/STF) e juros da poupança desde a citação (Lei 9.494/1997, art. 1º-F).",
               "A partir de 12/2021, só a Selic (EC 113/2021, art. 3º). Sem multa do art. 523: execução contra a Fazenda segue o art. 534 do CPC."]
    else:
        out = [f"Correção pelo {(e.get('indice_civel') or 'inpc').upper()} e juros de {float(e.get('juros_civel_pct') or 1):g}% a.m. desde a citação (CC, arts. 405 e 406; CPC, art. 240).",
               "A partir de 30/08/2024: correção pelo IPCA e juros pela Selic menos o IPCA, nunca negativos (Lei 14.905/2024; CC, arts. 389 e 406)."]
        if e.get("multa_523") or e.get("honorarios_523"):
            out.append("Sem pagamento voluntário em 15 dias: multa de 10% e honorários de 10% sobre o débito (CPC, art. 523, § 1º).")
    hb = e.get("honorarios_base") or "sumula111"
    if hb != "nenhum" and float(e.get("honorarios_pct") or 0):
        out.append(f"Honorários de sucumbência de {float(e['honorarios_pct']):g}% sobre " + ("as parcelas vencidas até a sentença (Súmula 111/STJ)." if hb == "sumula111" else "a condenação atualizada."))
    out.append("Memória gerada pelo motor do app com os índices oficiais do Banco Central (séries SGS). Confira os parâmetros antes de juntar ao processo.")
    return out
