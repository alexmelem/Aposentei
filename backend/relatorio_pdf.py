"""Relatório em PDF no estilo Aposentei! (dez/2026): faixa azul com a marca, título e subtítulo, cartão do cliente com
selo de status, números principais em destaque, cartão de pontos analisados com selos e barra de progresso,
cartões menores, próximos passos numerados, faixa amarela da prova documental e rodapé informativo."""
import os
from io import BytesIO
from html import escape as _e

from reportlab.lib import colors as C
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

# fontes com ✓ e ⚠ (DejaVu vai junto do código; sem ela, Helvetica)
_FD = os.path.join(os.path.dirname(__file__), "fonts")
try:
    pdfmetrics.registerFont(TTFont("Rel", os.path.join(_FD, "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("Rel-B", os.path.join(_FD, "DejaVuSans-Bold.ttf")))
    F, FB, OKC, ATC = "Rel", "Rel-B", "✓", "⚠"
except Exception:  # noqa: BLE001
    F, FB, OKC, ATC = "Helvetica", "Helvetica-Bold", "OK", "!"

AZUL, AZUL_V, TINTA, CINZA, FUNDO, BORDA = (C.HexColor(x) for x in ("#2340A8", "#2B5FD0", "#14213D", "#4A5568", "#F3F6FC", "#DCE3F0"))
AMARELO, AMARELO_T, LARANJA, VERDE, VERDE_T, VERMELHO = (C.HexColor(x) for x in ("#FBC531", "#3D2E00", "#E0A21B", "#8FDCA8", "#0F3D22", "#B42318"))
W = A4[0] - 72  # largura útil (margens de 36)
P = lambda n, **k: ParagraphStyle(n, fontName=k.pop("font", F), textColor=k.pop("cor", TINTA), **k)
ST = {"t": P("t", fontSize=22, leading=27, font=FB), "sub": P("sub", fontSize=11.5, leading=15, cor=CINZA),
      "b": P("b", fontSize=10, leading=14), "bb": P("bb", fontSize=10.5, leading=14, font=FB), "s": P("s", fontSize=8.5, leading=11.5, cor=CINZA),
      "h": P("h", fontSize=13, leading=17, font=FB), "kr": P("kr", fontSize=11, leading=14, font=FB),
      "kv1": P("kv1", fontSize=19, leading=23, font=FB, cor=AZUL_V), "kv2": P("kv2", fontSize=19, leading=23, font=FB, cor=LARANJA),
      "mr": P("mr", fontSize=9, leading=11.5, cor=CINZA), "mv": P("mv", fontSize=13, leading=16, font=FB),
      "marca": P("marca", fontSize=19, leading=22, font=FB, cor=C.white), "faixa": P("faixa", fontSize=9.5, leading=12, font=FB, cor=C.white, alignment=2),
      "cli": P("cli", fontSize=14, leading=18, font=FB), "selo": P("selo", fontSize=8.5, leading=10.5, font=FB, alignment=1),
      "rod": P("rod", fontSize=7.8, leading=10.5, cor=CINZA, alignment=1), "band": P("band", fontSize=10.5, leading=13, font=FB, cor=AMARELO_T, alignment=1)}
RODAPE = "Plataforma privada de apoio administrativo • Sem vínculo com o INSS • Fontes oficiais: gov.br/inss • Caráter estritamente informativo"


def _p(t, st="b"):
    return Paragraph(_e(str(t or "")).replace("\n", "<br/>"), ST[st])


def _card(conteudo, w=W, borda=BORDA, larg=1, fundo=C.white, pad=12):
    # uma linha por item: o cartão longo pode quebrar de página (cartão de uma célula maior que a página derruba o PDF)
    linhas = [[x] for x in conteudo] if isinstance(conteudo, list) and conteudo else [[conteudo]]
    t = Table(linhas, colWidths=[w], splitByRow=1)
    t.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), larg, borda), ("BACKGROUND", (0, 0), (-1, -1), fundo), ("ROUNDEDCORNERS", [8, 8, 8, 8]),
                           ("LEFTPADDING", (0, 0), (-1, -1), pad), ("RIGHTPADDING", (0, 0), (-1, -1), pad), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
                           ("TOPPADDING", (0, 0), (-1, 0), pad), ("BOTTOMPADDING", (0, -1), (-1, -1), pad)]))
    return t


def _selo(txt, fundo=AMARELO, cor=AMARELO_T, w=120):
    t = Table([[Paragraph(_e(txt), ParagraphStyle("sl", parent=ST["selo"], textColor=cor))]], colWidths=[w])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), fundo), ("ROUNDEDCORNERS", [5, 5, 5, 5]), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                           ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6)]))
    return t


def _linha(cels, larg, estilo=()):
    t = Table([cels], colWidths=larg)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                           ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0), *estilo]))
    return t


def _barra(pct, w, cor=AZUL_V, h=8):
    bw = max(4, w * min(100, max(0, pct)) / 100)
    t = Table([["", ""]], colWidths=[bw, max(1, w - bw)], rowHeights=[h])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), cor), ("BACKGROUND", (1, 0), (1, 0), C.HexColor("#E6EBF5")), ("ROUNDEDCORNERS", [4, 4, 4, 4])]))
    return t


def _mascara(cpf: str) -> str:
    d = "".join(c for c in str(cpf or "") if c.isdigit())
    return f"***.{d[3:6]}.{d[6:9]}-**" if len(d) == 11 else ""


def _marca_html(nome: str) -> str:
    if nome == "Aposentei!":  # “ei!” em amarelo, como na marca
        return "Aposent<font color='#FBC531'>ei!</font>"
    return _e(nome)


def _secao(titulo, itens, w=W):
    return _card([_p(titulo, "h"), Spacer(1, 6), *itens], w=w)


def gerar(r: dict, *, logo_png: bytes | None, nome_marca: str = "Aposentei!", cliente: str = "", doc_id: str = "", emissao: str = "", descricao: str = "",
          cpf: str = "", faixa: str = "", provas: bool = False) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=0, bottomMargin=34, title=r.get("titulo") or "Relatório")
    ach = r.get("achados") or []
    pend = sum(1 for a in ach if a.get("nivel") != "ok")
    # faixa azul de ponta a ponta
    logo = [Image(BytesIO(logo_png), width=34, height=34, kind="proportional")] if logo_png else []
    esq = _linha([*logo, Paragraph(_marca_html(nome_marca), ST["marca"])], ([44] if logo else []) + [220])
    topo = Table([[esq, Paragraph(_e((faixa or "Relatório para o cliente").upper()), ST["faixa"])]], colWidths=[W * 0.5 + 36, W * 0.5 + 36])
    topo.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), AZUL), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (-1, -1), 36),
                              ("RIGHTPADDING", (0, 0), (-1, -1), 36), ("TOPPADDING", (0, 0), (-1, -1), 18), ("BOTTOMPADDING", (0, 0), (-1, -1), 18)]))
    topo.hAlign = "CENTER"
    story = [topo, Spacer(1, 20), _p(r.get("titulo"), "t")]
    if descricao:
        story += [Spacer(1, 3), _p(descricao, "sub")]
    story.append(Spacer(1, 14))
    # cartão do cliente com selo de status
    meta = " • ".join(x for x in (f"CPF: {_mascara(cpf)}" if _mascara(cpf) else "", f"Data da análise: {emissao}" if emissao else "", f"Documento {doc_id}" if doc_id else "") if x)
    selo = _selo(f"Status: Concluído {OKC}", VERDE, VERDE_T, 130) if not pend else _selo(f"{ATC} {pend} {'ponto de atenção' if pend == 1 else 'pontos de atenção'}", w=150)
    esq_cli = [Paragraph(f"<font size='10'>CLIENTE:</font> {_e(cliente or '—')}", ST["cli"])] + ([Spacer(1, 3), _p(meta, "b")] if meta else [])
    story += [_card(_linha([esq_cli, selo], [W - 24 - 155, 155], [("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (1, 0), (1, 0), "RIGHT")])), Spacer(1, 12)]
    # números principais: os dois primeiros em destaque, os demais em cartões menores
    res = r.get("resumo") or []
    if res:
        big = [_card([_p(x["rotulo"], "kr"), Spacer(1, 4), _p(x["valor"], "kv1" if i == 0 else "kv2")], w=(W - 12) / 2 if len(res) > 1 else W) for i, x in enumerate(res[:2])]
        story += [_linha(big if len(big) == 2 else big, [(W - 12) / 2 + 12, (W - 12) / 2] if len(big) == 2 else [W], [("VALIGN", (0, 0), (-1, -1), "TOP")]), Spacer(1, 12)]
    # cartão dos pontos analisados (selos) + barra de progresso da regra
    cp = r.get("cumprimento") or {}
    barra_it = next((it for it in cp.get("itens") or [] if it.get("pct") is not None), None)
    if ach or barra_it:
        lin, iw = [_p("Pontos analisados e pendências", "h"), Spacer(1, 8)], W - 28
        for k, a in enumerate(ach[:14]):
            ok, erro = a.get("nivel") == "ok", a.get("nivel") == "erro"
            txt = str(a.get("texto") or "")
            cab, _, resto = txt.partition(". ")
            ic = Paragraph(f"<font color='{'#1E6B47' if ok else '#B42318' if erro else '#C27C00'}'>{OKC if ok else ATC}</font>", ST["h"])
            corpo = [Paragraph(_e(cab.rstrip(".")), ST["bb"])] + ([_p(resto, "b")] if resto else [])
            sl = _selo("Conferido", C.HexColor("#DDF5E5"), VERDE_T, 92) if ok else _selo("Pendência" if erro else "Atenção", w=92)
            if k:
                lin.append(Table([[""]], colWidths=[iw], rowHeights=[8], style=[("LINEABOVE", (0, 0), (-1, -1), 0.6, BORDA)]))
            lin.append(_linha([ic, corpo, sl], [22, iw - 22 - 100, 100], [("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (2, 0), (2, 0), "RIGHT")]))
        if len(ach) > 14:
            lin.append(_p(f"+ {len(ach) - 14} ponto(s) no detalhe abaixo.", "s"))
        if barra_it:
            lin += [Spacer(1, 12), _linha([Paragraph(_e(f"{barra_it['rotulo']}: {barra_it['tem']}"), ST["bb"]), Paragraph(_e(f"precisa {barra_it['precisa']}"), ParagraphStyle("pr", parent=ST["bb"], alignment=2))], [iw / 2, iw / 2]),
                    Spacer(1, 4), _barra(barra_it["pct"], iw), Spacer(1, 4),
                    Paragraph(f"<b>{int(round(min(100, barra_it['pct'])))}%</b> do necessário concluído", ST["b"])]
        story += [_card(lin, borda=AZUL_V, larg=1.4, pad=14), Spacer(1, 12)]
    if len(res) > 2:  # cartões menores, 3 por linha
        mini = [_card([_p(x["rotulo"], "mr"), Spacer(1, 2), _p(x["valor"], "mv")], w=(W - 20) / 3, borda=AZUL_V, pad=10) for x in res[2:]]
        for i in range(0, len(mini), 3):
            grupo = mini[i:i + 3] + [""] * (3 - len(mini[i:i + 3]))
            story += [_linha(grupo, [(W - 20) / 3 + 10, (W - 20) / 3 + 10, (W - 20) / 3], [("VALIGN", (0, 0), (-1, -1), "TOP")]), Spacer(1, 10)]
        story.append(Spacer(1, 2))
    for b in r.get("blocos") or []:
        if b.get("titulo") == "Resumo executivo" and res:
            continue
        story += [_secao(b["titulo"], [Paragraph(f"<b>{_e(x['rotulo'])}</b><br/>{_e(str(x['valor']))}", ST["b"]) for x in b.get("itens") or []]), Spacer(1, 12)]
    for sc in r.get("secoes") or []:  # texto corrido (parecer, relatório livre): cada seção num cartão
        pars = [x for x in sc.get("paragrafos") or [] if str(x).strip()]
        if pars:
            story += [_secao(sc.get("titulo") or "", [_p(str(x)) for x in pars]), Spacer(1, 12)]
    if cp.get("itens"):  # regra mais vantajosa: carência, tempo e idade (tem x precisa) e o valor
        valor = f"R$ {cp['valor']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " por mês" if cp.get("valor") else "valor pelo fator previdenciário"
        lin = [Paragraph(f"<b>{_e(cp.get('regra') or '')}</b> — {valor}" + (f" ({cp['percentual']}% da média)" if cp.get("percentual") is not None else "") + f" · {_e(cp.get('data') or '')}", ST["b"])]
        for it in cp["itens"]:
            lin += [Spacer(1, 6), Paragraph(f"<font color='{'#1E6B47' if it['ok'] else '#C27C00'}'><b>{OKC + ' cumprido' if it['ok'] else ATC + ' falta'}</b></font> <b>{_e(it['rotulo'])}</b>: tem {_e(it['tem'])} · precisa {_e(it['precisa'])}", ST["b"]),
                    Spacer(1, 3), _barra(it["pct"], W - 24, VERDE_T if it["ok"] else LARANJA)]
        story += [_secao("A regra mais vantajosa", lin), Spacer(1, 12)]
    ra = r.get("regras_analise") or []
    if ra:  # todas as regras analisadas: quadro geral + o que falta em cada requisito
        story += [KeepTogether([_quadro_regras(ra)]), Spacer(1, 12)] + [x for g in (_regra_card(x) for x in ra) for x in (g, Spacer(1, 8))] + [Spacer(1, 4)]
    if r.get("ltcat"):
        story += [_ltcat(r["ltcat"]), Spacer(1, 12)]
    if r.get("criterios"):
        story += [_criterios(r["criterios"]), Spacer(1, 12)]
    graf = r.get("grafico") or []
    if graf:
        story += [KeepTogether([_comparar(graf, (r.get("cumprimento") or {}).get("regra"))]), Spacer(1, 12)]
    tab = r.get("tabela") or {}
    if tab.get("linhas"):
        cols = tab["colunas"]
        dados = [[Paragraph(_e(str(c)), ParagraphStyle("th", parent=ST["bb"], textColor=C.white, fontSize=9)) for c in cols]] + \
                [[Paragraph(_e(str(c)), ParagraphStyle("td", parent=ST["b"], fontSize=9)) for c in ln] for ln in tab["linhas"][:300]]
        t = Table(dados, colWidths=[W / len(cols)] * len(cols), repeatRows=1)
        t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), AZUL), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [C.white, FUNDO]), ("GRID", (0, 0), (-1, -1), 0.4, BORDA),
                               ("VALIGN", (0, 0), (-1, -1), "TOP")]))
        story += [_p(tab.get("titulo") or "Detalhe", "h"), Spacer(1, 6), t, Spacer(1, 12)]
    rot = r.get("roteiro") or []
    if rot:
        story += [(_secao("Próximos passos recomendados", [Paragraph(f"<b>{i}.</b> " + (f"<b>{_e(p.get('onde'))}</b> — " if p.get("onde") else "") + _e(p.get("texto") or ""), ST["b"])
                                                                         for i, p in enumerate(rot, 1)])), Spacer(1, 12)]
    if r.get("texto"):
        story += [_secao("Texto pronto", [_p(r["texto"])]), Spacer(1, 12)]
    if r.get("documentos_enviados"):
        story += [_secao("Documentos na pasta do cliente (já analisados)", [_p(f"{OKC} {n} — já está na pasta, não precisa enviar de novo") for n in r["documentos_enviados"]]), Spacer(1, 12)]
    if provas:
        story += [_card(Paragraph(f"{OKC} Prova documental indicada página por página nos anexos deste PDF", ST["band"]), fundo=AMARELO, borda=AMARELO, pad=9), Spacer(1, 12)]
    rod = ([f"Base normativa: {'; '.join(r['base_legal'])}."] if r.get("base_legal") else []) + ([r["aviso"]] if r.get("aviso") else [])
    story += [_p(x, "s") for x in rod] + [Spacer(1, 8), Paragraph(_e(RODAPE), ST["rod"]),
                                         Paragraph(_e(f"{nome_marca} · gerado em {emissao}" + (f" · {doc_id}" if doc_id else "")), ST["rod"])]

    def _fundo(cv, _doc):  # fundo azul-claro da página, como no modelo
        cv.saveState()
        cv.setFillColor(FUNDO)
        cv.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
        cv.restoreState()
    doc.build(story, onFirstPage=_fundo, onLaterPages=_fundo)
    return buf.getvalue()


def _pct_regra(x) -> int:
    its = x.get("itens") or []
    return 100 if x.get("cumpre") else (min(i["pct"] for i in its) if its else 0)


def _quadro_regras(ra):
    """Quadro geral: uma barra por regra (quanto já tem do requisito mais distante) e o selo cumpre/falta."""
    iw = W - 24
    lin = [_p("Todas as regras analisadas", "h"), _p(f"{sum(1 for x in ra if x['cumpre'])} de {len(ra)} regra(s) cumprida(s) hoje. A barra mostra quanto já tem do requisito que mais falta.", "s"), Spacer(1, 6)]
    for x in ra:
        pc = _pct_regra(x)
        sl = _selo(f"{OKC} Cumpre", C.HexColor("#DDF5E5"), VERDE_T, 80) if x["cumpre"] else _selo(f"{pc}%", w=80)
        lin += [_linha([Paragraph(f"<b>{_e(x['regra'])}</b> <font color='#4A5568'>· {_e(x['quando'])}</font>", ST["b"]), sl], [iw - 86, 86], [("ALIGN", (1, 0), (1, 0), "RIGHT")]),
                Spacer(1, 3), _barra(pc, iw, VERDE_T if x["cumpre"] else AZUL_V, 7), Spacer(1, 7)]
    return _card(lin)


def _regra_card(x):
    iw = W - 24
    lin = [_linha([Paragraph(f"<b>{_e(x['regra'])}</b>", ST["h"]), _selo(f"{OKC} Cumprida" if x["cumpre"] else f"{ATC} Não cumprida hoje",
                                                                           C.HexColor("#DDF5E5") if x["cumpre"] else AMARELO, VERDE_T if x["cumpre"] else AMARELO_T, 130)],
                  [iw - 136, 136], [("ALIGN", (1, 0), (1, 0), "RIGHT")])]
    lin += [_p(x["quando"].capitalize() + (f" · Base legal: {x['artigo']}" if x.get("artigo") else ""), "s"), Spacer(1, 4)]
    if x.get("media_texto"):  # média dos salários usada nesta regra, percentual e valor
        val = (f"R$ {x['valor']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " por mês") if x.get("valor") else "valor pelo fator previdenciário"
        pc = f"{str(x['percentual']).replace('.', ',')}%" + (f" (fator {str(x['fator']).replace('.', ',')})" if x.get("fator") else "") if x.get("percentual") is not None else ""
        cel = lambda r_, v_: [_p(r_, "mr"), Paragraph(_e(v_), ST["bb"])]
        t = _linha([cel("Média usada", x["media_texto"]), cel("Percentual", pc or "—"), cel("Valor estimado", val)], [iw * 0.5, iw * 0.2, iw * 0.3], [("VALIGN", (0, 0), (-1, -1), "TOP"),
                   ("BACKGROUND", (0, 0), (-1, -1), FUNDO), ("LEFTPADDING", (0, 0), (-1, -1), 6), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)])
        lin += [t, Spacer(1, 6)]
    if x.get("nao_cumpridos"):  # o que não foi cumprido, com o artigo
        lin += [Paragraph("<font color='#B42318'><b>Não cumprido:</b></font> " + _e("; ".join(x["nao_cumpridos"])) + ".", ST["b"]), Spacer(1, 4)]
    for it in x.get("itens") or []:
        lin += [Paragraph(f"<font color='{'#1E6B47' if it['ok'] else '#C27C00'}'><b>{OKC if it['ok'] else ATC}</b></font> <b>{_e(it['rotulo'])}</b>: tem {_e(it['tem'])} · precisa {_e(it['precisa'])}"
                          + (f" · <font color='#B45309'><b>falta {_e(it['falta'])}</b></font>" if not it["ok"] and it.get("falta") else "")
                          + (f" <font color='#4A5568'>({_e(it['artigo'])})</font>" if it.get("artigo") else ""), ST["b"]),
                Spacer(1, 2), _barra(it["pct"], iw, VERDE_T if it["ok"] else LARANJA, 6), Spacer(1, 4)]
    return KeepTogether([_card(lin, pad=10)])


def _ltcat(l):
    """Análise do LTCAT: favorável ou prejudicial ao tempo especial, por quê e com qual base legal."""
    ef = l.get("efeito") or "Não analisado"
    fundo, cor = (C.HexColor("#DDF5E5"), VERDE_T) if ef == "Favorável" else (C.HexColor("#FDE2E1"), VERMELHO) if ef == "Prejudicial" else (AMARELO, AMARELO_T)
    iw = W - 24
    lin = [_linha([_p("LTCAT (laudo técnico das condições ambientais)", "h"), _selo(f"{ef} ao tempo especial", fundo, cor, 170)], [iw - 176, 176], [("ALIGN", (1, 0), (1, 0), "RIGHT")])]
    if l.get("motivo"):
        lin += [Spacer(1, 4), Paragraph(f"<b>Por quê:</b> {_e(l['motivo'])}", ST["b"])]
    if l.get("base_legal"):
        lin += [Spacer(1, 3), Paragraph(f"<b>Base legal:</b> {_e(l['base_legal'])}", ST["b"])]
    for pt in l.get("pontos") or []:
        fav = pt.get("favoravel")
        lin += [Spacer(1, 3), Paragraph(f"<font color='{'#1E6B47' if fav else '#B42318' if fav is False else '#C27C00'}'><b>{OKC if fav else ATC}</b></font> {_e(pt.get('texto') or '')}"
                                        + (f" <font color='#4A5568'>({_e(pt['base_legal'])})</font>" if pt.get("base_legal") else ""), ST["b"])]
    return KeepTogether([_card(lin, borda=AZUL_V, larg=1.4)])


def _criterios(cs):
    """Critérios analisados: barra com favoráveis, desfavoráveis e não verificados + cada critério com o selo e a base legal."""
    iw = W - 24
    fav, des = sum(1 for c in cs if c.get("favoravel") is True), sum(1 for c in cs if c.get("favoravel") is False)
    nv = len(cs) - fav - des
    larg = [max(1, iw * n / max(1, len(cs))) for n in (fav, des, nv)]
    bar = Table([["", "", ""]], colWidths=larg, rowHeights=[10])
    bar.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), VERDE_T), ("BACKGROUND", (1, 0), (1, 0), VERMELHO), ("BACKGROUND", (2, 0), (2, 0), C.HexColor("#C9D2E3"))]))
    lin = [_p("Critérios analisados", "h"), _p(f"{fav} favorável(is) · {des} desfavorável(is) · {nv} não verificado(s)", "s"), Spacer(1, 4), bar, Spacer(1, 8)]
    for c in cs:
        f = c.get("favoravel")
        sl = _selo("Favorável", C.HexColor("#DDF5E5"), VERDE_T, 96) if f else _selo("Desfavorável", C.HexColor("#FDE2E1"), VERMELHO, 96) if f is False else _selo("Não verificado", C.HexColor("#E6EBF5"), CINZA, 96)
        corpo = [Paragraph(f"<b>{_e(c.get('criterio') or '')}</b>", ST["b"]), _p(c.get("resposta") or "", "b")] + ([_p(c["base_legal"], "s")] if c.get("base_legal") else [])
        lin += [_linha([corpo, sl], [iw - 102, 102], [("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (1, 0), (1, 0), "RIGHT")]),
                Table([[""]], colWidths=[iw], rowHeights=[8], style=[("LINEBELOW", (0, 0), (-1, -1), 0.5, BORDA)]), Spacer(1, 4)]
    return _card(lin)


def _meses_ate(data: str) -> int:
    """Meses de espera até a data da regra (0 = já cumpre)."""
    import datetime as _dtm
    try:
        d, m, a = (int(x) for x in str(data).split("/"))
    except (TypeError, ValueError):
        return 0
    h = _dtm.date.today()
    return max(0, (a - h.year) * 12 + (m - h.month) - (1 if d < h.day and (a, m) == (h.year, h.month) else 0))


def _comparar(graf, melhor_nome=None):
    """Lado a lado: à esquerda quando cada regra cumpre (barra menor = chega antes), à direita o valor por mês; a melhor em destaque."""
    iw = W - 24
    mx_v = max([g["valor"] for g in graf] + [1])
    mx_t = max([_meses_ate(g.get("data")) for g in graf] + [1])
    i_best = next((i for i, g in enumerate(graf) if g["regra"] == melhor_nome), max(range(len(graf)), key=lambda i: graf[i]["valor"]))
    cw = [iw * 0.34, iw * 0.33, iw * 0.33]
    hd = ParagraphStyle("hd", parent=ST["s"], fontName=FB, textColor=TINTA)
    linhas = [[Paragraph("Regra", hd), Paragraph("Quando cumpre (barra menor = chega antes)", hd), Paragraph("Valor por mês", hd)]]
    est = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (0, 0), (-1, 0), 0.8, BORDA), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
           ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4)]
    for i, g in enumerate(graf, 1):
        best = i - 1 == i_best
        mt = _meses_ate(g.get("data"))
        valor = f"R$ {g['valor']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        nome = Paragraph(("<font color='#3D2E00'><b>★ MELHOR</b></font><br/>" if best else "") + f"<b>{_e(g['regra'])}</b>", ST["b"])
        tempo = [Paragraph(f"<b>{_e(g.get('data') or '')}</b>" + (f" · {mt // 12}a {mt % 12}m" if mt else " · já"), ST["s"]),
                 _barra(100 * mt / mx_t if mt else 2, cw[1] - 10, AMARELO if best else C.HexColor("#8DA2D8"), 7)]
        val = [Paragraph(f"<b>{valor}</b> · {str(g.get('percentual') or '').replace('.', ',')}%", ST["s"]), _barra(100 * g["valor"] / mx_v, cw[2] - 10, AMARELO if best else AZUL_V, 7)]
        linhas.append([nome, tempo, val])
        if best:
            est += [("BACKGROUND", (0, i), (-1, i), C.HexColor("#FFF6D6")), ("BOX", (0, i), (-1, i), 1.2, AMARELO)]
    t = Table(linhas, colWidths=cw)
    t.setStyle(TableStyle(est))
    return _card([_p("Compare as regras: data e valor lado a lado", "h"), _p("A linha em amarelo é a regra mais vantajosa (maior valor; no empate, a que chega antes).", "s"), Spacer(1, 6), t])
