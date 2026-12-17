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


def projetar(cen: dict, *, sexo: str, nasc: date, tc0: int, tce: int, hoje: date, soma_media: float, n_media: int, m80: float,
             cats: list, extra: dict, piso: float, teto: float) -> dict:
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
                fut = k if segue else 0
                media = m80 if g.get("adquirido") else ((soma_media + fut * base) / (n_media + fut) if (n_media + fut) else 0)
                media = media or piso  # sem salários lançados: no mínimo o salário mínimo (piso do benefício)
                pct = g.get("percentual")
                if g.get("salario_minimo"):
                    val = piso
                elif pct and media:
                    val = round(min(max(media * pct / 100, piso), teto), 2)
                else:
                    val = None
                d = date.fromisoformat(g["cumpre_em"])
                regras.append({"regra": g["nome"], "data": "já cumpre" if g.get("ja_cumpre") else f"{d.month:02d}/{d.year}", "ordem": g["cumpre_em"],
                               "idade": g.get("idade") or "", "contribuicao": g.get("contribuicao") or "", "percentual": pct, "valor": val,
                               "meses_ate": k, "custo_ate": round(mensal * fut, 2), "adquirido": bool(g.get("adquirido"))})
    regras.sort(key=lambda x: x["ordem"])
    prim = next((r for r in regras if r["valor"]), None)
    maior = max((r for r in regras if r["valor"]), key=lambda r: (r["valor"], -r["meses_ate"]), default=None)
    return {"id": cen.get("id"), "nome": cen.get("nome") or CATEGORIAS.get(cat, ("Cenário",))[0], "categoria": cat,
            "categoria_texto": CATEGORIAS.get(cat, ("",))[0], "base": base, "mensal": mensal, "regras": regras, "primeira": prim, "maior": maior}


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
    comp = [["Cenário", "Paga por mês", "1ª aposentadoria", "Valor", "Maior valor", "Custo até a maior"]]
    for c in cens:
        pr, mx = c.get("primeira") or {}, c.get("maior") or {}
        comp.append([Paragraph(_e(c["nome"]), b), _brl(c["mensal"]), Paragraph(_e(f"{pr.get('data', '—')} · {pr.get('regra', '')}"), b), _brl(pr.get("valor")),
                     Paragraph(_e(f"{_brl(mx.get('valor'))} em {mx.get('data', '—')}"), b), _brl(mx.get("custo_ate"))])
    W = A4[0] - 36 * mm
    st = TableStyle([("BOX", (0, 0), (-1, -1), 0.6, GRAF), ("INNERGRID", (0, 0), (-1, -1), 0.25, C.HexColor("#DDD6C3")), ("BACKGROUND", (0, 0), (-1, 0), C.HexColor("#FBF5E3")),
                     ("LINEBELOW", (0, 0), (-1, 0), 1.2, OURO), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.5), ("FONTSIZE", (0, 1), (-1, -1), 8.5), ("VALIGN", (0, 0), (-1, -1), "TOP")])
    tb = Table(comp, colWidths=[W * x for x in (0.22, 0.13, 0.22, 0.13, 0.17, 0.13)])
    tb.setStyle(st)
    el += [Paragraph("Comparativo dos cenários", h), tb]
    for c in cens:
        el += [Paragraph(_e(f"{c['nome']} — {c['categoria_texto']}"), h)]
        rows = [["Regra", "Quando cumpre", "Idade", "Valor estimado", "Contribui até lá"]]
        rows += [[Paragraph(_e(r["regra"]), b), r["data"], Paragraph(_e(r["idade"]), b), _brl(r["valor"]), _brl(r["custo_ate"])] for r in c["regras"][:12]]
        if len(rows) == 1:
            rows.append(["Nenhuma regra cumprida neste cenário", "", "", "", ""])
        tr = Table(rows, colWidths=[W * x for x in (0.38, 0.15, 0.17, 0.15, 0.15)])
        tr.setStyle(st)
        el.append(tr)
    el += [Spacer(1, 5 * mm)] + [Paragraph(_e(a), p) for a in avisos]
    doc.build(el)
    return buf.getvalue()
