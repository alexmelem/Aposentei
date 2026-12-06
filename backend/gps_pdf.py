"""GPS (Guia da Previdência Social) no leiaute oficial de preenchimento manual: campos 1 a 11, duas guias por folha A4.

O código de barras só é gerado pelo SAL da Receita (não há especificação pública do cálculo); a guia sai preenchida para
conferência, impressão e pagamento onde o banco aceitar a GPS preenchida à mão, e traz o caminho do SAL para a versão com código de barras.
"""
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

_P = ParagraphStyle("p", fontName="Helvetica", fontSize=7.5, leading=9)
_V = ParagraphStyle("v", fontName="Helvetica-Bold", fontSize=10, leading=12, alignment=2)
_T = ParagraphStyle("t", fontName="Helvetica-Bold", fontSize=11, leading=13)
_N = ParagraphStyle("n", fontName="Helvetica", fontSize=7, leading=8.5, textColor=colors.HexColor("#444444"))


def _brl(v: float) -> str:
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") if v else ""


def _guia(g: dict, nome: str, contato: str) -> Table:
    esq = [Paragraph("<b>MINISTÉRIO DA PREVIDÊNCIA SOCIAL</b><br/>INSTITUTO NACIONAL DO SEGURO SOCIAL", _P),
           Paragraph("<b>GPS — GUIA DA PREVIDÊNCIA SOCIAL</b>", _T), Spacer(1, 4),
           Paragraph(f"<b>1. NOME OU RAZÃO SOCIAL / FONE / ENDEREÇO</b><br/>{nome}<br/>{contato}", _P), Spacer(1, 6),
           Paragraph(f"<b>2. VENCIMENTO</b> (uso exclusivo do INSS)<br/>{g['vencimento']}", _P), Spacer(1, 6),
           Paragraph("ATENÇÃO: é vedada a utilização de GPS para recolhimento de receita de valor inferior ao estipulado em Resolução publicada pelo INSS. "
                     "A receita que resultar valor inferior deverá ser adicionada à contribuição ou importância correspondente nos meses subsequentes, "
                     "até que o total seja igual ou superior ao valor mínimo fixado.", _N)]
    campos = [("3. CÓDIGO DE PAGAMENTO", g["codigo"]), ("4. COMPETÊNCIA", g["competencia"]), ("5. IDENTIFICADOR", g["identificador"]),
              ("6. VALOR DO INSS", _brl(g["valor_inss"])), ("7.", ""), ("8.", ""), ("9. VALOR DE OUTRAS ENTIDADES", ""),
              ("10. ATM/MULTA E JUROS", _brl(g["acrescimos"])), ("11. TOTAL", _brl(g["total"]))]
    dir_ = Table([[Paragraph(f"<b>{a}</b>", _P), Paragraph(b, _V)] for a, b in campos] + [[Paragraph("<b>12. AUTENTICAÇÃO BANCÁRIA</b>", _P), ""]],
                 colWidths=[92, 108], rowHeights=[22] * 9 + [40])
    dir_.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.6, colors.black), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("SPAN", (0, 9), (1, 9)), ("VALIGN", (0, 9), (1, 9), "TOP")]))
    t = Table([[esq, dir_]], colWidths=[283, 200])
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, colors.black), ("LINEAFTER", (0, 0), (0, 0), 0.6, colors.black), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                           ("LEFTPADDING", (0, 0), (0, 0), 6), ("RIGHTPADDING", (1, 0), (1, 0), 0), ("LEFTPADDING", (1, 0), (1, 0), 0), ("TOPPADDING", (1, 0), (1, 0), 0)]))
    return t


def gerar(guias: list, nome: str, contato: str, aviso: str, marca: dict | None = None) -> bytes:
    """marca: white label de quem paga a taxa de marca própria (logo e nome no topo; a guia em si segue o modelo oficial)."""
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=30, bottomMargin=30, title="GPS - Guia da Previdência Social")
    story = []
    if marca:
        from reportlab.platypus import Image
        nome_m = Paragraph(f"<font color='{marca.get('cor') or '#1F1F1F'}'><b>Preparado por {marca['nome']}</b></font>", _T)
        cab = nome_m
        if marca.get("logo"):
            try:
                cab = Table([[Image(BytesIO(marca["logo"]), width=36, height=36, kind="proportional"), nome_m]], colWidths=[44, 439])
            except Exception:
                cab = nome_m
        story += [cab, Spacer(1, 10)]
    for i, g in enumerate(guias):
        story += [_guia(g, nome, contato), Spacer(1, 4), Paragraph(aviso, _N), Spacer(1, 6),
                  Paragraph("- - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - - recorte aqui - - - - - - - - - - - - - -", _N), Spacer(1, 18)]
    doc.build(story)
    return buf.getvalue()
