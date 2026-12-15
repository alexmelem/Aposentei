"""PDF da entrega: guia da empresa e relatórios das ferramentas, com a marca do escritório.

Nome do escritório sempre no cabeçalho. Logo e cor só com a taxa de marca própria ativa; sem ela, a cor padrão da plataforma.
O aviso vem no alto (antes do conteúdo) e o rodapé leva versão, código de integridade e base normativa.
"""
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors as rlc
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image as RLImage, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

COR_PADRAO = "#8B3A2E"
EST = {"nao_verificavel": "Não encontrado no documento", "ok": "Conferido", "falha": "Com falha", "impedido": "Documento interrompido",
       "impedido_documento": "Documento interrompido", "impedido_bloco": "Bloco interrompido", "nao_aplicavel": "Não se aplica", None: "Não encontrado no documento"}
TITULOS = {"leitura_cnis": "Leitura do CNIS", "leitura_ppp": "Leitura do PPP", "ppp_analise": "Análise de tempo especial",
           "prova_substituta": "Mapa de prova sem PPP", "guia_empresa": "Guia de orientação para defesa administrativa",
           "auditoria_empresa": "Auditoria de exposição ao risco por função"}


def _e(x) -> str:
    return escape(str(x if x is not None else ""))


def blocos_de(ferramenta: str, r: dict) -> list:
    """Conteúdo em blocos de linhas simples (sem tabela com cabeçalho de coluna)."""
    if ferramenta in ("leitura_cnis", "leitura_ppp"):
        cont = {}
        for v in r.get("estados", {}).values():
            cont[EST.get(v, v)] = cont.get(EST.get(v, v), 0) + 1
        return [("Resumo", [f"{r.get('total', 0)} pontos avaliados"] + [f"{k}: {n}" for k, n in cont.items()]),
                ("Ponto a ponto", [f"{c}: {EST.get(v, v)}" for c, v in r.get("estados", {}).items()])]
    if ferramenta == "ppp_analise":
        out = [("Períodos", [f"{p['periodo']}: " + (", ".join(f"{a['agente']} ({'falta especificar a substância' if a['situacao'] == 'falta_especificacao' else 'ok'})" for a in p["agentes"]) or "sem agente informado")
                             for p in r.get("periodos", [])])]
        ach = [f"Mudança de função não separada em {a['periodo']}" if a["tipo"] == "mudanca_de_funcao_nao_separada" else f"Intervalo sem registro entre {a.get('entre')}" for a in r.get("achados", [])]
        out.append(("Achados", ach or ["Sem achado nos períodos."]))
        ped = r.get("pedidos_ao_empregador") or []
        out.append(("Pontos a pedir ao empregador", [f"{len(ped)} ponto(s): " + ", ".join(ped)] if ped else ["Nenhum."]))
        return out
    if ferramenta == "prova_substituta":
        out = []
        for p in r.get("periodos", []):
            out.append((f"{p.get('inicio')} a {p.get('fim')}", [f"{x['rota']} {x['nome']}. Limite: {x['limite']}" for x in p.get("rotas", [])] or ["Período com PPP."]))
        out.append(("Observação", ["Nenhuma rota é garantida. A falta do PPP não encerra o caso."]))
        return out
    if ferramenta == "guia_empresa":
        return [(x["pergunta"], ["Não sei (não encontrado)" if x["resposta"] == "nao_sei" else x["resposta"]]) for x in r.get("itens", [])]
    if ferramenta == "auditoria_empresa":
        return [("Pontos", [f"{c}: {EST.get(v, v)}" for c, v in (r.get("estados") or {}).items()])]
    return [("Conteúdo", [f"{k}: {v}" for k, v in r.items()])]


def gerar(escritorio: str, titulo: str, aviso: str, blocos: list, rodape: dict, logo: bytes = None, cor: str = None) -> bytes:
    """Modelo Legal Design (o mesmo dos relatórios); o simples fica só como reserva."""
    try:
        import relatorio_pdf as _rel
        return _rel.gerar({"titulo": titulo, "aviso": aviso, "sem_ficha": True, "secoes": [{"titulo": sub, "paragrafos": [str(x) for x in linhas]} for sub, linhas in blocos]},
                          logo_png=logo, nome_marca=escritorio or "Aposentei!", faixa="Relatório técnico", emissao=str(rodape.get("data") or ""),
                          extra=f"Versão {rodape.get('versao')} · base normativa {rodape.get('base')} · código de integridade: {rodape.get('hash')}")
    except Exception:  # noqa: BLE001
        return _gerar_simples(escritorio, titulo, aviso, blocos, rodape, logo, cor)


def _gerar_simples(escritorio: str, titulo: str, aviso: str, blocos: list, rodape: dict, logo: bytes = None, cor: str = None) -> bytes:
    cor = cor or COR_PADRAO
    buf = BytesIO()
    st = getSampleStyleSheet()
    body = ParagraphStyle("b", parent=st["BodyText"], fontSize=10, leading=14)
    h2 = ParagraphStyle("h2", parent=st["Heading3"], textColor=rlc.HexColor(cor), spaceBefore=8, spaceAfter=2)
    nome = Paragraph(f"<font size=16 color='{cor}'><b>{_e(escritorio)}</b></font>", body)
    img = None
    if logo:
        try:  # logo inválida nunca derruba o PDF: segue sem logo; proporção preservada
            from reportlab.lib.utils import ImageReader
            w, h = ImageReader(BytesIO(logo)).getSize()
            img = RLImage(BytesIO(logo), width=40 * min(1.0, w / h) if h else 40, height=40 * min(1.0, h / w) if w else 40)
        except Exception:
            img = None
    head = Table([[img, nome]] if img else [[nome]], colWidths=[52, 430] if img else [482])
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, 0), 1.5, rlc.HexColor(cor))]))
    av = Table([[Paragraph(f"<b>{_e(aviso)}</b>", body)]], colWidths=[482])
    av.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1.2, rlc.HexColor("#B7791F")), ("BACKGROUND", (0, 0), (-1, -1), rlc.HexColor("#FFF8E6")),
                            ("LEFTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story = [head, Spacer(1, 10), Paragraph(f"<font size=14><b>{_e(titulo)}</b></font>", body), Spacer(1, 8), av, Spacer(1, 6)]
    for sub, linhas in blocos:
        story.append(Paragraph(_e(sub), h2))
        story += [Paragraph(_e(x), body) for x in linhas]

    def _foot(c, d):
        c.saveState()
        c.setFont("Helvetica", 7)
        c.setFillColor(rlc.HexColor("#555555"))
        c.drawString(18 * mm, 12 * mm, f"Versão {rodape.get('versao')} · base normativa {rodape.get('base')} · gerado em {rodape.get('data')}")
        c.drawString(18 * mm, 8 * mm, f"Código de integridade: {rodape.get('hash')}")
        c.drawRightString(192 * mm, 8 * mm, f"Página {d.page}")
        c.restoreState()

    try:
        _doc(buf, titulo, escritorio, story, _foot)
    except Exception:
        if not img:
            raise
        story[0] = Table([[nome]], colWidths=[482])  # logo corrompida: refaz sem logo
        buf = BytesIO()
        _doc(buf, titulo, escritorio, story, _foot)
    return buf.getvalue()


def _doc(buf, titulo, escritorio, story, foot):
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=22 * mm,
                      title=titulo, author=escritorio).build(story, onFirstPage=foot, onLaterPages=foot)
