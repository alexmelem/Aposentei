"""Relatório em PDF no padrão de documento técnico: faixa escura com marca e selo, ficha de identificação,
resumo em grade com borda de destaque, seções com cabeçalho, passo a passo numerado e rodapé com base legal."""
from io import BytesIO
from html import escape as _e

from reportlab.lib import colors as C
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

TINTA, ESCURO, CREME, REGUA, DEST, CLARO, OK, ALERTA = (C.HexColor(x) for x in ("#1F1F1F", "#1E2F55", "#F4F8F8", "#D9E3E6", "#24396B", "#EEF3F4", "#1E6B47", "#8A5A00"))
W = A4[0] - 80  # largura útil (margens de 40)
P = lambda n, **k: ParagraphStyle(n, fontName=k.pop("font", "Helvetica"), textColor=k.pop("cor", TINTA), **k)
ST = {"t": P("t", fontSize=20, leading=25, font="Helvetica-Bold"), "sub": P("sub", fontSize=11, leading=15, cor=C.HexColor("#4A4F55")),
      "b": P("b", fontSize=10.5, leading=15), "bb": P("bb", fontSize=10.5, leading=15, font="Helvetica-Bold"),
      "h": P("h", fontSize=12.5, leading=16, font="Helvetica-Bold"), "kr": P("kr", fontSize=9.5, leading=12, cor=C.HexColor("#4A4F55")),
      "kv": P("kv", fontSize=13, leading=16, font="Helvetica-Bold"), "w": P("w", fontSize=15, leading=18, font="Helvetica-Bold", cor=C.white),
      "ws": P("ws", fontSize=9.5, leading=12, cor=C.HexColor("#D9DCE0")), "sel": P("sel", fontSize=9, leading=11, font="Helvetica-Bold", cor=C.white),
      "s": P("s", fontSize=8.5, leading=12, cor=C.HexColor("#4A4F55"))}


def _p(t, st="b"):
    return Paragraph(_e(str(t or "")).replace("\n", "<br/>"), ST[st])


def _caixa(conteudo, borda=REGUA, fundo=C.white, w=W, pad=10, larg=1):
    t = Table([[conteudo]], colWidths=[w])
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), larg, borda), ("BACKGROUND", (0, 0), (-1, -1), fundo),
                           ("LEFTPADDING", (0, 0), (-1, -1), pad), ("RIGHTPADDING", (0, 0), (-1, -1), pad), ("TOPPADDING", (0, 0), (-1, -1), pad), ("BOTTOMPADDING", (0, 0), (-1, -1), pad)]))
    return t


def gerar(r: dict, *, logo_png: bytes | None, nome_marca: str = "Aposentei!", cliente: str = "", doc_id: str = "", emissao: str = "", descricao: str = "") -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=40, rightMargin=40, topMargin=36, bottomMargin=40, title=r.get("titulo") or "Relatório")
    pend = sum(1 for a in r.get("achados") or [] if a.get("nivel") != "ok")
    # faixa escura com marca e selo
    marca = [Image(BytesIO(logo_png), width=30, height=30, kind="proportional")] if logo_png else []
    esq = Table([[*marca, [_p(nome_marca, "w"), _p("Relatório para o cliente", "ws")]]], colWidths=([38] if marca else []) + [260])
    esq.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
    selo = _caixa(_p("✓ ANÁLISE CONCLUÍDA" if not pend else f"{pend} {'PONTO' if pend == 1 else 'PONTOS'} DE ATENÇÃO", "sel"), borda=C.HexColor("#5A6068"), fundo=ESCURO, w=150, pad=5)
    topo = Table([[esq, selo]], colWidths=[W - 170, 170])
    topo.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), ESCURO), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ALIGN", (1, 0), (1, 0), "RIGHT"),
                              ("LEFTPADDING", (0, 0), (-1, -1), 14), ("RIGHTPADDING", (0, 0), (-1, -1), 14), ("TOPPADDING", (0, 0), (-1, -1), 12), ("BOTTOMPADDING", (0, 0), (-1, -1), 12)]))
    story = [topo, Spacer(1, 16), _p(r.get("titulo"), "t")]
    if descricao:
        story += [Spacer(1, 4), _p(descricao, "sub")]
    story.append(Spacer(1, 12))
    # ficha de identificação
    ficha = [x for x in (("Cliente", cliente), ("Emissão", emissao), ("Documento", doc_id), ("Situação", "Pronto para seguir" if not pend else f"{pend} {'ponto pede' if pend == 1 else 'pontos pedem'} atenção")) if x[1]]
    linhas = [[Paragraph(f"<b>{_e(a)}:</b> {_e(b)}", ST["b"]) for a, b in ficha[i:i + 2]] + ([""] if len(ficha[i:i + 2]) == 1 else []) for i in range(0, len(ficha), 2)]
    if linhas:
        t = Table(linhas, colWidths=[W / 2 - 10, W / 2 - 10])
        t.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
        story += [_caixa(t), Spacer(1, 14)]
    # resumo em grade 2 colunas, com borda de destaque
    res = r.get("resumo") or []
    if res:
        cel = [_caixa([_p(x["rotulo"], "kr"), _p(x["valor"], "kv")], w=W / 2 - 22, pad=8) for x in res]
        grade = Table([cel[i:i + 2] + ([""] if len(cel[i:i + 2]) == 1 else []) for i in range(0, len(cel), 2)], colWidths=[W / 2 - 12, W / 2 - 12])
        grade.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 6), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story += [_caixa([_p("RESUMO DO RESULTADO", "h"), Spacer(1, 6), grade], borda=DEST, larg=2, pad=12), Spacer(1, 14)]
    # achados
    ach = r.get("achados") or []
    if ach:
        itens = [Paragraph(f"<font color='{'#1E6B47' if a.get('nivel') == 'ok' else '#B42318' if a.get('nivel') == 'erro' else '#8A5A00'}'><b>{'✓' if a.get('nivel') == 'ok' else '!'}</b></font>  {_e(a.get('texto') or '')}", ST["b"]) for a in ach]
        story += [_secao("O que encontramos", itens), Spacer(1, 12)]
    for b in r.get("blocos") or []:
        if b.get("titulo") == "Resumo executivo" and res:
            continue
        story += [_secao(b["titulo"], [Paragraph(f"<b>{_e(x['rotulo'])}</b><br/>{_e(str(x['valor']))}", ST["b"]) for x in b.get("itens") or []]), Spacer(1, 12)]
    cp = r.get("cumprimento")
    if cp and cp.get("itens"):  # regra mais vantajosa: carência, tempo e idade (tem x precisa) e o valor
        valor = f"R$ {cp['valor']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " por mês" if cp.get("valor") else "valor pelo fator previdenciário"
        lin = [Paragraph(f"<b>{_e(cp['regra'])}</b> — {valor}" + (f" ({cp['percentual']}% da média)" if cp.get("percentual") is not None else "") + f" · {_e(cp['data'])}", ST["b"])]
        for it in cp["itens"]:
            cor = OK if it["ok"] else ALERTA
            bw = max(6, (W - 40) * it["pct"] / 100)
            barra = Table([["", ""]], colWidths=[bw, max(1, W - 40 - bw)], rowHeights=[9])
            barra.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), cor), ("BACKGROUND", (1, 0), (1, 0), CREME)]))
            lin += [Paragraph(f"<font color='{'#1E6B47' if it['ok'] else '#8A5A00'}'><b>{'✓ cumprido' if it['ok'] else '! falta'}</b></font> <b>{_e(it['rotulo'])}</b>: tem {_e(it['tem'])} · precisa {_e(it['precisa'])}", ST["b"]), barra]
        story += [_secao("A regra mais vantajosa para você", lin), Spacer(1, 12)]
    graf = r.get("grafico") or []
    if graf:  # comparação das regras: uma barra por regra, com data e valor
        mx = max([g["valor"] for g in graf] + [1])
        i_maior = max(range(len(graf)), key=lambda i: graf[i]["valor"])
        lin = []
        for i, g in enumerate(graf):
            cor = DEST if i == 0 else C.HexColor("#E9B23C") if i == i_maior else C.HexColor("#4F8C8A")
            bw = max(8, (W - 40) * g["valor"] / mx)
            barra = Table([["", ""]], colWidths=[bw, max(1, W - 40 - bw)], rowHeights=[9])
            barra.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), cor), ("BACKGROUND", (1, 0), (1, 0), CREME)]))
            selo = " · chega antes" if i == 0 else ""
            selo += " · maior valor" if i == i_maior else ""
            valor = f"R$ {g['valor']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
            lin.append(Paragraph(f"<b>{_e(g['regra'])}</b> — {_e(g['data'])}: <b>{valor} por mês</b> ({g['percentual']}% da média){_e(selo)}", ST["b"]))
            lin.append(barra)
        story += [_secao("Compare as regras", lin), Spacer(1, 12)]
    tab = r.get("tabela") or {}
    if tab.get("linhas"):
        cols = tab["colunas"]
        dados = [[_p(c, "bb") for c in cols]] + [[_p(c) for c in ln] for ln in tab["linhas"][:300]]
        t = Table(dados, colWidths=[W / len(cols)] * len(cols), repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), CLARO), ("GRID", (0, 0), (-1, -1), 0.5, REGUA), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story += [_p(tab.get("titulo") or "Detalhe", "h"), Spacer(1, 6), t, Spacer(1, 12)]
    rot = r.get("roteiro") or []
    if rot:
        story += [_secao("Passo a passo de aplicação", [Paragraph(f"<b>{i}. {_e(p.get('onde') or '')}</b> — {_e(p.get('texto') or '')}", ST["b"]) for i, p in enumerate(rot, 1)]), Spacer(1, 12)]
    if r.get("texto"):
        story += [_secao("Texto pronto", [_p(r["texto"])]), Spacer(1, 12)]
    rod = ([f"Base normativa: {'; '.join(r['base_legal'])}."] if r.get("base_legal") else []) + ([r["aviso"]] if r.get("aviso") else [])
    story += [Table([[""]], colWidths=[W], style=[("LINEABOVE", (0, 0), (-1, -1), 0.8, REGUA)])] + [_p(x, "s") for x in rod] + \
             [Spacer(1, 6), _caixa(_p(f"{nome_marca} · relatório gerado em {emissao}" + (f" · {doc_id}" if doc_id else ""), "s"), fundo=CREME, w=W, pad=6)]
    doc.build(story)
    return buf.getvalue()


def _secao(titulo, itens):
    t = Table([[_p(titulo, "h")]] + [[x] for x in itens], colWidths=[W])
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, REGUA), ("BACKGROUND", (0, 0), (-1, 0), CLARO), ("LINEBELOW", (0, 0), (-1, 0), 1, REGUA),
                           ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    t.repeatRows = 1  # cabeçalho da seção se repete na quebra de página
    return t if len(itens) > 3 else KeepTogether([t])
