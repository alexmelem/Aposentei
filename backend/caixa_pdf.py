"""PDF mensal do fluxo de caixa da empresa (para o contador): resumo do mês, lançamentos, contas em atraso e notas de fornecedor lançadas."""
from io import BytesIO

from reportlab.lib import colors as rlc
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

COR = "#1F5FD6"
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]


def _e(x) -> str:
    return str(x if x is not None else "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def brl(v) -> str:
    s = f"{float(v or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


def br(iso) -> str:
    return f"{iso[8:10]}/{iso[5:7]}/{iso[0:4]}" if iso else ""


def mes_txt(mes: str) -> str:
    return f"{MESES[int(mes[5:7]) - 1]} de {mes[:4]}"


def gerar(empresa: str, mes: str, fluxo: dict, lancs: list, notas: list, gerado: str) -> bytes:
    buf = BytesIO()
    st = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=st["BodyText"], fontSize=9.5, leading=13)
    h2 = ParagraphStyle("h2", parent=st["Heading3"], textColor=rlc.HexColor(COR), spaceBefore=10, spaceAfter=4)
    P = lambda t, s=body: Paragraph(t, s)
    tab = ParagraphStyle("tab", parent=body, fontSize=8.5, leading=11)
    dirp = ParagraphStyle("dir", parent=tab, alignment=2)

    def tabela(cab, linhas, larg, alinhar_dir=()):
        if not linhas:
            return P("<i>Nada neste mês.</i>")
        cel = lambda c, i, neg=False: Paragraph(f"<b>{_e(c)}</b>" if neg else _e(c), dirp if i in alinhar_dir else tab)
        t = Table([[cel(c, i, True) for i, c in enumerate(cab)]] + [[cel(c, i) for i, c in enumerate(l)] for l in linhas], colWidths=larg, repeatRows=1)
        est = [("BACKGROUND", (0, 0), (-1, 0), rlc.HexColor("#EAF0FB")), ("GRID", (0, 0), (-1, -1), 0.4, rlc.HexColor("#C9D3E6")),
               ("VALIGN", (0, 0), (-1, -1), "TOP"), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]
        t.setStyle(TableStyle(est))
        return t

    story = [P(f"<font size=16 color='{COR}'><b>{_e(empresa)}</b></font>"), Spacer(1, 4),
             P(f"<font size=13><b>Relatório do caixa — {_e(mes_txt(mes))}</b></font>"), Spacer(1, 4),
             P(f"Gerado em {_e(gerado)} pelo Aposentei! a partir dos lançamentos da empresa. Confira com os extratos bancários."), Spacer(1, 6)]

    story += [P("Resumo do mês", h2), tabela(["Item", "Valor"], [
        ["Entradas recebidas no mês", brl(fluxo["entradas"])], ["Saídas pagas no mês", brl(fluxo["saidas"])], ["Saldo do mês", brl(fluxo["saldo_mes"])],
        ["A receber (em aberto)", brl(fluxo["a_receber"])], ["A pagar (em aberto)", brl(fluxo["a_pagar"])], ["Saldo previsto", brl(fluxo["previsto"])],
        ["Em atraso a receber", brl(fluxo["atrasado_receber"])], ["Em atraso a pagar", brl(fluxo["atrasado_pagar"])]], [330, 152], (1,))]

    sit = {"pago": "Pago", "aberto": "Em aberto", "atrasado": "Em atraso"}
    linhas = [[("Receber" if l["tipo"] == "receber" else "Pagar"), l["descricao"] + (f" · {l['cliente_nome']}" if l.get("cliente_nome") else ""), br(l["vencimento"]),
               br(l.get("pago_em")) or "—", sit.get(l["situacao"], l["situacao"]), brl(l["valor"])] for l in lancs]
    story += [P("Lançamentos do mês", h2), tabela(["Tipo", "Descrição", "Vence", "Pago em", "Situação", "Valor"], linhas, [54, 146, 62, 62, 66, 92], (5,))]

    atr = [l for l in lancs if l["situacao"] == "atrasado"]
    story += [P("Contas em atraso", h2), tabela(["Tipo", "Descrição", "Venceu", "Valor"],
                                               [["Receber" if l["tipo"] == "receber" else "Pagar", l["descricao"], br(l["vencimento"]), brl(l["valor"])] for l in atr], [60, 260, 70, 92], (3,))]

    story += [P("Notas de fornecedor lançadas", h2), tabela(["Nº", "Fornecedor", "Emissão", "Vencimento", "Valor"],
                                                           [[n["numero"], n["fornecedor"], br(n["emissao"]), br(n["vencimento"]), brl(n["valor"])] for n in notas], [50, 210, 68, 68, 86], (4,))]

    def _foot(c, d):
        c.saveState()
        c.setFont("Helvetica", 7)
        c.setFillColor(rlc.HexColor("#555555"))
        c.drawString(18 * mm, 10 * mm, f"{empresa} · Relatório do caixa {mes_txt(mes)} · página {d.page}")
        c.restoreState()

    SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
                      title=f"Relatório do caixa {mes}").build(story, onFirstPage=_foot, onLaterPages=_foot)
    return buf.getvalue()
