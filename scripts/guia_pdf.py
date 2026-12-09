"""Gera o PDF do guia do site a partir do Markdown (docs/guia-site-aposentei.md -> backend/data/guia-site-aposentei.pdf)."""
import re
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

st = getSampleStyleSheet()
AZ = colors.HexColor("#24396B")
H1 = ParagraphStyle("h1", parent=st["Title"], textColor=AZ, fontSize=20)
H2 = ParagraphStyle("h2", parent=st["Heading2"], textColor=AZ)
H3 = ParagraphStyle("h3", parent=st["Heading3"], textColor=colors.HexColor("#4F8C8A"))
B = ParagraphStyle("b", parent=st["BodyText"], fontSize=10, leading=14)
C = ParagraphStyle("c", parent=B, fontSize=8.5, leading=11)
ESCURAS = {"24396B", "1E2F55", "4F8C8A", "1E6B47", "8A5A00", "B42318", "1F1F1F", "56656A"}


def fmt(t):
    t = t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)


def tabela(linhas):
    linhas = [r for r in linhas if not set(r.replace("|", "").strip()) <= set("-: ")]
    celulas = [[c.strip() for c in r.strip().strip("|").split("|")] for r in linhas]
    n = len(celulas[0])
    t = Table([[Paragraph(fmt(c), C) for c in r] for r in celulas], colWidths=[17 * cm / n] * n, repeatRows=1)
    sty = [("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D9E3E6")), ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E3EEF0")), ("VALIGN", (0, 0), (-1, -1), "TOP")]
    for i, r in enumerate(celulas):
        for j, c in enumerate(r):
            m = re.fullmatch(r"#([0-9A-Fa-f]{6})", c)
            if m:
                sty += [("BACKGROUND", (j, i), (j, i), colors.HexColor("#" + m.group(1))),
                        ("TEXTCOLOR", (j, i), (j, i), colors.white if m.group(1).upper() in ESCURAS else colors.black)]
    t.setStyle(TableStyle(sty))
    return t


el, tab = [], []
for l in open("/app/docs/guia-site-aposentei.md", encoding="utf-8").read().splitlines():
    if l.startswith("|"):
        tab.append(l)
        continue
    if tab:
        el += [tabela(tab), Spacer(1, 8)]
        tab = []
    if l.startswith("# "):
        el.append(Paragraph(fmt(l[2:]), H1))
    elif l.startswith("## "):
        el.append(Paragraph(fmt(l[3:]), H2))
    elif l.startswith("### "):
        el.append(Paragraph(fmt(l[4:]), H3))
    elif l.startswith("- "):
        el.append(Paragraph("• " + fmt(l[2:]), B))
    elif l.strip():
        el.append(Paragraph(fmt(l), B))
    else:
        el.append(Spacer(1, 4))
if tab:
    el.append(tabela(tab))
SimpleDocTemplate("/app/backend/data/guia-site-aposentei.pdf", pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=1.8 * cm, bottomMargin=1.8 * cm,
                  title="Aposentei! - Guia do site").build(el)
print("pdf ok")
