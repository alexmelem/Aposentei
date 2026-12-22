"""Relatório em PDF no modelo “Dossiê Visual” (Legal Design): cabeçalho azul-marinho com a marca em dourado, título com serifa,
ficha do titular em três colunas, seções numeradas (painel executivo com indicadores, linha do tempo, matriz de elegibilidade
por regra, auditoria de provas com fundamentação legal, fluxograma de regularização) e nota legal; rodapé com página x de y."""
import os
from io import BytesIO
import re as _re_q
from html import escape as _esc


def _e(t, quote=True):
    """Escapa o texto e abre ponto de quebra depois de “/” entre palavras (evita palavra cortada no meio: “Contra-tantes”)."""
    return _re_q.sub(r"(?<=[A-Za-zÀ-ú)])/(?=[A-Za-zÀ-ú(])", "/ ", _esc(str(t), quote=quote))

from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.lib import colors as C
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as _canvas
from reportlab.platypus import Image, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

_FD = os.path.join(os.path.dirname(__file__), "fonts")
try:
    pdfmetrics.registerFont(TTFont("Rel", os.path.join(_FD, "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("Rel-B", os.path.join(_FD, "DejaVuSans-Bold.ttf")))
    F, FB, OKC, ATC = "Rel", "Rel-B", "✓", "⚠"
    from reportlab.lib.fonts import addMapping
    for _b, _i, _n in ((0, 0, "Rel"), (1, 0, "Rel-B"), (0, 1, "Rel"), (1, 1, "Rel-B")):  # <b> e <i> no texto usam as fontes certas
        addMapping("Rel", _b, _i, _n)
except Exception:  # noqa: BLE001
    F, FB, OKC, ATC = "Helvetica", "Helvetica-Bold", "OK", "!"
try:
    pdfmetrics.registerFont(TTFont("Ser", os.path.join(_FD, "LiberationSerif-Regular.ttf")))
    pdfmetrics.registerFont(TTFont("Ser-B", os.path.join(_FD, "LiberationSerif-Bold.ttf")))
    FS, FSB = "Ser", "Ser-B"
except Exception:  # noqa: BLE001
    FS, FSB = "Times-Roman", "Times-Bold"

H = C.HexColor
# paleta do app (a mesma das telas): azul do relatório, amarelo da marca, azul-vivo dos valores, âmbar das datas
# modelo “Legal Design”: topo grafite com filete dourado, papel creme, cartões brancos arredondados e selos cheios (verde, ocre, vermelho)
# tons do logo do Aposentei! em versão suave: ouro claro sobre grafite azulado
MARINHO, OURO, OURO_C, PAPEL, LINHA, TINTA, CINZA = H("#3A4350"), H("#C7A44E"), H("#E2C878"), H("#FBFAF6"), H("#E7E2D6"), H("#2E3440"), H("#666B73")
VERDE, LARANJA, VERMELHO, MARROM = H("#5B7B65"), H("#C4913F"), H("#BE5F58"), H("#7D8CA3")
VERDE_C, LARANJA_C, VERMELHO_C, NEUTRO_C = H("#E6EDE7"), H("#F4EAD8"), H("#F5E3E0"), H("#ECE9E3")
BEGE, TOPO, CABT = H("#FBF5E3"), H("#4A5462"), H("#F4F1E8")
RAIO = [6, 6, 6, 6]
# nomes antigos (usados por quem importa o módulo)
AZUL, AZUL_V, FUNDO, BORDA, AMARELO, AMARELO_T, VERDE_T = MARINHO, MARINHO, PAPEL, LINHA, OURO_C, MARINHO, VERDE
W = A4[0] - 64  # margens de 32
P = lambda n, **k: ParagraphStyle(n, fontName=k.pop("font", F), textColor=k.pop("cor", TINTA), splitLongWords=0, **k)  # noqa: E731  # nunca parte a palavra no meio
ST = {"t": P("t", fontSize=21, leading=25, font=FB, cor=C.white), "sub": P("sub", fontSize=9.5, leading=13, cor=H("#EFEAE0")),
      "marca": P("marca", fontSize=8.5, leading=12, font=FB, cor=OURO_C), "ref": P("ref", fontSize=7.5, leading=10, cor=H("#EFEAE0"), alignment=2),
      "fl": P("fl", fontSize=6.8, leading=9, font=FB, cor=OURO_C), "fv": P("fv", fontSize=9, leading=12, cor=C.white),
      "sec": P("sec", fontSize=13.5, leading=17, font=FB), "secr": P("secr", fontSize=7, leading=9, font=FB, cor=OURO, alignment=2),
      "b": P("b", fontSize=8.6, leading=11.6), "bb": P("bb", fontSize=8.8, leading=11.6, font=FB), "s": P("s", fontSize=7.6, leading=10, cor=CINZA),
      "kl": P("kl", fontSize=7, leading=9, font=FB, cor=TINTA), "kv": P("kv", fontSize=14, leading=17, font=FB, cor=TINTA),
      "kn": P("kn", fontSize=7.2, leading=9.4, cor=CINZA), "pt": P("pt", fontSize=15, leading=19, font=FB, cor=TINTA), "pts": P("pts", fontSize=9, leading=12, cor=CINZA),
      "sect": P("sect", fontSize=11.5, leading=14, font=FB, cor=TINTA), "fn": P("fn", fontSize=13, leading=16, font=FB, cor=TINTA),
      "stl": P("stl", fontSize=7.4, leading=9.5, font=FB, cor=TINTA), "stv": P("stv", fontSize=14, leading=17, font=FB, cor=TINTA), "th": P("th", fontSize=7.4, leading=9.5, font=FB, cor=TINTA),
      "pill": P("pill", fontSize=7, leading=9, font=FB, alignment=1), "h": P("h", fontSize=10.5, leading=13, font=FB),
      "num": P("num", fontSize=12, leading=15, font=FB, cor=C.white, alignment=1), "rod": P("rod", fontSize=7, leading=9, cor=CINZA),
      "nota": P("nota", fontSize=7.6, leading=10.5, cor=TINTA)}
TOM = {"ok": (VERDE, VERDE_C), "alerta": (LARANJA, LARANJA_C), "erro": (VERMELHO, VERMELHO_C), "neutro": (CINZA, NEUTRO_C)}


def _p(t, st="b"):
    return Paragraph(_e(str(t or "")).replace("\n", "<br/>"), ST[st])


def _tab(linhas, larg, estilo=(), **kw):
    t = Table(linhas, colWidths=larg, **kw)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                           ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0), *estilo]))
    return t


def _linha(cels, larg, estilo=()):
    return _tab([cels], larg, [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), *estilo])


def _card(conteudo, w=W, borda=LINHA, larg=0.8, fundo=C.white, pad=10):
    linhas = [[x] for x in conteudo] if isinstance(conteudo, list) and conteudo else [[conteudo]]
    return _tab(linhas, [w], [("BOX", (0, 0), (-1, -1), larg, borda), ("BACKGROUND", (0, 0), (-1, -1), fundo), ("LEFTPADDING", (0, 0), (-1, -1), pad),
                               ("RIGHTPADDING", (0, 0), (-1, -1), pad), ("TOPPADDING", (0, 0), (-1, 0), pad), ("BOTTOMPADDING", (0, -1), (-1, -1), pad)], splitByRow=1, cornerRadii=RAIO)


def _pill(txt, tom="neutro", w=78):
    """Selo: a fonte diminui até a maior palavra caber na largura (nada de uma letra sozinha na linha de baixo)."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    cor, fundo = TOM.get(tom, TOM["neutro"])
    t = str(txt).upper()
    st = ST["pill"]
    fs = st.fontSize
    maior = max(t.split() or [t], key=lambda x: stringWidth(x, st.fontName, fs))
    while fs > 5 and stringWidth(maior, st.fontName, fs) > w - 7:
        fs -= 0.3
    return _tab([[Paragraph(_e(t), ParagraphStyle("pl", parent=st, textColor=C.white, fontSize=fs, leading=fs + 2.2))]], [w],
                [("BACKGROUND", (0, 0), (-1, -1), cor), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                 ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3)], cornerRadii=[3, 3, 3, 3])


def _selo(txt, fundo=OURO_C, cor=MARINHO, w=120):  # compatibilidade
    return _tab([[Paragraph(_e(txt), ParagraphStyle("sl", parent=ST["pill"], textColor=cor))]], [w], [("BACKGROUND", (0, 0), (-1, -1), fundo), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)])


def _barra(pct, w, cor=MARINHO, h=6):
    bw = max(3, w * min(100, max(0, pct)) / 100)
    return _tab([["", ""]], [bw, max(1, w - bw)], [("BACKGROUND", (0, 0), (0, 0), cor), ("BACKGROUND", (1, 0), (1, 0), NEUTRO_C)], rowHeights=[h])


def _mascara(cpf: str) -> str:
    """CPF do titular formatado (vem do cadastro ou do CNIS lido)."""
    d = "".join(c for c in str(cpf or "") if c.isdigit())
    return f"{d[:3]}.{d[3:6]}.{d[6:9]}-{d[9:]}" if len(d) == 11 else ""


def _espaco(txt: str) -> str:  # rótulo em versalete espaçado, como no modelo
    return _e(str(txt).upper())


class _Sec:
    """Numeração das seções (1., 2., 3. …) na ordem em que aparecem."""
    def __init__(self):
        self.n = 0

    def __call__(self, titulo, rotulo=""):
        import re as _re
        romano = bool(_re.match(r"^[IVX]+\s*[–-]", str(titulo)))  # parecer: “I – Relatório” já vem numerado
        if not romano:
            self.n += 1
        from reportlab.pdfbase.pdfmetrics import stringWidth
        from reportlab.platypus import CondPageBreak
        txt = (str(titulo) if romano else f"{self.n:02d} • {titulo}").upper()
        tw = min(W * 0.8, stringWidth(txt, FB, 11.5) + 14)
        t = _tab([[Paragraph(_e(txt), ST["sect"]), ""]], [tw, W - tw], [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LINEBELOW", (1, 0), (1, 0), 0.7, LINHA), ("BOTTOMPADDING", (1, 0), (1, 0), 6)])
        return [CondPageBreak(120), Spacer(1, 14), t, Spacer(1, 8)]


def _tom_nivel(n):
    return {"ok": "ok", "erro": "erro"}.get(n, "alerta")


def _sec_anexo(t):
    """Título de anexo sem a numeração dos tópicos principais."""
    return [Spacer(1, 10), Paragraph(_e(t.upper()), ST["sec"]), Spacer(1, 4)]


def _estrutura_prev(r, res, sec):
    """Ordem fixa do relatório previdenciário (tempo de contribuição e planejamento)."""
    st = sec("Painel executivo", "Visão panorâmica") + _kpis(res)
    rg = r.get("regras_q") or []
    if rg:
        st += sec("Regras de aposentadoria", "Requisitos, o que falta, valor e quando") + _quadro(rg, ("Regra", "Situação", "Requisitos: preenchido e o que falta", "Valor estimado e quando"))
    tp = r.get("tempo_tipos") or {}
    if tp.get("linhas"):
        cols = tp["colunas"]
        cw = [W * x / sum(tp["larguras"]) for x in tp["larguras"]]
        cab, est = _cabeca_tabela(cols, cw)
        st += sec("Tempo de contribuição usado", "Por tipo de tempo") + [_tab([cab] + [[_p(str(c), "b") for c in ln] for ln in tp["linhas"]], cw, est, repeatRows=1)]
    md = r.get("media_resumo") or []
    if md:
        st += sec("Média e valor do benefício", "Resumo do cálculo") + _kpis(md)
    if r.get("avisos_curtos"):
        st += [Spacer(1, 6), _card([_p(f"{ATC}  {x}", "b") for x in r["avisos_curtos"]], borda=LARANJA, fundo=LARANJA_C, pad=8)]
    cc = r.get("conclusao") or {}
    if cc.get("texto") or cc.get("passos"):
        corpo = [_p(cc["texto"], "b")] if cc.get("texto") else []
        for i, pz in enumerate(cc.get("passos") or [], 1):
            corpo += [Spacer(1, 5), Paragraph(f"<b>{i}.</b> {_e(str(pz))}", ST["b"])]
        st += sec("Conclusão e Recomendações", "Passo a passo") + [_card(corpo, borda=VERDE, larg=1.2, fundo=VERDE_C, pad=10)]
    for k, a in enumerate(r.get("anexos") or [], 1):  # anexos: o detalhe completo (períodos, CNIS, PPP, remunerações)
        if a.get("quadro"):
            st += _sec_anexo(f"Anexo {k} · {a['titulo']}") + _quadro(a["quadro"], tuple(a["colunas"]))
        elif a.get("linhas"):
            cols = a["colunas"]
            cw = [W * x / sum(a.get("larguras") or [1] * len(cols)) for x in (a.get("larguras") or [1] * len(cols))]
            cab, est = _cabeca_tabela(cols, cw)
            st += _sec_anexo(f"Anexo {k} · {a['titulo']}") + [_tab([cab] + [[_p(str(c), "s" if len(cols) > 4 else "b") for c in ln] for ln in a["linhas"][:400]], cw, est, repeatRows=1)]
    return st


def _kpis(res):
    """Painel executivo: até 4 indicadores em cartões azul-marinho com filete colorido no topo."""
    linhas = []
    for i in range(0, len(res), 4):
        g = res[i:i + 4]
        n = len(g)
        cw = (W - 8 * (n - 1)) / n
        cels = []
        for k, x in enumerate(g):
            v, nota = str(x.get("valor") or "—"), x.get("nota") or ""
            if len(v) > 34:  # valor longo: o número curto no cartão, o restante vira a nota
                corte = min([i for i in (v.find(" ("), v.find("; "), v.find(", ")) if i > 0] or [34])
                v, nota = v[:corte].rstrip(" ,;"), (v[corte:].strip(" ,;()") + (f" · {nota}" if nota else ""))[:140]
            vv = v.upper() if len(v) <= 22 else v
            fs = 14
            while fs > 7.5 and stringWidth(vv, FB, fs) > cw - 20:  # valor numa linha só: a fonte diminui até caber no cartão
                fs -= 0.5
            corpo = [Paragraph(_espaco(x.get("rotulo") or ""), ST["kl"]), Spacer(1, 2), Paragraph(_e(vv), ParagraphStyle("kvf", parent=ST["kv"], fontSize=fs, leading=fs + 3))]
            if nota:
                corpo += [Spacer(1, 1), _p(nota, "kn")]
            cels.append(_tab([[c] for c in corpo], [cw], [("BACKGROUND", (0, 0), (-1, -1), C.white), ("BOX", (0, 0), (-1, -1), 0.8, LINHA),
                                                          ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9), ("TOPPADDING", (0, 0), (-1, 0), 9), ("BOTTOMPADDING", (0, -1), (-1, -1), 10)],
                             cornerRadii=RAIO))
        larg = []
        for k in range(n):
            larg.append(cw + (8 if k < n - 1 else 0))
        linhas.append(_tab([cels], larg))
        linhas.append(Spacer(1, 6))
    return linhas


def _linha_tempo(lt):
    """Linha do tempo: eixo com pontos coloridos e os rótulos alternando acima e abaixo (período, vínculo, selo e nota)."""
    from reportlab.lib.utils import simpleSplit
    from reportlab.platypus import Flowable
    g = [x for x in lt if isinstance(x, dict)][:10]
    cores = {"verde": VERDE, "laranja": LARANJA, "marinho": MARROM, "ouro": OURO, "vermelho": VERMELHO}

    class _LT(Flowable):
        def wrap(self, aw, ah):
            self.w = aw
            return aw, 168

        def draw(self):
            cv, n = self.canv, len(g)
            y0 = 84
            tw = min(150, 2 * (self.w - 2) / (n + 1) - 10) if n > 1 else 200  # o último rótulo cabe sem passar da margem nem encostar no vizinho
            passo = (self.w - 12 - tw) / (n - 1) if n > 1 else 0
            cv.setStrokeColor(LINHA)
            cv.setLineWidth(1.4)
            cv.line(0, y0, self.w, y0)
            for k, x in enumerate(g):
                cor = cores.get(x.get("cor")) or (VERDE if k % 3 == 0 else MARROM if k % 3 == 1 else LARANJA)
                cx = 6 + k * passo
                tx = cx
                cima = k % 2 == 0
                linhas = [(FB, 8.6, TINTA, str(x.get("periodo") or ""))]
                linhas += [(FB, 7.6, TINTA, t) for t in simpleSplit(str(x.get("titulo") or ""), FB, 7.6, tw)[:2]]
                linhas += [(F, 6.9, CINZA, t) for t in simpleSplit(str(x.get("detalhe") or ""), F, 6.9, tw)[:2]]
                nota = str(x.get("nota") or "")
                alt = sum(f[1] + 2 for f in linhas) + (13 if nota else 0)
                ytop = (y0 + 10 + alt) if cima else (y0 - 10)
                cv.setStrokeColor(cor)
                cv.setLineWidth(0.9)
                cv.line(cx, y0, cx, ytop if cima else ytop - alt)
                y = ytop
                for fn, fs, c, t in linhas:
                    y -= fs + 2
                    cv.setFont(fn, fs)
                    cv.setFillColor(c)
                    cv.drawString(tx + 4, y + 1, t)
                if nota:
                    nt = nota[:34]
                    from reportlab.pdfbase.pdfmetrics import stringWidth
                    lw = stringWidth(nt.upper(), FB, 6.4) + 8
                    y -= 12
                    cv.setFillColor(cor)
                    cv.roundRect(tx + 4, y - 1, lw, 10.5, 2, stroke=0, fill=1)
                    cv.setFillColor(C.white)
                    cv.setFont(FB, 6.4)
                    cv.drawString(tx + 8, y + 2, nt.upper())
                cv.setFillColor(cor)
                cv.setStrokeColor(C.white)
                cv.circle(cx, y0, 4.6, stroke=1, fill=1)
    return [Paragraph("<b>LINHA DO TEMPO DOS VÍNCULOS &amp; MARCOS LEGAIS</b>", ParagraphStyle("lth", parent=ST["s"], textColor=TINTA, fontName=FB, fontSize=8.6)), Spacer(1, 4), _LT()]


def _cabecalho(r, nome_marca, cliente, cpf, doc_id, emissao, descricao, faixa, logo_png):
    """Título da página, ficha do titular em cartão branco e, ao lado, o status em destaque (bege com borda dourada)."""
    sub = " | ".join(x for x in (f"Titular: {cliente}" if cliente else "", f"Ref. {doc_id}" if doc_id else "", r.get("subtitulo") or descricao) if x)
    out = [Paragraph(_e(str(r.get("titulo") or "Relatório").upper()), ST["pt"])]
    if sub:
        out += [Spacer(1, 3), _p(sub, "pts")]
    fich = r.get("ficha") or [("Titular / segurado", cliente or "—"), ("CPF", _mascara(cpf) or "não informado"), ("Documentos", descricao if r.get("subtitulo") else "")]
    cols = [(a, b) for a, b in list(fich[1:3]) if str(b or "").strip()] + [("Data de emissão", emissao or "—")]
    st = r.get("status_direito") or ({"rotulo": "Síntese", "valor": "", "nota": _curto(r["sintese"], 170)} if r.get("sintese") else None)
    lw = W * 0.49 if st else W
    cw = (lw - 20) / len(cols)
    cel = [_tab([[Paragraph(_e(str(a)) + ":", ST["s"])], [Paragraph(f"<b>{_e(str(b))}</b>", ST["b"])]], [cw - 8]) for a, b in cols]
    ficha = _tab([[Paragraph(_espaco(fich[0][0]) + ":", ST["stl"])], [Paragraph(_e(str(fich[0][1] or "—")), ST["fn"])], [Spacer(1, 6)],
                  [_tab([cel], [cw] * len(cols), [("LINEAFTER", (0, 0), (-2, 0), 0.6, LINHA), ("LEFTPADDING", (1, 0), (-1, 0), 8)])]], [lw - 20],
                 [("BACKGROUND", (0, 0), (-1, -1), C.white), ("BOX", (0, 0), (-1, -1), 0.8, LINHA), ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
                  ("TOPPADDING", (0, 0), (-1, 0), 10), ("BOTTOMPADDING", (0, -1), (-1, -1), 10)], cornerRadii=RAIO)
    if r.get("sem_ficha"):  # documento sem titular (ex.: relatório técnico do escritório): só o título
        return _tab([[x] for x in out], [W])
    if st:
        corpo = [[Paragraph(_espaco(st.get("rotulo") or "Status") + ":", ST["stl"])]]
        if st.get("valor"):
            corpo.append([Paragraph(_e(str(st["valor"]).upper()), ST["stv"])])
        if st.get("nota"):
            corpo.append([_p(st["nota"], "b")])
        caixa = _tab(corpo, [W * 0.49 - 22], [("BACKGROUND", (0, 0), (-1, -1), BEGE), ("BOX", (0, 0), (-1, -1), 1.2, OURO_C), ("LEFTPADDING", (0, 0), (-1, -1), 11),
                                                ("TOPPADDING", (0, 0), (-1, 0), 10), ("BOTTOMPADDING", (0, -1), (-1, -1), 10)], cornerRadii=RAIO)
        linha = _tab([[ficha, caixa]], [W * 0.51, W * 0.49], [("ALIGN", (1, 0), (1, 0), "RIGHT")])
    else:
        linha = ficha
    return _tab([[x] for x in out + [Spacer(1, 10), linha]], [W])


def _cabeca_tabela(cols, larg):
    return [Paragraph(_e(c), ST["th"]) for c in cols], [("BACKGROUND", (0, 0), (-1, 0), CABT), ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                                                         ("LEFTPADDING", (0, 0), (-1, -1), 7), ("RIGHTPADDING", (0, 0), (-1, -1), 7), ("LINEBELOW", (0, 0), (-1, -1), 0.5, LINHA),
                                                         ("VALIGN", (0, 0), (-1, -1), "TOP"), ("BACKGROUND", (0, 1), (-1, -1), C.white), ("BOX", (0, 0), (-1, -1), 0.8, LINHA)]


def _tempo(tc):
    """Demonstrativo do tempo de contribuição: parâmetros, períodos calculados (simples, fator, convertido, carência, idade) e totais por marco legal."""
    pq = ParagraphStyle("tq", parent=ST["s"], fontSize=6.6, leading=8, textColor=TINTA)
    out = []
    par = tc.get("parametros") or []
    if par:
        cel = [Paragraph(f"<font color='#4A5568'>{_e(k)}:</font> <b>{_e(v)}</b>", pq) for k, v in par]
        cel += [""] * (-len(cel) % 3)
        out += [_tab([cel[i:i + 3] for i in range(0, len(cel), 3)], [W / 3] * 3, [("BACKGROUND", (0, 0), (-1, -1), PAPEL), ("BOX", (0, 0), (-1, -1), 0.6, LINHA),
                                                                                 ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]), Spacer(1, 5)]
    cw = [14, 44, 44, W - 14 - 88 - 52 - 22 * 3 - 24 - 22 * 3 - 32 - 26, 52, 22, 22, 22, 24, 22, 22, 22, 32, 26]
    h1 = ["#", "Início", "Término", "Descrição", "Contagem", "Simples", "", "", "Fator", "Convertido", "", "", "Carência", "Idade"]
    h2 = ["", "", "", "", "", "Anos", "Meses", "Dias", "", "Anos", "Meses", "Dias", "", ""]
    rows = [h1, h2]
    for p in tc.get("periodos") or []:
        rows.append([str(p["n"]), p["inicio"], p["fim"], Paragraph(_e(p["descricao"]), pq), p["contagem"], *map(str, p["simples"]), p["fator"], *map(str, p["convertido"]),
                     str(p["carencia"]), str(p["idade"])])
    n0 = len(rows)
    tot = tc.get("totais") or []
    if tot:
        rows.append(["Totais", "", "", "", "", "", "", "", "", "", "", "", "", ""])
        for t in tot:
            rows.append([Paragraph(f"<b>{_e(t['rotulo'])}</b>", pq), "", "", "", "", *map(str, t["simples"]), "", *map(str, t["convertido"]), str(t["carencia"]), str(t["idade"])])
    est = [("FONTNAME", (0, 0), (-1, -1), F), ("FONTSIZE", (0, 0), (-1, -1), 6.6), ("LEADING", (0, 0), (-1, -1), 8), ("TEXTCOLOR", (0, 0), (-1, -1), TINTA),
           ("FONTNAME", (0, 0), (-1, 1), FB), ("TEXTCOLOR", (0, 0), (-1, 1), C.white), ("BACKGROUND", (0, 0), (-1, 1), MARINHO),
           ("SPAN", (5, 0), (7, 0)), ("SPAN", (9, 0), (11, 0)), *[("SPAN", (c, 0), (c, 1)) for c in (0, 1, 2, 3, 4, 8, 12, 13)],
           ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("ALIGN", (3, 2), (3, -1), "LEFT"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
           ("TOPPADDING", (0, 0), (-1, -1), 2.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 2.5), ("LEFTPADDING", (0, 0), (-1, -1), 2), ("RIGHTPADDING", (0, 0), (-1, -1), 2),
           ("LINEBELOW", (0, 2), (-1, -1), 0.4, LINHA), ("BOX", (0, 0), (-1, -1), 0.6, LINHA),
           ("BACKGROUND", (4, 2), (4, n0 - 1), H("#FFF6D6")), ("BACKGROUND", (8, 2), (8, n0 - 1), H("#FFF6D6")), ("BACKGROUND", (12, 2), (12, n0 - 1), H("#E8F0FF"))]
    if tot:
        est += [("SPAN", (0, n0), (-1, n0)), ("ALIGN", (0, n0), (-1, n0), "LEFT"), ("FONTNAME", (0, n0), (-1, n0), FB), ("BACKGROUND", (0, n0), (-1, n0), PAPEL),
                *[("SPAN", (0, i), (4, i)) for i in range(n0 + 1, len(rows))], ("ALIGN", (0, n0 + 1), (0, -1), "LEFT"),
                ("BACKGROUND", (0, n0 + 1), (-1, n0 + 1), H("#FFFBEA"))]
    out += [_tab(rows, cw, est, repeatRows=2),
            Spacer(1, 3), _p("Tempo simples: dias corridos de cada período. Convertido: com o fator do tempo especial (só até 13/11/2019, EC 103/2019, art. 25, § 2º). "
                             "Nos totais, o dia trabalhado em dois vínculos ao mesmo tempo conta uma só vez. Carência: meses com contribuição.", "s")]
    cen = tc.get("cenarios") or []
    if cen:
        n = len(cen)
        cel = []
        for i, c in enumerate(cen):
            ok = str(c.get("situacao") or "").startswith("Já")
            v = c.get("valor_centavos") or 0
            t = c.get("tempo") or [0, 0, 0]
            cel.append([Paragraph(f"<font color='{'#0B3D91' if i == 0 else '#4A5568'}'><b>{_e(c.get('rotulo'))}</b></font>", pq),
                        Paragraph(f"<font color='{'#1E7D4F' if ok else '#9A5B00'}'><b>{_e(c.get('situacao'))}</b></font>", ST["s"]),
                        Paragraph(_e(c.get("regra") or "—"), pq),
                        Paragraph(f"<b>{_e(_brl(v / 100)) if v else '—'}</b> · tempo {t[0]}a {t[1]}m · base: {_e(c.get('base') or '')}", pq)])
        col = [[Table([[x] for x in c], colWidths=[W / n - 8], style=[("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
                                                                 ("TOPPADDING", (0, 0), (-1, -1), 1.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.5)]) for c in cel]]
        est = [("BOX", (i, 0), (i, 0), 1.4 if i == 0 else 0.6, MARINHO if i == 0 else LINHA) for i in range(n)] + [("VALIGN", (0, 0), (-1, -1), "TOP")]
        out += [Spacer(1, 6), Paragraph("<b>Com e sem cada tipo de vínculo</b>", ST["b"]), Spacer(1, 2), _tab(col, [W / n] * n, est),
                Spacer(1, 2), _p("O primeiro cartão é o cálculo com os tipos escolhidos; os demais mostram o resultado se cada tipo fosse contado como tempo normal.", "s")]
    return out


def _matriz(ra):
    """Regras de aposentadoria lado a lado: uma linha por regra com a situação (cumpre hoje / quando cumpre) e cada requisito
    com o que tem, o que precisa e uma barra de progresso (verde = cumprido, laranja = falta)."""
    cw = [W * 0.30, W * 0.17, W * 0.53]
    cab, est = _cabeca_tabela(["Regra & fundamento", "Situação", "Requisitos: tem / precisa"], cw)
    linhas = [cab]
    rw = cw[2] - 10
    for x in ra:
        nome = Paragraph(f"<b>{_e(x['regra'])}</b>" + (f"<br/><font size='6.6' color='#5E6772'>{_e(x['artigo'])}</font>" if x.get("artigo") else ""), ST["b"])
        quando = str(x.get("quando") or "")
        sit = [_pill("Cumpre hoje" if x.get("cumpre") else "Não cumpre" if "não cumpre" in quando else "Falta", "ok" if x.get("cumpre") else "erro" if "não cumpre" in quando else "alerta", cw[1] - 10)]
        if not x.get("cumpre") and quando:
            sit += [Spacer(1, 3), _p(quando.replace("cumpre em ", "Cumpre em "), "s")]
        if x.get("valor"):
            sit += [Spacer(1, 2), Paragraph(f"<b>{_e(_brl(x['valor']))}</b>/mês", ST["s"])]
        reqs = []
        for it in (x.get("itens") or [])[:4]:
            ok = it.get("ok")
            pct = it.get("pct") if it.get("pct") is not None else (100 if ok else 50)
            reqs += [_linha([Paragraph(f"<b>{_e(it['rotulo'])}</b>", ST["s"]),
                             Paragraph(f"{_e(it['tem'])} / {_e(it['precisa'])}" + ("" if ok or not it.get("falta") else f" <font color='#B42318'>· faltam {_e(it['falta'])}</font>"), ST["s"]),
                             Paragraph(f"<font color='{'#1E6B47' if ok else '#C27C00'}'><b>{OKC if ok else ATC}</b></font>", ST["s"])], [rw * 0.30, rw * 0.62, rw * 0.08]),
                     Spacer(1, 1), _barra(pct, rw, VERDE if ok else LARANJA, 4), Spacer(1, 3)]
        linhas.append([nome, sit, reqs or [_p("—", "s")]])
    ok = sum(1 for x in ra if x.get("cumpre"))
    leg = _linha([_pill("Cumprido", "ok", 80), "", _pill("Falta", "alerta", 80), "", _pill("Não cumpre", "erro", 80)], [80, 6, 80, 6, 80])
    return [_barra_resumo(ok, len(ra)), Spacer(1, 6), leg, Spacer(1, 6), _tab(linhas, cw, est, repeatRows=1), Spacer(1, 4),
            _p("Direito ao melhor benefício (Lei 8.213/1991, art. 122; IN 128/2022, art. 577): o INSS deve conceder a regra mais vantajosa.", "s")]


def _brl(v):
    return f"R$ {v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _barra_resumo(ok, total):
    """Gráfico de rosca simplificado em barra: regras cumpridas x não cumpridas."""
    total = max(total, 1)
    w1 = max(4, W * ok / total) if ok else 0
    cels, larg, est = [], [], []
    if ok:
        cels.append(Paragraph(f"<b>{ok} cumprida(s)</b>", ParagraphStyle("br1", parent=ST["s"], textColor=C.white, alignment=1)))
        larg.append(w1)
        est.append(("BACKGROUND", (0, 0), (0, 0), VERDE))
    if total - ok:
        cels.append(Paragraph(f"<b>{total - ok} ainda não</b>", ParagraphStyle("br2", parent=ST["s"], textColor=C.white, alignment=1)))
        larg.append(W - w1)
        est.append(("BACKGROUND", (len(cels) - 1, 0), (len(cels) - 1, 0), LARANJA))
    return _tab([cels], larg, [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 5), *est])


def _curto(txt, n=230):
    """Texto conciso: até n caracteres, cortando no fim de uma frase quando possível."""
    t = " ".join(str(txt or "").split())
    if len(t) <= n:
        return t
    corte = max(t.rfind(". ", 0, n), t.rfind("; ", 0, n))
    return (t[:corte + 1] if corte > n * 0.5 else t[:n].rsplit(" ", 1)[0] + "…").strip()


_FAZER = ("Como corrigir:", "Falta:", "Enviar:", "Pode resultar em:", "A favor:", "O que fazer:")


def _barra_status(cont):
    """Resumo em cartão com faixa colorida no topo de cada coluna (aprovados, pendentes, rejeitados, informativos)."""
    partes = [(n, rot, cor) for n, rot, cor in cont if n]
    if not partes:
        return Spacer(1, 1)
    cw = W / len(partes)
    cels = [Paragraph(f"<b>{n} {_e(str(rot).upper())}</b>", ParagraphStyle(f"bs{k}", parent=ST["b"], fontSize=9.6, leading=12)) for k, (n, rot, cor) in enumerate(partes)]
    est = [("LINEABOVE", (k, 0), (k, 0), 4, cor) for k, (n, rot, cor) in enumerate(partes)]
    est += [("LINEAFTER", (0, 0), (-2, 0), 0.6, LINHA), ("BACKGROUND", (0, 0), (-1, -1), C.white), ("BOX", (0, 0), (-1, -1), 0.8, LINHA),
            ("TOPPADDING", (0, 0), (-1, -1), 10), ("BOTTOMPADDING", (0, 0), (-1, -1), 10), ("LEFTPADDING", (0, 0), (-1, -1), 10), ("VALIGN", (0, 0), (-1, -1), "MIDDLE")]
    return _tab([cels], [cw] * len(partes), est, cornerRadii=RAIO)


def _quadro(linhas_in, cols=("Item", "Situação", "O que foi encontrado", "O que fazer / base legal")):
    """Quadro conciso: item, selo da situação, o encontrado em poucas palavras e o que fazer (ou a base legal)."""
    cw = [W * 0.25, W * 0.13, W * 0.36, W * 0.26]
    cab, est = _cabeca_tabela(list(cols), cw)
    linhas = [cab]
    for x in linhas_in:
        linhas.append([Paragraph(f"<b>{_e(_curto(x.get('item'), 110))}</b>" + (f"<br/><font size='6.6' color='#5E6772'>{_e(_curto(x['sub'], 90))}</font>" if x.get("sub") else ""), ST["b"]),
                       _pill(x.get("status") or "—", x.get("tom") or "neutro", cw[1] - 10), _p(_curto(x.get("encontrado"), 230) or "—", "s"),
                       _p(_curto(x.get("fazer"), 200) or "—", "s")])
    cont = [(sum(1 for x in linhas_in if x.get("tom") == t), r, c) for t, r, c in (("ok", "favorável(is)", VERDE), ("alerta", "com pendência", LARANJA), ("erro", "com bloqueio ou contra", VERMELHO), ("neutro", "informativo(s) ou não verificado(s)", CINZA))]
    return [_barra_status(cont), Spacer(1, 6), _tab(linhas, cw, est, repeatRows=1)]


def _auditoria(ach, crit, ltcat):
    """Auditoria de provas em quadro conciso: eixo, selo, o encontrado e o que fazer/base legal."""
    its = []
    if ltcat and ltcat.get("efeito"):
        ef = ltcat["efeito"]
        its.append({"item": "LTCAT (laudo das condições ambientais)", "status": ef, "tom": "ok" if ef == "Favorável" else "erro" if ef == "Prejudicial" else "alerta",
                    "encontrado": ltcat.get("motivo") or "", "fazer": ltcat.get("base_legal") or ""})
    for a in ach[:40]:
        txt = str(a.get("texto") or "")
        base = ""
        for chave in ("Base legal: ", "Fundamento: "):
            if chave in txt:
                txt, _, base = txt.partition(chave)
                base = base.split(" · ")[0]
        fazer = []
        for ch in _FAZER:
            if ch in txt:
                antes, _, depois = txt.partition(ch)
                fazer.append(depois.split(" · ")[0].strip())
                txt = antes + " · ".join(depois.split(" · ")[1:])
        cab_, _, resto = txt.partition(". ")
        n = a.get("nivel")
        its.append({"item": cab_.rstrip(".")[:120], "status": "Conferido" if n == "ok" else "Bloqueio" if n == "erro" else "Pendência", "tom": _tom_nivel(n),
                    "encontrado": resto.strip(" ·") or cab_, "fazer": " ".join(fazer) or base})
    for c in crit[:30]:
        f = c.get("favoravel")
        its.append({"item": c.get("criterio") or "", "status": "Favorável" if f else "Desfavorável" if f is False else "Não verificado",
                    "tom": "ok" if f else "erro" if f is False else "neutro", "encontrado": c.get("resposta") or "", "fazer": c.get("base_legal") or ""})
    return _quadro(its)


def _fluxo(rot):
    """Plano de ação: cartões brancos com o número em quadrado colorido, o onde/quando em negrito e o texto."""
    cores = [VERDE, H("#6E8B78"), LARANJA, MARROM, MARINHO, VERMELHO]
    cw = (W - 16) / 3
    cels = []
    for i, p in enumerate(rot[:12]):
        cor = cores[i % 6]
        num = _tab([[Paragraph(str(i + 1), ST["num"])]], [24], [("BACKGROUND", (0, 0), (-1, -1), cor), ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)], cornerRadii=[3, 3, 3, 3])
        corpo = [num, Spacer(1, 7)]
        if p.get("onde"):
            corpo += [Paragraph(f"<b>{_e(p['onde'])}</b>", ST["h"]), Spacer(1, 3)]
        corpo.append(_p(p.get("texto") or "", "b"))
        if p.get("base"):
            corpo += [Spacer(1, 2), _p(p["base"], "s")]
        cels.append(_tab([[c] for c in corpo], [cw - 6], [("BOX", (0, 0), (-1, -1), 0.8, LINHA), ("BACKGROUND", (0, 0), (-1, -1), C.white), ("LEFTPADDING", (0, 0), (-1, -1), 10),
                                                          ("RIGHTPADDING", (0, 0), (-1, -1), 8), ("TOPPADDING", (0, 0), (-1, 0), 10), ("BOTTOMPADDING", (0, -1), (-1, -1), 10)], cornerRadii=RAIO))
    out = []
    for i in range(0, len(cels), 3):
        g = cels[i:i + 3] + [""] * (3 - len(cels[i:i + 3]))
        out += [_tab([g], [cw + 8, cw + 8, cw]), Spacer(1, 8)]
    if len(rot) > 12:
        out.append(_p(f"+ {len(rot) - 12} etapa(s): " + "; ".join(p.get("texto") or "" for p in rot[12:]), "s"))
    return out


def _numcanvas(rodape, topo=None):
    """Em toda página: faixa grafite com a marca (serifa) e a referência, filete dourado; rodapé centralizado com página x de y."""
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfbase.pdfmetrics import stringWidth
    topo = topo or {}

    class NC(_canvas.Canvas):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._pags = []

        def showPage(self):
            self._pags.append(dict(self.__dict__))
            self._startPage()

        def _topo(self):
            L, A = A4
            self.setFillColor(TOPO)
            self.rect(0, A - 76, L, 76, stroke=0, fill=1)
            self.setFillColor(OURO)
            self.rect(0, A - 80, L, 4, stroke=0, fill=1)
            x = 32
            if topo.get("logo"):
                try:
                    self.drawImage(ImageReader(BytesIO(topo["logo"])), x, A - 64, 44, 44, preserveAspectRatio=True, mask="auto")
                    x += 56
                except Exception:  # noqa: BLE001
                    pass
            marca = str(topo.get("marca") or "")
            fs = 17
            while fs > 10 and stringWidth(marca, FB, fs) > L - x - 32:
                fs -= 0.5
            self.setFillColor(C.white)
            self.setFont(FB, fs)
            self.drawString(x, A - 40, marca)
            self.setFillColor(H("#C9CED6"))
            self.setFont(F, 8.4)
            linha = str(topo.get("linha") or "")
            while linha and stringWidth(linha, F, 8.4) > L - x - 32:
                linha = linha[:-2]
            self.drawString(x, A - 56, linha)

        def save(self):
            n = len(self._pags)
            for st in self._pags:
                self.__dict__.update(st)
                self._topo()
                self.setStrokeColor(LINHA)
                self.line(32, 34, A4[0] - 32, 34)
                self.setFont(F, 7)
                self.setFillColor(CINZA)
                self.drawCentredString(A4[0] / 2, 22, rodape.replace("{pag}", f"Página {self._pageNumber} de {n}")[:170])
                if topo.get("extra"):
                    self.setFont(F, 6)
                    self.drawCentredString(A4[0] / 2, 12, str(topo["extra"])[:190])
                super().showPage()
            super().save()
    return NC


def gerar(r: dict, *, logo_png: bytes | None, nome_marca: str = "Aposentei!", cliente: str = "", doc_id: str = "", emissao: str = "", descricao: str = "",
          cpf: str = "", faixa: str = "", provas: bool = False, extra: str = "", escritorio: str = "") -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=32, rightMargin=32, topMargin=104, bottomMargin=48, title=r.get("titulo") or "Relatório")
    sec = _Sec()
    ach = [a for a in r.get("achados") or [] if isinstance(a, dict)]
    res = [x for x in r.get("resumo") or [] if isinstance(x, dict)]
    story = [_cabecalho(r, nome_marca, cliente, cpf, doc_id, emissao, descricao, faixa, logo_png)]
    if r.get("estrutura") == "prev":  # relatório previdenciário: 01 painel, 02 regras, 03 tempo, 04 média, 05 conclusão e os anexos no fim
        story += _estrutura_prev(r, res, sec)
    else:
        # 1. painel executivo: indicadores + linha do tempo + síntese
        pend = sum(1 for a in ach if a.get("nivel") != "ok")
        if ach and len(res) < 4:
            res = res + [{"rotulo": "Auditoria técnica", "valor": f"{len(ach) - pend} OK • {pend} pend.", "nota": "pontos conferidos nos documentos"}]
        if res or r.get("linha_tempo") or r.get("sintese"):
            story += sec("Painel executivo" + (" & linha do tempo contributiva" if r.get("linha_tempo") else ""), "Visão panorâmica")
            story += _kpis(res)
            if r.get("linha_tempo"):
                story += [Spacer(1, 4), *_linha_tempo(r["linha_tempo"])]
            if r.get("sintese") and r.get("status_direito"):
                story += [Spacer(1, 6), Paragraph(f"<font color='#5E6772'>Síntese:</font> {_e(r['sintese'])}", ST["b"])]
        for sc in list(r.get("secoes") or []):
            if (sc.get("titulo") or "").lower() == "em poucas palavras" and any(str(x).strip() for x in sc.get("paragrafos") or []):
                story += [Spacer(1, 6), _card([Paragraph("<b>EM POUCAS PALAVRAS</b>", ParagraphStyle("epp", parent=ST["fl"], textColor=MARINHO)), Spacer(1, 3),
                                               _p(_curto(" ".join(str(x) for x in sc["paragrafos"]), 600), "b")], borda=OURO_C, larg=1.2, fundo=H("#FFFBEA"), pad=9)]
                r = {**r, "secoes": [x for x in r["secoes"] if x is not sc]}
        tcq = r.get("tempo_contribuicao") or {}
        if tcq.get("periodos"):
            story += sec("Tempo de contribuição: períodos calculados", "Demonstrativo") + _tempo(tcq)
        # 2. matriz de elegibilidade por regra
        ra = r.get("regras_analise") or []
        if ra:
            story += sec("Regras de aposentadoria: o que foi cumprido", "Requisito por requisito") + _matriz(ra)
        for q in r.get("quadros") or []:
            if q.get("linhas"):
                story += sec(q["titulo"], q.get("rotulo") or "Quadro") + _quadro(q["linhas"], tuple(q["colunas"]) if q.get("colunas") else ("Item", "Situação", "O que foi encontrado", "O que fazer / base legal"))
        cp = r.get("cumprimento") or {}
        if cp.get("itens"):
            valor = f"R$ {cp['valor']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".") + " por mês" if cp.get("valor") else "valor pelo fator previdenciário"
            lin = [Paragraph(f"<b>{_e(cp.get('regra') or '')}</b> — {valor}" + (f" ({cp['percentual']}% da média)" if cp.get("percentual") is not None else "") + f" · {_e(cp.get('data') or '')}", ST["b"])]
            for it in cp["itens"]:
                lin += [Spacer(1, 5), _linha([Paragraph(f"<b>{_e(it['rotulo'])}</b>: tem {_e(it['tem'])} · precisa {_e(it['precisa'])}", ST["b"]), _pill("Cumprido" if it["ok"] else "Falta", "ok" if it["ok"] else "alerta", 70)], [W - 100, 76]),
                        Spacer(1, 2), _barra(it["pct"], W - 24, VERDE if it["ok"] else LARANJA)]
            story += sec("A regra mais vantajosa", "Melhor benefício") + [_card(lin)]
        ina = [x for x in r.get("inaplicaveis") or [] if isinstance(x, dict)]
        if ina:
            cw = [W * 0.30, W * 0.27, W * 0.43]
            cab, est = _cabeca_tabela(["Regra", "Fundamento", "Por que não se aplica"], cw)
            story += sec(f"Regras analisadas e inaplicáveis ({len(ina)})", "Análise completa") + [
                _tab([cab] + [[Paragraph(f"<b>{_e(x['nome'])}</b>", ST["s"]), _p(x.get("fundamento") or "—", "s"), _p(x.get("motivo") or "", "s")] for x in ina], cw,
                     est + [("TOPPADDING", (0, 1), (-1, -1), 3), ("BOTTOMPADDING", (0, 1), (-1, -1), 3)], repeatRows=1),
                Spacer(1, 3), _p(f"Total de regras analisadas: {len(ra) + len(ina)} ({len(ra)} aplicáveis ao caso e {len(ina)} inaplicáveis).", "s")]
        if r.get("avisos_curtos"):
            story += sec("Atenção", "Pontos que mudam o resultado") + [_card([_p(f"{ATC}  {x}", "b") for x in r["avisos_curtos"]], borda=LARANJA, fundo=H("#FFF8EC"), pad=8)]
        graf = r.get("grafico") or []
        if graf:
            story += sec("Comparativo de regras: data e valor", "Lado a lado") + [KeepTogether([_comparar(graf, cp.get("regra"))])]
        # 3. auditoria de provas & fundamentação legal
        crit = [c for c in r.get("criterios") or [] if isinstance(c, dict)]
        if ach or crit or (r.get("ltcat") or {}).get("efeito"):
            story += sec("Auditoria visual de provas & fundamentação legal", "Diagnóstico técnico") + _auditoria(ach, crit, r.get("ltcat"))
            lt = r.get("ltcat") or {}
            if lt.get("pontos"):
                story += [Spacer(1, 6), _card([_p("LTCAT — pontos do laudo", "h")] + [Paragraph(f"<font color='{'#166534' if pt.get('favoravel') else '#991B1B' if pt.get('favoravel') is False else '#B45309'}'><b>{OKC if pt.get('favoravel') else ATC}</b></font> {_e(pt.get('texto') or '')}"
                                                                                           + (f" <font color='#5E6772'>({_e(pt['base_legal'])})</font>" if pt.get("base_legal") else ""), ST["b"]) for pt in lt["pontos"]])]
        # blocos e seções de texto
        for b in r.get("blocos") or []:
            if b.get("titulo") == "Resumo executivo" and res:
                continue
            its = [x for x in b.get("itens") or [] if isinstance(x, dict)]
            if its:
                cw = [W * 0.34, W * 0.66]
                cab, est = _cabeca_tabela(["Item", "Detalhe"], cw)
                story += sec(b["titulo"]) + [_tab([cab] + [[Paragraph(f"<b>{_e(x['rotulo'])}</b>", ST["b"]), _p(str(x["valor"]), "b")] for x in its], cw, est, repeatRows=1)]
        for sc in r.get("secoes") or []:
            pars = [x for x in sc.get("paragrafos") or [] if str(x).strip()]
            tt = (sc.get("titulo") or "").lower()
            if pars and r.get("parecer") and ("ementa" in tt or "conclus" in tt):  # visual law: ementa e conclusão em caixa de destaque
                dour = "ementa" in tt
                story += sec(sc.get("titulo") or "", "Síntese" if dour else "Resultado") + [_card([_p(str(x), "bb" if dour else "b") for x in pars], borda=OURO_C if dour else VERDE, larg=1.4,
                                                                                             fundo=H("#FFFBEA") if dour else VERDE_C, pad=10)]
                continue
            if pars and r.get("parecer") and "assinatura" in tt:
                story += [Spacer(1, 18)] + [Paragraph(_e(str(x)), ParagraphStyle("ass", parent=ST["b"], alignment=1)) for x in pars]
                continue
            if pars:
                story += sec(sc.get("titulo") or "Texto") + [_card([_p(str(x)) if i == 0 else _tab([[Spacer(1, 4)], [_p(str(x))]], [W - 20]) for i, x in enumerate(pars)])]
        tab = r.get("tabela") or {}
        if tab.get("linhas"):
            cols = tab["colunas"]
            cw = [W / len(cols)] * len(cols)
            cab, est = _cabeca_tabela(cols, cw)
            if tab.get("larguras") and len(tab["larguras"]) == len(cols):  # proporções por coluna: texto longo não fica cortado
                tot = sum(tab["larguras"])
                cw = [W * x / tot for x in tab["larguras"]]
                cab, est = _cabeca_tabela(cols, cw)
            story += sec(tab.get("titulo") or "Detalhe") + [_tab([cab] + [[_p(str(c), "s" if len(cols) > 4 else "b") for c in ln] for ln in tab["linhas"][:300]], cw, est, repeatRows=1)]
        if r.get("documentos_enviados"):
            story += sec("Documentos na pasta do cliente", "Já analisados") + [_card([_p(f"{OKC} {n} — já está na pasta, não precisa enviar de novo") for n in r["documentos_enviados"]])]
        # fluxograma de regularização
        rot = [p for p in r.get("roteiro") or [] if isinstance(p, dict)]
        if rot:
            story += sec(f"Fluxograma visual de regularização ({len(rot)} etapa{'s' if len(rot) > 1 else ''})", "Plano de execução") + _fluxo(rot)
        if r.get("texto"):
            story += sec("Texto pronto") + [_card(_p(r["texto"]))]
        if provas:
            story += [Spacer(1, 8), _card(Paragraph(f"<b>{OKC} Prova documental indicada página por página nos anexos deste PDF</b>", ST["b"]), fundo=OURO_C, borda=OURO, pad=7)]
        anexo = [a for a in r.get("anexo") or [] if isinstance(a, dict) and a.get("topico")]
        if anexo:
            story += _anexo(anexo, sec)
        cc = r.get("conclusao") or {}
        if cc.get("texto") or cc.get("passos"):  # fecho do relatório: resumo do que foi encontrado e o passo a passo
            corpo = [_p(cc["texto"], "b")] if cc.get("texto") else []
            for i, pz in enumerate(cc.get("passos") or [], 1):
                corpo += [Spacer(1, 5), Paragraph(f"<b>{i}.</b> {_e(str(pz))}", ST["b"])]
            story += sec("Conclusão e Recomendações", "Próximos passos") + [_card(corpo, borda=VERDE, larg=1.2, fundo=VERDE_C, pad=10)]
    nota = " ".join(x for x in ([r["aviso"]] if r.get("aviso") else []) + ([f"Base normativa: {'; '.join(r['base_legal'])}."] if r.get("base_legal") else []))
    nota = nota or "Estudo técnico-administrativo elaborado exclusivamente com base nos documentos apresentados, sem caráter de parecer jurídico nem substituição de advogado."
    story += [Spacer(1, 12), _tab([[""]], [W], [("LINEABOVE", (0, 0), (-1, -1), 0.6, LINHA)], rowHeights=[6]),
              Paragraph(f"<b>Nota legal e informativa:</b> {_e(nota)}" + ("" if r.get("empresarial") else " A concessão do benefício compete ao INSS."), ST["nota"]),
              Spacer(1, 4), _p("Plataforma privada de apoio administrativo" + ("" if r.get("empresarial") else " • Sem vínculo com o INSS • Fontes oficiais: gov.br/inss"), "s")]
    ap = nome_marca == "Aposentei!"
    rodape = " • ".join(x for x in ("Aposentei!" if ap else nome_marca, escritorio, "{pag}", r.get("titulo") or faixa or "Relatório", cliente) if x)
    topo = {"logo": logo_png, "marca": " • ".join(x for x in ("APOSENTEI!" if ap else nome_marca.upper(), escritorio.upper()) if x), "extra": extra,
            "linha": " • ".join(x for x in (str(faixa or "Relatório").upper(), f"REF. {doc_id}" if doc_id else "", f"TITULAR: {cliente}" if cliente else "", emissao) if x)}
    def _fundo(cv, _doc):  # papel off-white por baixo do conteúdo
        cv.saveState()
        cv.setFillColor(PAPEL)
        cv.rect(0, 0, A4[0], A4[1], stroke=0, fill=1)
        cv.restoreState()
    doc.build(story, onFirstPage=_fundo, onLaterPages=_fundo, canvasmaker=_numcanvas(rodape, topo))
    return buf.getvalue()


def _meses_ate(data: str) -> int:
    import datetime as _dtm
    try:
        d, m, a = (int(x) for x in str(data).split("/"))
    except (TypeError, ValueError):
        return 0
    h = _dtm.date.today()
    return max(0, (a - h.year) * 12 + (m - h.month) - (1 if d < h.day and (a, m) == (h.year, h.month) else 0))


def _comparar(graf, melhor_nome=None):
    """Lado a lado: quando cada regra cumpre e o valor por mês; a melhor em destaque dourado."""
    mx_v = max([g["valor"] for g in graf] + [1])
    mx_t = max([_meses_ate(g.get("data")) for g in graf] + [1])
    i_best = next((i for i, g in enumerate(graf) if g["regra"] == melhor_nome), max(range(len(graf)), key=lambda i: graf[i]["valor"]))
    cw = [W * 0.34, W * 0.33, W * 0.33]
    cab, est = _cabeca_tabela(["Regra", "Quando cumpre (barra menor = antes)", "Valor por mês"], cw)
    linhas = [cab]
    for i, g in enumerate(graf, 1):
        best = i - 1 == i_best
        mt = _meses_ate(g.get("data"))
        valor = f"R$ {g['valor']:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        linhas.append([Paragraph(("<font color='#C27C00'><b>★ MELHOR</b></font><br/>" if best else "") + f"<b>{_e(g['regra'])}</b>", ST["b"]),
                       [Paragraph(f"<b>{_e(g.get('data') or '')}</b>" + (f" · {mt // 12}a {mt % 12}m" if mt else " · já"), ST["s"]), _barra(100 * mt / mx_t if mt else 2, cw[1] - 12, OURO_C if best else H("#8DA2D8"))],
                       [Paragraph(f"<b>{valor}</b> · {str(g.get('percentual') or '').replace('.', ',')}%", ST["s"]), _barra(100 * g["valor"] / mx_v, cw[2] - 12, OURO_C if best else MARROM)]])
        if best:
            est += [("BACKGROUND", (0, i), (-1, i), H("#FFF6D6")), ("BOX", (0, i), (-1, i), 1.1, OURO_C)]
    return _tab(linhas, cw, est, repeatRows=1)


GRUPOS = [("aprovado", "Tópicos aprovados", "ok", "Aprovado"), ("rejeitado", "Tópicos rejeitados (com o motivo)", "erro", "Rejeitado"),
          ("pendencia", "Tópicos com pendência: exigem documento ou correção", "alerta", "Pendência")]


def _anexo(anexo, sec):
    """Anexo: trechos dos documentos, separados em aprovados, rejeitados (motivo) e com pendência; cada um com o resumo do que foi encontrado e o que fazer."""
    out = [Spacer(1, 6)] + sec("Anexo — trechos dos documentos por tópico", "Prova documental")
    cont = {g: sum(1 for a in anexo if a.get("grupo") == g) for g, *_ in GRUPOS}
    out += [_linha([_pill(f"{cont['aprovado']} aprovado(s)", "ok", 120), "", _pill(f"{cont['rejeitado']} rejeitado(s)", "erro", 120), "", _pill(f"{cont['pendencia']} com pendência", "alerta", 130)],
                   [120, 6, 120, 6, 130]), Spacer(1, 6)]
    for g, titulo, tom, selo in GRUPOS:
        its = [a for a in anexo if a.get("grupo") == g]
        if not its:
            continue
        cor = TOM[tom][0]
        out += [Spacer(1, 4), Paragraph(f"<font color='{cor.hexval().replace('0x', '#')}'><b>{_e(titulo.upper())}</b></font>", ST["bb"]), Spacer(1, 4)]
        for a in its[:40]:
            iw = W - 24
            lin = [_linha([Paragraph(f"<b>{_e(a['topico'])}</b>", ST["b"]), _pill(selo, tom, 80)], [iw - 86, 86], [("ALIGN", (1, 0), (1, 0), "RIGHT")])]
            fonte = " · ".join(x for x in (str(a.get("documento") or ""), f"pág. {a['pagina']}" if a.get("pagina") else "") if x)
            if a.get("trecho"):
                q = _tab([[Paragraph(f"<i>“{_e(a['trecho'])}”</i>" + (f"<br/><font size='6.8' color='#4A5568'>{_e(fonte)}</font>" if fonte else ""), ST["b"])]], [iw],
                         [("BACKGROUND", (0, 0), (-1, -1), PAPEL), ("LINEBEFORE", (0, 0), (0, -1), 2.2, cor), ("LEFTPADDING", (0, 0), (-1, -1), 7), ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)])
                lin += [Spacer(1, 4), q]
            elif fonte:
                lin += [_p(f"Fonte: {fonte} (trecho não localizado na leitura)", "s")]
            if a.get("resumo"):
                lin += [Spacer(1, 3), Paragraph(f"<b>O que foi encontrado:</b> {_e(a['resumo'])}", ST["b"])]
            if a.get("motivo") and g != "aprovado":
                lin += [Spacer(1, 2), Paragraph(f"<b>{'Motivo da rejeição' if g == 'rejeitado' else 'Por quê'}:</b> {_e(a['motivo'])}", ST["b"])]
            lin += [Spacer(1, 2), Paragraph(f"<b>O que precisa ser feito:</b> {_e(a.get('fazer') or ('Nada: tópico comprovado.' if g == 'aprovado' else 'Nada a corrigir: o período não conta como especial, mas segue valendo como tempo comum.' if g == 'rejeitado' else 'Conferir com um profissional.'))}", ST["b"])]
            out += [KeepTogether([_card(lin, borda=cor, larg=0.8, pad=8)]), Spacer(1, 6)]
    return out
