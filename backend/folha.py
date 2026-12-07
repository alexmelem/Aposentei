"""Folha de pagamento do contador (dez/2026): cálculo mensal (INSS, IRRF, FGTS), férias, 13º e rescisão, e os documentos em PDF.
Sem envio ao governo: o app mostra valores e roteiro; o contador lança no eSocial, na DCTFWeb e no FGTS Digital."""
import calendar
from datetime import date, timedelta
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

SALARIO_MINIMO = 1621.00
INSS_FAIXAS = [(1621.00, .075), (2902.84, .09), (4354.27, .12), (8475.55, .14)]  # 2026, progressiva até o teto
IRRF_FAIXAS = [(2428.80, 0, 0), (2826.65, .075, 182.16), (3751.05, .15, 394.16), (4664.68, .225, 675.49), (float("inf"), .275, 908.73)]
IR_DEPENDENTE = 189.59
IR_SIMPLIFICADO = 607.20
PATRONAL, TERCEIROS = .20, .058
STATUS = ["aberta", "conferida", "fechada", "guias_pagas"]


def r2(v: float) -> float:
    return round(float(v) + 1e-9, 2)


def inss(base: float) -> float:
    total, ant = 0.0, 0.0
    for lim, al in INSS_FAIXAS:
        if base <= ant:
            break
        total += (min(base, lim) - ant) * al
        ant = lim
    return r2(total)


def _ir_tabela(base: float) -> float:
    for lim, al, ded in IRRF_FAIXAS:
        if base <= lim:
            return max(0.0, base * al - ded)
    return 0.0


def irrf(bruto: float, inss_v: float, dependentes: int = 0) -> float:
    """Menor imposto entre deduções legais e desconto simplificado; redução da Lei 15.270/2025 (isento até R$ 5.000, parcial até R$ 7.350)."""
    legal = _ir_tabela(bruto - inss_v - dependentes * IR_DEPENDENTE)
    simpl = _ir_tabela(bruto - IR_SIMPLIFICADO)
    imp = min(legal, simpl)
    if bruto <= 5000:
        imp = 0.0
    elif bruto <= 7350:
        imp = max(0.0, imp - max(0.0, 978.62 - 0.133145 * bruto))
    return r2(imp)


def _dias(comp: str):
    y, m = map(int, comp.split("-"))
    n = calendar.monthrange(y, m)[1]
    dom = sum(1 for d in range(1, n + 1) if date(y, m, d).weekday() == 6)
    return n - dom, dom


def calcular_funcionario(f: dict, lan: dict, comp: str) -> dict:
    sal = float(f.get("salario") or 0)
    hora = sal / 220
    uteis, dom = _dias(comp)
    he = hora * 1.5 * float(lan.get("he50") or 0) + hora * 2 * float(lan.get("he100") or 0)
    dsr = he / uteis * dom if uteis else 0
    noturno = hora * .2 * float(lan.get("noturno_horas") or 0)
    insal = SALARIO_MINIMO * float(lan.get("insalubridade_pct") or f.get("insalubridade_pct") or 0) / 100
    peric = sal * .30 if (lan.get("periculosidade") or f.get("periculosidade")) else 0
    faltas = sal / 30 * float(lan.get("faltas_dias") or 0)
    outros_p, outros_d = float(lan.get("outros_proventos") or 0), float(lan.get("outros_descontos") or 0)
    prov = [("Salário", sal), ("Horas extras", he), ("DSR sobre horas extras", dsr), ("Adicional noturno", noturno),
            ("Insalubridade", insal), ("Periculosidade", peric), ("Outros proventos", outros_p)]
    bruto = sal + he + dsr + noturno + insal + peric + outros_p - faltas
    vi = inss(bruto)
    ir = irrf(bruto, vi, int(f.get("dependentes") or 0))
    vt = min(sal * .06, float(f.get("vt_valor") or sal * .06)) if f.get("vt") else 0
    desc = [("Faltas", faltas), ("INSS", vi), ("IRRF", ir), ("Vale-transporte (6%)", vt), ("Outros descontos", outros_d)]
    tot_d = vi + ir + vt + outros_d
    return {"func_id": f["func_id"], "nome": f.get("nome"), "cpf": f.get("cpf"), "cargo": f.get("cargo"),
            "proventos": [(k, r2(v)) for k, v in prov if v], "descontos": [(k, r2(v)) for k, v in desc if v],
            "bruto": r2(bruto), "base_inss": r2(bruto), "inss": vi, "irrf": ir, "fgts": r2(bruto * .08), "liquido": r2(bruto - tot_d)}


def vencimentos(comp: str) -> dict:
    y, m = map(int, comp.split("-"))
    nx = date(y + (m == 12), m % 12 + 1, 1)
    d, uteis = nx, 0
    while True:  # salário até o 5º dia útil (sábado conta)
        if d.weekday() != 6:
            uteis += 1
            if uteis == 5:
                break
        d += timedelta(days=1)
    v20 = date(nx.year, nx.month, 20)
    while v20.weekday() >= 5:  # DCTFWeb e FGTS Digital: dia 20, antecipa para o dia útil anterior
        v20 -= timedelta(days=1)
    return {"salarios": d.isoformat(), "inss_irrf_dctfweb": v20.isoformat(), "fgts_digital": v20.isoformat()}


def calcular_folha(empresa: dict, funcs: list, lancamentos: dict, comp: str) -> dict:
    linhas = [calcular_funcionario(f, lancamentos.get(f["func_id"]) or {}, comp) for f in funcs]
    bruto = sum(x["bruto"] for x in linhas)
    simples = empresa.get("regime") == "simples"
    rat = float(empresa.get("rat_pct") or 2) / 100
    pat = 0 if simples else r2(bruto * (PATRONAL + rat + TERCEIROS))
    tot = {"funcionarios": len(linhas), "bruto": r2(bruto), "inss_segurados": r2(sum(x["inss"] for x in linhas)), "irrf": r2(sum(x["irrf"] for x in linhas)),
           "fgts": r2(sum(x["fgts"] for x in linhas)), "liquido": r2(sum(x["liquido"] for x in linhas)), "inss_patronal": pat}
    tot["dctfweb"] = r2(tot["inss_segurados"] + pat + tot["irrf"])
    venc = vencimentos(comp)
    guias = [{"guia": "DCTFWeb (DARF): INSS dos empregados" + ("" if simples else " + patronal, RAT e terceiros") + " + IRRF", "valor": tot["dctfweb"], "vencimento": venc["inss_irrf_dctfweb"],
              "onde": "eSocial (S-1200/S-1210 e fechamento S-1299) → DCTFWeb → emitir DARF"},
             {"guia": "FGTS Digital (GFD)", "valor": tot["fgts"], "vencimento": venc["fgts_digital"], "onde": "FGTS Digital → Gestão de guias → emitir guia da competência"},
             {"guia": "Salários líquidos", "valor": tot["liquido"], "vencimento": venc["salarios"], "onde": "pagamento aos empregados até o 5º dia útil"}]
    nota = "Empresa do Simples: a contribuição patronal entra no DAS (exceto anexo IV)." if simples else None
    return {"competencia": comp, "linhas": linhas, "totais": tot, "guias": guias, "vencimentos": venc, "nota": nota}


def avos(inicio: date, fim: date, ano: int) -> int:
    n = 0
    for m in range(1, 13):
        a, b = date(ano, m, 1), date(ano, m, calendar.monthrange(ano, m)[1])
        ini, fi = max(a, inicio), min(b, fim)
        if fi >= ini and (fi - ini).days + 1 >= 15:
            n += 1
    return n


def ferias(f: dict, dias: int = 30, abono: bool = False) -> dict:
    sal = float(f["salario"])
    gozo = dias - (10 if abono else 0)
    rem = sal / 30 * gozo
    terco = rem / 3
    ab = sal / 30 * 10 * (4 / 3) if abono else 0  # abono pecuniário + 1/3: sem INSS e sem IR
    vi = inss(rem + terco)
    ir = irrf(rem + terco, vi, int(f.get("dependentes") or 0))
    return {"proventos": [("Férias (" + str(gozo) + " dias)", r2(rem)), ("1/3 constitucional", r2(terco))] + ([("Abono pecuniário + 1/3 (10 dias)", r2(ab))] if abono else []),
            "descontos": [(k, v) for k, v in [("INSS", vi), ("IRRF", ir)] if v], "liquido": r2(rem + terco + ab - vi - ir), "gozo": gozo}


def decimo(f: dict, ano: int, parcela: int) -> dict:
    adm = date.fromisoformat(f["admissao"])
    fim = date.fromisoformat(f["demissao"]) if f.get("demissao") else date(ano, 12, 31)
    av = avos(adm, fim, ano)
    total = float(f["salario"]) / 12 * av
    if parcela == 1:
        return {"avos": av, "proventos": [(f"13º salário 1ª parcela ({av}/12)", r2(total / 2))], "descontos": [], "liquido": r2(total / 2), "prazo": f"{ano}-11-30"}
    vi = inss(total)
    ir = irrf(total, vi, int(f.get("dependentes") or 0))
    return {"avos": av, "proventos": [(f"13º salário integral ({av}/12)", r2(total))], "descontos": [("Adiantamento 1ª parcela", r2(total / 2))] + [(k, v) for k, v in [("INSS", vi), ("IRRF", ir)] if v],
            "liquido": r2(total / 2 - vi - ir), "prazo": f"{ano}-12-20"}


def rescisao(f: dict, data: date, motivo: str, aviso_indenizado: bool, saldo_fgts: float, ferias_vencidas: bool, adiantamento_13: float = 0) -> dict:
    sal = float(f["salario"])
    adm = date.fromisoformat(f["admissao"])
    anos = (data - adm).days // 365
    prov = [(f"Saldo de salário ({data.day} dias)", sal / 30 * data.day)]
    aviso_dias = min(90, 30 + 3 * anos) if motivo in ("sem_justa_causa", "acordo") and aviso_indenizado else 0
    if motivo == "acordo":
        aviso_dias //= 2
    proj = data + timedelta(days=aviso_dias)
    if aviso_dias:
        prov.append((f"Aviso prévio indenizado ({aviso_dias} dias)", sal / 30 * aviso_dias))
    if motivo != "justa_causa":
        for ano in range(data.year, proj.year + 1):  # 13º do ano da saída e, se o aviso projetar para o ano seguinte, os avos desse ano
            av = avos(max(adm, date(ano, 1, 1)), min(proj, date(ano, 12, 31)), ano)
            if av:
                prov.append((f"13º proporcional {ano} ({av}/12)", sal / 12 * av))
        ult = max(adm, date(proj.year if (proj.month, proj.day) >= (adm.month, adm.day) else proj.year - 1, adm.month, min(adm.day, 28)))
        meses = (proj.year - ult.year) * 12 + proj.month - ult.month - (proj.day < ult.day)
        y2, m2 = divmod(ult.month - 1 + meses, 12)
        resto = (proj - date(ult.year + y2, m2 + 1, min(ult.day, 28))).days + 1
        meses = min(12, meses + (resto >= 15))  # CLT art. 146: fração de 15 dias ou mais conta 1/12
        prop = sal / 12 * meses
        prov += [(f"Férias proporcionais ({meses}/12)", prop), ("1/3 sobre férias proporcionais", prop / 3)]
    if ferias_vencidas:
        prov += [("Férias vencidas", sal), ("1/3 sobre férias vencidas", sal / 3)]
    saldo = sal / 30 * data.day
    d13 = sum(v for k, v in prov if k.startswith("13º"))
    dep = int(f.get("dependentes") or 0)
    vi_s, vi_13 = inss(saldo), inss(d13)  # INSS e IRRF do saldo e do 13º calculados em separado (13º com tributação exclusiva)
    ir_s, ir_13 = irrf(saldo, vi_s, dep), irrf(d13, vi_13, dep)
    vi, ir = r2(vi_s + vi_13), r2(ir_s + ir_13 + float(adiantamento_13 or 0))  # adiantamento do 13º entra como desconto (somado ao total descontado)
    fgts_mes = (saldo + sal / 30 * aviso_dias + d13) * .08
    multa = {"sem_justa_causa": .40, "acordo": .20}.get(motivo, 0) * (float(saldo_fgts or 0) + fgts_mes)
    bruto = sum(v for _, v in prov)
    desc = [(k, v) for k, v in [("INSS sobre saldo", vi_s), ("INSS sobre 13º", vi_13), ("IRRF sobre saldo", ir_s), ("IRRF sobre 13º", ir_13),
                                ("Adiantamento do 13º (1ª parcela já paga)", r2(float(adiantamento_13 or 0)))] if v]
    return {"proventos": [(k, r2(v)) for k, v in prov if v], "descontos": desc, "liquido": r2(bruto - vi - ir),
            "fgts_mes": r2(fgts_mes), "multa_fgts": r2(multa), "prazo_pagamento": (data + timedelta(days=10)).isoformat(),
            "saque_fgts": {"sem_justa_causa": "100% do saldo + seguro-desemprego", "acordo": "80% do saldo, sem seguro-desemprego"}.get(motivo, "sem saque")}


# ---------------------------------------------------------------- PDF
_ST = ParagraphStyle("n", fontName="Helvetica", fontSize=9, leading=12)
_H = ParagraphStyle("h", fontName="Helvetica-Bold", fontSize=13, leading=16, spaceAfter=4)
_brl = lambda v: "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _tab(rows, widths, head=True):
    t = Table(rows, colWidths=widths)
    t.setStyle(TableStyle([("FONT", (0, 0), (-1, -1), "Helvetica", 8.5), ("GRID", (0, 0), (-1, -1), .3, colors.grey),
                           ("ALIGN", (1, 0), (-1, -1), "RIGHT")] + ([("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#EEEEEE")), ("FONT", (0, 0), (-1, 0), "Helvetica-Bold", 8.5)] if head else [])))
    return t


def _recibo(story, titulo, empresa, f, ref, d):
    story += [Paragraph(titulo, _H), Paragraph(f"Empregador: {empresa.get('razao')} · CNPJ {empresa.get('cnpj') or '—'}", _ST),
              Paragraph(f"Empregado: {f.get('nome')} · CPF {f.get('cpf') or '—'} · Cargo: {f.get('cargo') or '—'} · Referência: {ref}", _ST), Spacer(1, 6)]
    n = max(len(d["proventos"]), len(d["descontos"]))
    cel = lambda lst, i: [lst[i][0], _brl(lst[i][1])] if i < len(lst) else ["", ""]
    rows = [["Proventos", "Valor", "Descontos", "Valor"]] + [cel(d["proventos"], i) + cel(d["descontos"], i) for i in range(n)]
    rows.append(["", "", "Líquido a receber", _brl(d["liquido"])])
    story += [_tab(rows, [150, 80, 150, 80]), Spacer(1, 4)]
    if d.get("extra"):
        story.append(Paragraph(d["extra"], _ST))
    story += [Spacer(1, 18), Paragraph("Declaro ter recebido a importância líquida discriminada neste recibo.", _ST), Spacer(1, 22),
              Paragraph("_______________________________________ &nbsp;&nbsp; Data: ____/____/______", _ST), Paragraph("Assinatura do empregado", _ST)]


def pdf(titulo: str, empresa: dict, blocos: list) -> bytes:
    """blocos: ("recibo", func, ref, dados) | ("tabela", titulo, linhas, larguras) | ("texto", html) | ("quebra",)."""
    buf = BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=36, rightMargin=36, topMargin=36, bottomMargin=36, title=titulo)
    story = []
    for b in blocos:
        if b[0] == "recibo":
            _recibo(story, titulo, empresa, b[1], b[2], b[3])
        elif b[0] == "tabela":
            story += [Paragraph(b[1], _H), _tab(b[2], b[3]), Spacer(1, 10)]
        elif b[0] == "texto":
            story += [Paragraph(b[1], _ST), Spacer(1, 6)]
        elif b[0] == "quebra":
            story.append(PageBreak())
    story.append(Paragraph("Documento gerado pelo Aposentei! a partir dos dados informados pelo contador. Confira antes de assinar e lançar no eSocial.", ParagraphStyle("r", parent=_ST, fontSize=7, textColor=colors.grey)))
    doc.build(story)
    return buf.getvalue()


def brl(v: float) -> str:
    return _brl(v)
