"""BPC/LOAS por caso: condições sociais (Lei 8.742/1993, art. 20 e 20-B; Decreto 6.214/2007). O foco é a família, a renda, a deficiência ou idade,
o CadÚnico e os gastos que mostram a necessidade — não o CNIS. Estimativa de apoio; a decisão é do INSS após avaliação."""
import io
from datetime import date
from xml.sax.saxutils import escape as _e

CAT_GASTO = {"remedio": "Remédios", "fralda": "Fraldas e higiene", "alimentacao": "Alimentação especial", "tratamento": "Tratamento e terapias",
             "consulta": "Consultas e exames", "transporte": "Transporte para tratamento", "outro": "Outro"}
DEDUTIVEIS = {"remedio", "fralda", "alimentacao", "tratamento", "consulta"}  # art. 20-B, § 2º: gastos médicos e com tratamento não fornecidos pelo SUS


def _r(v) -> str:
    return "R$ " + f"{float(v or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _idade(nasc: date, hoje: date) -> int:
    return hoje.year - nasc.year - ((hoje.month, hoje.day) < (nasc.month, nasc.day))


# documento → tipo guardado (consumidor e pasta do cliente do escritório) e tipos que contam como enviado
DOCS = {"rg_cpf": ("Documento com foto e CPF de todos da casa", {"rg_cpf", "rg", "cnh", "cpf"}), "residencia": ("Comprovante de residência", {"residencia", "comprovante"}),
        "cadunico": ("Folha resumo do CadÚnico atualizada (CRAS)", {"cadunico"}), "renda": ("Comprovantes de renda de quem mora junto (ou declaração de que não tem renda)", {"renda"}),
        "laudos": ("Laudos médicos com CID, exames, receitas e relatórios de terapias", {"laudos", "laudo", "exame", "atestado"}),
        "receitas": ("Receitas, notas fiscais e negativa do SUS para os gastos com saúde", {"receitas"})}


def avaliar(d: dict, fam: dict, hoje: date, enviados: set | None = None) -> dict:
    """d: dados do caso (nascimento, condicao, deficiencia, cadunico, gastos, moradia). fam: resultado de _bpc_calc (renda do grupo)."""
    sm, lim = fam["salario_minimo"], fam["limit"]
    req = []
    # 1) idade ou deficiência
    nasc = None
    try:
        nasc = date.fromisoformat(d.get("nascimento") or "")
    except ValueError:
        pass
    idade = _idade(nasc, hoje) if nasc else None
    if (d.get("condicao") or "idoso") == "idoso":
        ok = idade is not None and idade >= 65
        req.append({"id": "idade", "titulo": "Idade de 65 anos ou mais", "status": "ok" if ok else ("falta" if idade is not None else "informar"),
                    "texto": (f"{idade} anos." if ok else f"{idade} anos: faltam {65 - idade} ano(s); até lá, avalie o BPC por deficiência, se houver." if idade is not None else "Informe a data de nascimento."),
                    "fundamento": "Lei 8.742/1993, art. 20, caput"})
    else:
        df = d.get("deficiencia") or {}
        longo = bool(df.get("longo_prazo"))
        laudo = bool(df.get("laudos"))
        req.append({"id": "deficiencia", "titulo": "Impedimento de longo prazo (2 anos ou mais)", "status": "ok" if longo and laudo else "atencao" if longo else "falta",
                    "texto": ("Impedimento de longo prazo informado, com laudos." if longo and laudo else "Impedimento informado, mas sem laudos: junte laudos com CID, início e limitações do dia a dia."
                              if longo else "Informe se o impedimento (físico, mental, intelectual ou sensorial) dura ou deve durar 2 anos ou mais."),
                    "fundamento": "Lei 8.742/1993, art. 20, §§ 2º e 10; avaliação biopsicossocial (§ 6º)"})
    # 2) renda por pessoa
    n, tot = fam["counted_n"], fam["counted_total"]
    gastos = [g for g in d.get("gastos") or [] if float(g.get("valor") or 0) > 0]
    dedut = round(sum(float(g["valor"]) for g in gastos if g.get("categoria") in DEDUTIVEIS and not g.get("sus")), 2)
    pc = fam["per_capita"]
    pc_aj = round(max(tot - dedut, 0) / n, 2) if n else pc
    if pc <= lim:
        st, tx = "ok", f"Renda por pessoa de {_r(pc)}, dentro de 1/4 do salário mínimo ({_r(lim)})."
    elif pc_aj <= sm / 2:
        st, tx = "atencao", (f"Renda por pessoa de {_r(pc)} passa de 1/4 do mínimo, mas, descontando {_r(dedut)} de gastos com saúde não fornecidos pelo SUS, fica em {_r(pc_aj)}, "
                             f"até 1/2 salário mínimo ({_r(sm / 2)}): cabe pedir a ampliação do critério, com prova dos gastos e da vulnerabilidade.")
    else:
        st, tx = "falta", f"Renda por pessoa de {_r(pc)} (ou {_r(pc_aj)} com os gastos) acima de 1/2 salário mínimo: o pedido tende a ser negado, salvo prova forte de miserabilidade."
    req.append({"id": "renda", "titulo": "Renda por pessoa da família", "status": st, "texto": tx,
                "fundamento": "Lei 8.742/1993, art. 20, §§ 3º, 11 e 11-A, e art. 20-B"})
    # 3) CadÚnico
    cu = d.get("cadunico") or {}
    meses = None
    try:
        a = date.fromisoformat(cu.get("atualizado_em") or "")
        meses = (hoje.year - a.year) * 12 + hoje.month - a.month
    except ValueError:
        pass
    if not cu.get("inscrito"):
        req.append({"id": "cadunico", "titulo": "CadÚnico", "status": "falta", "texto": "Sem inscrição no CadÚnico: faça no CRAS antes do pedido (sem ele o INSS não analisa).",
                    "fundamento": "Decreto 6.214/2007, art. 12"})
    else:
        ok = meses is not None and meses <= 24
        req.append({"id": "cadunico", "titulo": "CadÚnico", "status": "ok" if ok else "atencao",
                    "texto": f"Atualizado há {meses} mês(es)." if ok else ("Atualização com mais de 2 anos: atualize no CRAS antes de pedir." if meses is not None else "Informe a data da última atualização (deve ter menos de 2 anos)."),
                    "fundamento": "Decreto 6.214/2007, art. 12, § 2º"})
    # 4) gastos que ajudam a comprovar
    req.append({"id": "gastos", "titulo": "Gastos que comprovam a necessidade", "status": "ok" if gastos else "informar",
                "texto": (f"{len(gastos)} gasto(s) informados, {_r(dedut)} por mês com saúde fora do SUS. Guarde receitas, notas e a negativa do SUS (ou da farmácia popular)."
                          if gastos else "Informe remédios, fraldas, alimentação especial, terapias, consultas e transporte para tratamento, com valor por mês."),
                "fundamento": "Lei 8.742/1993, art. 20-B, II e § 2º"})
    ks = ["rg_cpf", "residencia", "cadunico", "renda"] + (["laudos"] if (d.get("condicao") or "idoso") != "idoso" else []) + (["receitas"] if gastos else [])
    env = enviados or set()
    docs = [{"kind": k, "titulo": DOCS[k][0], "enviado": bool(env & DOCS[k][1])} for k in ks]
    ok_all = all(r["status"] == "ok" for r in req)
    alerta = any(r["status"] == "falta" for r in req)
    return {"requisitos": req, "idade": idade, "renda": {"por_pessoa": pc, "por_pessoa_com_gastos": pc_aj, "gastos_dedutiveis": dedut, "limite_quarto": lim,
                                                          "limite_meio": round(sm / 2, 2), "pessoas": n, "renda_total": tot},
            "situacao": "Cumpre os requisitos informados" if ok_all else "Há requisito em falta" if alerta else "Cumpre com pontos a reforçar",
            "documentos": docs, "relatorio_social": relatorio_social(d, fam, req, idade)}


def relatorio_social(d: dict, fam: dict, req: list, idade) -> str:
    mo = d.get("moradia") or {}
    partes = [f"Requerente{' com ' + str(idade) + ' anos' if idade is not None else ''}, "
              + ("idoso(a)." if (d.get("condicao") or "idoso") == "idoso" else f"pessoa com deficiência ({(d.get('deficiencia') or {}).get('descricao') or 'descrever'}).")]
    partes.append(f"Grupo familiar de {fam['counted_n']} pessoa(s) para a conta da renda, com renda total de {_r(fam['counted_total'])} e {_r(fam['per_capita'])} por pessoa.")
    itens_mo = [x for x in [mo.get("tipo"), f"{mo.get('comodos')} cômodo(s)" if mo.get("comodos") else "", "sem saneamento básico" if mo.get("sem_saneamento") else "",
                            "área de risco" if mo.get("risco") else "", mo.get("obs") or ""] if x]
    if itens_mo:
        partes.append("Moradia: " + "; ".join(x for x in [mo.get("tipo"), f"{mo.get('comodos')} cômodo(s)" if mo.get("comodos") else "", "sem saneamento básico" if mo.get("sem_saneamento") else "",
                                                          "área de risco" if mo.get("risco") else "", mo.get("obs") or ""] if x) + ".")
    gs = [g for g in d.get("gastos") or [] if float(g.get("valor") or 0) > 0]
    if gs:
        partes.append("Gastos mensais com a condição: " + "; ".join(f"{CAT_GASTO.get(g.get('categoria'), 'Outro')}: {g.get('descricao') or ''} {_r(float(g['valor']))}{' (não fornecido pelo SUS)' if not g.get('sus') else ''}" for g in gs) + ".")
    falt = [r["titulo"] for r in req if r["status"] != "ok"]
    if falt:
        partes.append("Pontos a reforçar: " + "; ".join(falt) + ".")
    return " ".join(partes)


def pdf(nome: str, emissao: str, av: dict, fam: dict, aviso: str, logo_png: bytes | None = None) -> bytes:
    from reportlab.lib import colors as C
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    GRAF, OURO = C.HexColor("#3A4350"), C.HexColor("#E2C878")
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm, title="BPC/LOAS")
    b = ParagraphStyle("b", fontName="Helvetica", fontSize=9.5, leading=13)
    t = ParagraphStyle("t", parent=b, fontName="Helvetica-Bold", fontSize=15, textColor=GRAF, spaceAfter=4)
    h = ParagraphStyle("h", parent=b, fontName="Helvetica-Bold", fontSize=11.5, textColor=GRAF, spaceBefore=8, spaceAfter=3)
    p = ParagraphStyle("p", parent=b, fontSize=8, leading=10.5, textColor=C.HexColor("#555555"))
    W = A4[0] - 36 * mm
    st = TableStyle([("BOX", (0, 0), (-1, -1), 0.6, GRAF), ("INNERGRID", (0, 0), (-1, -1), 0.25, C.HexColor("#DDD6C3")), ("BACKGROUND", (0, 0), (-1, 0), C.HexColor("#FBF5E3")),
                     ("LINEBELOW", (0, 0), (-1, 0), 1.2, OURO), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.5), ("VALIGN", (0, 0), (-1, -1), "TOP")])
    el = [Image(io.BytesIO(logo_png), width=34 * mm, height=12 * mm, kind="proportional", hAlign="LEFT"), Spacer(1, 4 * mm)] if logo_png else []
    el += [Paragraph(_e(emissao), p), Paragraph("BPC/LOAS — análise das condições sociais", t), Paragraph(f"Requerente: {_e(nome or '—')} · {_e(av['situacao'])}", b)]
    st_txt = {"ok": "Cumpre", "atencao": "Reforçar", "falta": "Falta", "informar": "Informar"}
    rows = [["Requisito", "Situação", "O que encontramos", "Fundamento"]] + [[Paragraph(_e(r["titulo"]), b), st_txt[r["status"]], Paragraph(_e(r["texto"]), b), Paragraph(_e(r["fundamento"]), p)] for r in av["requisitos"]]
    tb = Table(rows, colWidths=[W * x for x in (0.2, 0.11, 0.45, 0.24)])
    tb.setStyle(st)
    el += [Paragraph("Requisitos", h), tb, Paragraph("Grupo familiar", h)]
    fr = [["Pessoa", "Parentesco", "Renda", "Entra na conta"], ["Requerente", "—", f"{_r(fam['own_income'])}", "Sim"]]
    fr += [[Paragraph(_e(m.get("name") or ""), b), Paragraph(_e(m.get("relation_label") or ""), b), f"{_r(m['income'])}", "Sim" if m["counted"] else Paragraph(_e("Não: " + m["reason"]), p)] for m in fam["members"]]
    tf = Table(fr, colWidths=[W * x for x in (0.3, 0.22, 0.15, 0.33)])
    tf.setStyle(st)
    el += [tf, Paragraph("Relatório social", h), Paragraph(_e(av["relatorio_social"]), b), Paragraph("Documentos para o pedido", h)]
    el += [Paragraph(("<b>Enviado:</b> " if x["enviado"] else "<b>Falta:</b> ") + _e(x["titulo"]), b) for x in av["documentos"]]
    el += [Spacer(1, 5 * mm), Paragraph(_e(aviso), p)]
    doc.build(el)
    return buf.getvalue()
