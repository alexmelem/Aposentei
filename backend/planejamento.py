"""Planejamento previdenciário: quando o segurado cumpre cada regra no futuro, quanto receberá e quanto vai contribuir até lá, por cenário.
Estimativa de apoio com as regras da EC 103/2019; o teto, o salário mínimo e a tábua do IBGE ficam os de hoje."""
import io
from datetime import date
from xml.sax.saxutils import escape as _e

import motores as _mot
import simulacao as _sim

CATEGORIAS = {
    "parar": ("Parar de contribuir", None),
    "individual": ("Contribuinte individual ou facultativo (20%)", 0.20),
    "empregado": ("Empregado (desconto em folha, tabela progressiva)", None),
    "simplificado": ("Plano simplificado (11% do salário mínimo, só aposentadoria por idade)", 0.11),
    "mei": ("MEI (5% do salário mínimo, só aposentadoria por idade)", 0.05),
    "baixa_renda": ("Facultativo de baixa renda (5% do mínimo, com CadÚnico)", 0.05),
}
PERIODOS = {"mensal": ("Mensal", 1), "trimestral": ("Trimestral (só individual e facultativo)", 3), "semestral": ("Semestral (reserva)", 6)}
SO_IDADE = {"simplificado", "mei", "baixa_renda"}  # LC 123/2006 e Lei 8.212/1991, art. 21, § 2º: não conta para regras por tempo de contribuição
REGRAS_IDADE = {"idade", "hibrida", "rural_idade", "pcd_idade", "prof_idade"}


def padrao(piso: float, teto: float) -> list:
    return [{"id": "parar", "nome": "Parar de contribuir agora", "categoria": "parar", "salario": 0},
            {"id": "minimo", "nome": "Contribuir pelo salário mínimo", "categoria": "individual", "salario": piso},
            {"id": "teto", "nome": "Contribuir pelo teto", "categoria": "individual", "salario": teto}]


def contribuicao_mensal(cat: str, salario: float, piso: float, teto: float, c: tuple) -> tuple:
    """(base de contribuição, valor mensal pago)."""
    if cat == "parar":
        return 0.0, 0.0
    if cat in SO_IDADE:
        return piso, round(piso * CATEGORIAS[cat][1], 2)
    base = min(max(salario, piso), teto)
    if cat == "empregado":
        t = _mot._tab(c)
        if t and t[0] == "prog":
            ant, tot = 0.0, 0.0
            for lim, a in t[1]:
                if base > ant:
                    tot += (min(base, lim) - ant) * a
                ant = lim
            return base, round(tot, 2)
        return base, round(base * 0.11, 2)
    return base, round(base * 0.20, 2)


def _meses_ate(hoje: date, iso: str) -> int:
    d = date.fromisoformat(iso)
    return max(0, (d.year - hoje.year) * 12 + d.month - hoje.month)


CARENCIA = 180  # Lei 8.213/1991, art. 25, II: aposentadorias programadas pedem 180 contribuições mensais


def _mais(hoje: date, n: int) -> date:
    y, m = divmod(hoje.month - 1 + n, 12)
    return date(hoje.year + y, m + 1, 1)


def projetar(cen: dict, *, sexo: str, nasc: date, tc0: int, tce: int, hoje: date, soma_media: float, n_media: int, m80: float,
             cats: list, extra: dict, piso: float, teto: float, car0: int = CARENCIA) -> dict:
    cat = cen.get("categoria") or "parar"
    base, mensal = contribuicao_mensal(cat, float(cen.get("salario") or 0), piso, teto, (hoje.year, hoje.month))
    contribui = cat != "parar"
    regras, vistos = [], set()
    for c in cats:
        sims = [(_sim.simular(sexo, nasc, tc0, tce, hoje, continua=contribui, categoria=c, extra=extra), contribui)]
        if contribui and cat in SO_IDADE:  # regras por tempo: só o tempo de hoje conta
            sims.append((_sim.simular(sexo, nasc, tc0, tce, hoje, continua=False, categoria=c, extra=extra), False))
        for i, (sim, segue) in enumerate(sims):
            for g in sim["regras"]:
                if g["regra"] in vistos or not g.get("cumpre_em"):
                    continue
                if cat in SO_IDADE and contribui and ((i == 0) != (g["regra"] in REGRAS_IDADE)):
                    continue
                vistos.add(g["regra"])
                k = 0 if g.get("ja_cumpre") else _meses_ate(hoje, g["cumpre_em"])
                d = date.fromisoformat(g["cumpre_em"])
                car = car0 + (k if contribui else 0)  # cada mês pago (inclusive MEI e plano simplificado) conta como carência
                car_txt = ""
                if car < CARENCIA:
                    if contribui:  # os outros requisitos já estão cumpridos: espera completar as 180 contribuições
                        k = CARENCIA - car0
                        d, car = _mais(hoje, k), CARENCIA
                        car_txt = f"adiada até completar {CARENCIA} contribuições de carência"
                        # idade, tempo e percentual na nova data: refaz a simulação como se fosse hoje lá na frente
                        sim2 = _sim.simular(sexo, nasc, tc0 + (k if segue else 0), tce + (k if segue else 0), d, continua=segue, categoria=c, extra=extra)
                        g = next((x for x in sim2["regras"] if x["regra"] == g["regra"]), g)
                    else:
                        car_txt = f"carência insuficiente: {car0} de {CARENCIA} contribuições (faltam {CARENCIA - car0})"
                fut = k if segue else 0
                media = m80 if g.get("adquirido") else ((soma_media + fut * base) / (n_media + fut) if (n_media + fut) else 0)
                media = media or piso  # sem salários lançados: no mínimo o salário mínimo (piso do benefício)
                pct = g.get("percentual")
                if car < CARENCIA:
                    val = None
                elif g.get("salario_minimo"):
                    val = piso
                elif pct and media:
                    val = round(min(max(media * pct / 100, piso), teto), 2)
                else:
                    val = None
                ja = g.get("ja_cumpre") and not car_txt
                regras.append({"regra": g["nome"], "data": "já cumpre" if ja else f"{d.month:02d}/{d.year}", "ordem": d.isoformat(), "carencia": min(car, CARENCIA), "carencia_texto": car_txt,
                               "idade": g.get("idade") or "", "contribuicao": g.get("contribuicao") or "", "percentual": pct, "valor": val,
                               "meses_ate": k, "custo_ate": round(mensal * fut, 2), "adquirido": bool(g.get("adquirido"))})
    regras.sort(key=lambda x: x["ordem"])
    car_hoje = {"hoje": car0, "necessario": CARENCIA, "falta": max(0, CARENCIA - car0),
                "texto": (f"Carência cumprida: {car0} contribuições (mínimo {CARENCIA})" if car0 >= CARENCIA else f"Carência: {car0} de {CARENCIA} contribuições" + (
                          (f"; faltam {CARENCIA - car0}, completadas em {_mais(hoje, CARENCIA - car0).strftime('%m/%Y')} neste cenário" if contribui else
                           f"; faltam {CARENCIA - car0} e, sem contribuir, nenhuma aposentadoria programada é alcançada")))}
    for r in regras:  # retorno: em quantos meses de benefício o que foi pago até lá volta
        r["retorno_meses"] = int(-(-r["custo_ate"] // r["valor"])) if r["valor"] and r["custo_ate"] else 0
    prim = next((r for r in regras if r["valor"]), None)
    maior = max((r for r in regras if r["valor"]), key=lambda r: (r["valor"], -r["meses_ate"]), default=None)
    per = cen.get("periodicidade") if cen.get("periodicidade") in PERIODOS else "mensal"
    if cat == "empregado":  # desconto em folha é sempre mensal
        per = "mensal"
    n_per = PERIODOS[per][1]
    return {"id": cen.get("id"), "nome": cen.get("nome") or CATEGORIAS.get(cat, ("Cenário",))[0], "categoria": cat,
            "categoria_texto": CATEGORIAS.get(cat, ("",))[0], "base": base, "mensal": mensal, "regras": regras, "primeira": prim, "maior": maior,
            "periodicidade": per, "parcela": round(mensal * n_per, 2), "carencia": car_hoje,
            "pagamento_texto": _pagamento(cat, per, n_per, mensal, base, piso)}


def _pagamento(cat: str, per: str, n_per: int, mensal: float, base: float, piso: float) -> str:
    if not mensal:
        return ""
    if cat == "empregado":
        return "Desconto mensal em folha"
    total = _brl(round(mensal * n_per, 2))
    if per == "trimestral":
        if base > piso + 0.01:  # Lei 8.212/1991, art. 216, § 15 e RPS, art. 216, § 15: trimestral só sobre o salário mínimo
            return f"Trimestral só vale para quem contribui pelo salário mínimo: neste valor, guia mensal de {_brl(mensal)} (reserve {total} por trimestre)"
        return f"Trimestral: guia de {total} a cada 3 meses, até o dia 15 do mês seguinte ao trimestre (RPS, art. 216, § 15)"
    if per == "semestral":
        return f"Semestral: reserve {total} a cada 6 meses; as guias continuam mensais (até o dia 15 do mês seguinte), para não pagar juros de atraso"
    return f"Guia mensal de {_brl(mensal)} até o dia 15 do mês seguinte"


def meta(desejado: float, proj, piso: float, teto: float) -> dict:
    """Valor de aposentadoria desejado: menor salário de contribuição (individual 20%) que chega lá, e quando. proj(cenário) é o mesmo cálculo dos cenários."""
    alvo = min(desejado, teto)
    cen = lambda sal: {"id": "meta", "nome": "Meta", "categoria": "individual", "salario": sal}
    ok = lambda r: next((g for g in r["regras"] if g["valor"] and g["valor"] >= alvo - 0.005), None)
    sem = ok(proj({"id": "meta", "nome": "Meta", "categoria": "parar", "salario": 0}))
    if sem:  # já chega lá sem pagar mais nada
        return {"desejado": desejado, "alcanca": True, "salario": 0, "mensal": 0, "regra": sem["regra"], "data": sem["data"], "valor": sem["valor"], "custo_ate": 0,
                "texto": f"Já alcança {_brl(alvo)} sem novas contribuições: {sem['regra']} ({sem['data']}), valor estimado {_brl(sem['valor'])}."}
    r_min = proj(cen(piso))
    g_min = ok(r_min)
    if g_min:
        return {"desejado": desejado, "alcanca": True, "salario": piso, "mensal": r_min["mensal"], "regra": g_min["regra"], "data": g_min["data"], "valor": g_min["valor"], "custo_ate": g_min["custo_ate"],
                "texto": f"Contribuindo pelo salário mínimo ({_brl(r_min['mensal'])} por mês) já chega a {_brl(alvo)}: {g_min['regra']} em {g_min['data']}, valor estimado {_brl(g_min['valor'])}, contribuindo {_brl(g_min['custo_ate'])} até lá."}
    r_teto = proj(cen(teto))
    g = ok(r_teto)
    if not g:
        mx = r_teto.get("maior") or {}
        return {"desejado": desejado, "alcanca": False, "texto": f"Mesmo contribuindo pelo teto, o maior valor estimado é {_brl(mx.get('valor'))} ({mx.get('regra', '—')})."}
    lo, hi, best = piso, teto, (teto, r_teto, g)
    while hi - lo > 0.01:
        mid = round((lo + hi) / 2, 2)
        if mid in (lo, hi):
            break
        r = proj(cen(mid))
        g2 = ok(r)
        if g2:
            best, hi = (mid, r, g2), mid
        else:
            lo = mid
    sal, r, g = best
    return {"desejado": desejado, "alcanca": True, "salario": sal, "mensal": r["mensal"], "regra": g["regra"], "data": g["data"], "valor": g["valor"], "custo_ate": g["custo_ate"],
            "texto": f"Para receber {_brl(desejado if desejado <= teto else teto)}, contribua sobre {_brl(sal)} (paga {_brl(r['mensal'])} por mês): {g['regra']} em {g['data']}, "
                     f"valor estimado {_brl(g['valor'])}, contribuindo {_brl(g['custo_ate'])} até lá." + (" O desejado passa do teto do INSS: o máximo é o teto." if desejado > teto else "")}


def _comps(de: str, ate: str) -> list:
    """'MM/AAAA' a 'MM/AAAA' -> [(ano, mês)]."""
    (m1, y1), (m2, y2) = [tuple(int(x) for x in t.split("/")) for t in (de, ate)]
    out, y, m = [], y1, m1
    while (y, m) <= (y2, m2) and len(out) < 600:
        out.append((y, m))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def custo_atrasos(comps: list, salario: float, hoje: date, selic: dict) -> dict:
    """Contribuinte individual ou facultativo (20%) pagando meses atrasados por GPS: multa de 0,33% ao dia (até 20%) e juros pela SELIC
    acumulada + 1% no mês do pagamento (Lei 8.212/1991, art. 35; Lei 9.430/1996, art. 61). Mais de 5 anos: só por indenização (art. 45-A), fica de fora."""
    n, tot, fora, princ_t, soma_base = 0, 0.0, [], 0.0, 0.0
    for c in comps:
        mn, tt = _mot.sm(c), _mot.teto(c)
        if date(c[0] + 5, c[1], 28) < hoje or not mn:
            fora.append(f"{c[1]:02d}/{c[0]}")
            continue
        base = min(max(salario or mn, mn), tt)
        princ = round(base * 0.20, 2)
        venc = _mot._vencimento(c)
        dias = max(0, (hoje - venc).days)
        multa = round(princ * min(dias * 0.0033, 0.20), 2)
        acc, y, m = 1.0, venc.year, venc.month
        while True:
            y, m = (y + 1, 1) if m == 12 else (y, m + 1)
            if (y, m) >= (hoje.year, hoje.month):
                break
            acc += selic.get((y, m)) or 0
        juros = round(princ * acc / 100, 2) if dias and (hoje.year, hoje.month) != (venc.year, venc.month) else 0.0  # pago no mês do vencimento: só multa
        n, tot, princ_t, soma_base = n + 1, tot + princ + multa + juros, princ_t + princ, soma_base + base
    return {"meses": n, "custo": round(tot, 2), "principal": round(princ_t, 2), "acrescimos": round(tot - princ_t, 2), "fora": fora, "soma_base": soma_base,
            "antes_2019": sum(1 for c in comps if c < (2019, 11) and f"{c[1]:02d}/{c[0]}" not in fora)}


def comparar(antes: dict, depois: dict) -> dict:
    """Primeira aposentadoria com valor, antes e depois de uma ação (pagar atrasados, complementar)."""
    a, b = antes.get("primeira") or {}, depois.get("primeira") or {}
    ma, mb = a.get("meses_ate"), b.get("meses_ate")
    return {"passa_a_ter": bool(b) and not a, "antes": {k: a.get(k) for k in ("regra", "data", "valor")} if a else None, "depois": {k: b.get(k) for k in ("regra", "data", "valor")} if b else None,
            "adianta_meses": (ma - mb) if ma is not None and mb is not None and ma > mb else 0,
            "ganho_mensal": round((b.get("valor") or 0) - (a.get("valor") or 0), 2) if a and b else 0}


def _brl(v) -> str:
    return "—" if v is None else "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def pdf(nome: str, emissao: str, cens: list, avisos: list, logo_png: bytes | None = None) -> bytes:
    from reportlab.lib import colors as C
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    GRAF, OURO = C.HexColor("#3A4350"), C.HexColor("#E2C878")
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm, title="Planejamento previdenciário")
    b = ParagraphStyle("b", fontName="Helvetica", fontSize=9.5, leading=13)
    t = ParagraphStyle("t", parent=b, fontName="Helvetica-Bold", fontSize=15, textColor=GRAF, spaceAfter=4)
    h = ParagraphStyle("h", parent=b, fontName="Helvetica-Bold", fontSize=11.5, textColor=GRAF, spaceBefore=8, spaceAfter=3)
    p = ParagraphStyle("p", parent=b, fontSize=8, leading=10.5, textColor=C.HexColor("#555555"))
    el = [Image(io.BytesIO(logo_png), width=34 * mm, height=12 * mm, kind="proportional", hAlign="LEFT"), Spacer(1, 4 * mm)] if logo_png else []
    el += [Paragraph(_e(emissao), p), Paragraph("Planejamento previdenciário", t), Paragraph(f"Cliente: {_e(nome or '—')}", b), Spacer(1, 3 * mm)]
    comp = [["Cenário", "Pagamento", "1ª aposentadoria", "Valor", "Maior valor", "Custo até a maior"]]
    for c in cens:
        pr, mx = c.get("primeira") or {}, c.get("maior") or {}
        comp.append([Paragraph(_e(c["nome"]), b), Paragraph(_e(f"{_brl(c['mensal'])}/mês" + (f" · {c['parcela'] and _brl(c['parcela'])} a cada {PERIODOS[c['periodicidade']][1]} meses" if c.get("periodicidade") not in (None, "mensal") else "")), b), Paragraph(_e(f"{pr.get('data', '—')} · {pr.get('regra', '')}"), b), _brl(pr.get("valor")),
                     Paragraph(_e(f"{_brl(mx.get('valor'))} em {mx.get('data', '—')}"), b), _brl(mx.get("custo_ate"))])
    W = A4[0] - 36 * mm
    st = TableStyle([("BOX", (0, 0), (-1, -1), 0.6, GRAF), ("INNERGRID", (0, 0), (-1, -1), 0.25, C.HexColor("#DDD6C3")), ("BACKGROUND", (0, 0), (-1, 0), C.HexColor("#FBF5E3")),
                     ("LINEBELOW", (0, 0), (-1, 0), 1.2, OURO), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.5), ("FONTSIZE", (0, 1), (-1, -1), 8.5), ("VALIGN", (0, 0), (-1, -1), "TOP")])
    tb = Table(comp, colWidths=[W * x for x in (0.22, 0.13, 0.22, 0.13, 0.17, 0.13)])
    tb.setStyle(st)
    el += [Paragraph("Comparativo dos cenários", h), tb]
    for c in cens:
        el += [Paragraph(_e(f"{c['nome']} — {c['categoria_texto']}"), h)]
        rows = [["Regra", "Quando cumpre", "Idade", "Valor estimado", "Contribui até lá", "Retorno"]]
        rows += [[Paragraph(_e(r["regra"]), b), r["data"], Paragraph(_e(r["idade"]), b), _brl(r["valor"]), _brl(r["custo_ate"]), f"{r.get('retorno_meses') or 0} meses" if r.get("retorno_meses") else "—"] for r in c["regras"][:12]]
        if len(rows) == 1:
            rows.append(["Nenhuma regra cumprida neste cenário", "", "", "", "", ""])
        tr = Table(rows, colWidths=[W * x for x in (0.32, 0.14, 0.15, 0.14, 0.14, 0.11)])
        tr.setStyle(st)
        el.append(tr)
    el += [Spacer(1, 5 * mm)] + [Paragraph(_e(a), p) for a in avisos]
    doc.build(el)
    return buf.getvalue()
