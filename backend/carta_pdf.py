"""Carta simples ao cliente (uma página, linguagem direta), sem o layout técnico dos relatórios."""
import io
from xml.sax.saxutils import escape as _e

from reportlab.lib import colors as C
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

AZUL = C.HexColor("#3A4350")  # tons do logo: preto-azulado com amarelo-ouro
OURO = C.HexColor("#E2C878")


def gerar(nome: str, data: str, destaques: list, paragrafos: list, aviso: str, assinatura: str, logo_png: bytes | None = None) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=22 * mm, rightMargin=22 * mm, topMargin=18 * mm, bottomMargin=18 * mm, title="Carta ao cliente")
    base = ParagraphStyle("b", fontName="Helvetica", fontSize=11, leading=16, spaceAfter=8)
    tit = ParagraphStyle("t", parent=base, fontName="Helvetica-Bold", fontSize=15, textColor=AZUL, spaceAfter=4)
    peq = ParagraphStyle("p", parent=base, fontSize=8.5, leading=11, textColor=C.HexColor("#555555"))
    lab = ParagraphStyle("l", parent=base, fontSize=8.5, leading=10, textColor=C.HexColor("#555555"), spaceAfter=0)
    val = ParagraphStyle("v", parent=base, fontName="Helvetica-Bold", fontSize=12, leading=15, spaceAfter=0)
    el = []
    if logo_png:
        el += [Image(io.BytesIO(logo_png), width=34 * mm, height=12 * mm, kind="proportional", hAlign="LEFT"), Spacer(1, 6 * mm)]
    el += [Paragraph(data, peq), Paragraph("Sua aposentadoria: o que encontramos", tit), Spacer(1, 2 * mm),
           Paragraph(f"Olá, {_e(nome or 'cliente')}.", base)]
    if destaques:
        cel = [[Paragraph(_e(r), lab) for r, _ in destaques], [Paragraph(_e(v), val) for _, v in destaques]]
        t = Table(cel, colWidths=[(A4[0] - 44 * mm) / len(destaques)] * len(destaques))
        t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, AZUL), ("INNERGRID", (0, 0), (-1, -1), 0.3, C.HexColor("#E3DDCB")),
                               ("BACKGROUND", (0, 0), (-1, 0), C.HexColor("#FBF5E3")), ("LINEBELOW", (0, 0), (-1, 0), 1.2, OURO), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                               ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
        el += [t, Spacer(1, 5 * mm)]
    el += [Paragraph(_e(p), base) for p in paragrafos]
    el += [Spacer(1, 6 * mm), Paragraph("Ficamos à disposição para tirar qualquer dúvida.", base), Paragraph(_e(assinatura), base), Spacer(1, 8 * mm), Paragraph(aviso, peq)]
    doc.build(el)
    return buf.getvalue()
