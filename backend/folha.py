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


AFAST = {"incapacidade": "Auxílio por incapacidade temporária (B31)", "acidente": "Auxílio por incapacidade — acidente do trabalho (B91)",
         "maternidade": "Salário-maternidade (120 dias)", "outro": "Outro benefício do INSS"}


def afastamento_mes(f: dict, comp: str) -> dict:
    """Dias do mês com contrato suspenso pelo INSS (a empresa paga os 15 primeiros dias da incapacidade) e dias de salário-maternidade
    (a empresa paga e compensa na DCTFWeb). No acidente do trabalho o FGTS continua sendo depositado (Lei 8.036, art. 15, § 5º)."""
    ini_m, fim_m = date.fromisoformat(f"{comp}-01"), ultimo_dia(comp)
    inss = acid = mat = 0
    for a in f.get("afastamentos") or []:
        ini = date.fromisoformat(a["inicio"])
        fim = date.fromisoformat(a["fim"]) if a.get("fim") else None
        if a["tipo"] == "maternidade":
            fim = fim or ini + timedelta(days=119)
        else:
            ini = ini + timedelta(days=15) if a["tipo"] in ("incapacidade", "acidente") else ini
        a0, b0 = max(ini, ini_m), min(fim or fim_m, fim_m)
        n = (b0 - a0).days + 1 if b0 >= a0 else 0
        if n and b0 == fim_m:
            n += 30 - fim_m.day  # mês comercial de 30 dias (dia 31 não conta; fevereiro completa 30)
        if a["tipo"] == "maternidade":
            mat += n
        else:
            inss += n
            acid += n if a["tipo"] == "acidente" else 0
    return {"inss": min(30, inss), "acidente": min(30, acid), "maternidade": min(30, mat)}


def dias_no_mes(ini: date, fim: date, comp: str) -> int:
    """Dias de [ini, fim] dentro do mês, no mês comercial de 30 dias."""
    a0, b0 = max(ini, date.fromisoformat(f"{comp}-01")), min(fim, ultimo_dia(comp))
    n = (b0 - a0).days + 1 if b0 >= a0 else 0
    return min(30, n + (30 - ultimo_dia(comp).day if n and b0 == ultimo_dia(comp) else 0))


def calcular_funcionario(f: dict, lan: dict, comp: str) -> dict:
    sal_cheio = float(f.get("salario") or 0)
    af = afastamento_mes(f, comp) if f.get("afastamentos") else {"inss": 0, "acidente": 0, "maternidade": 0}
    # férias emitidas no app: os dias de gozo são pagos no recibo de férias, não na folha do mês (evita contar duas vezes no informe)
    ini_m, fim_m = date.fromisoformat(f"{comp}-01"), ultimo_dia(comp)
    fer = 0
    for p in f.get("ferias_periodos") or []:  # dias corridos de gozo dentro do mês (fevereiro e meses de 31 dias contam o real)
        a0, b0 = max(date.fromisoformat(p["inicio"]), ini_m), min(date.fromisoformat(p["inicio"]) + timedelta(days=int(p["dias"]) - 1), fim_m)
        fer += (b0 - a0).days + 1 if b0 >= a0 else 0
    fer = min(30, fer)
    # mês da rescisão: o saldo de salário é pago no termo de rescisão
    resc = 30 if f.get("demissao", "")[:7] == comp and f.get("motivo_saida") else 0
    trab = max(0, 30 - af["inss"] - af["maternidade"] - fer - resc)
    sal = sal_cheio if trab == 30 else sal_cheio / 30 * trab
    smat = sal_cheio / 30 * af["maternidade"]
    hora = sal_cheio / 220
    uteis, dom = _dias(comp)
    he = hora * 1.5 * float(lan.get("he50") or 0) + hora * 2 * float(lan.get("he100") or 0)
    dsr = he / uteis * dom if uteis else 0
    noturno = hora * .2 * float(lan.get("noturno_horas") or 0)
    insal = SALARIO_MINIMO * float(lan.get("insalubridade_pct") or f.get("insalubridade_pct") or 0) / 100 * trab / 30  # proporcional aos dias pagos pela empresa
    peric = sal * .30 if (lan.get("periculosidade") or f.get("periculosidade")) else 0
    faltas = sal / 30 * float(lan.get("faltas_dias") or 0)
    atrasos = hora * float(lan.get("atrasos_horas") or 0)  # dez/2026: atrasos e saídas antecipadas vindos do ponto
    outros_p, outros_d = float(lan.get("outros_proventos") or 0), float(lan.get("outros_descontos") or 0)
    prov = [("Salário" if trab == 30 else f"Salário ({trab} dias)", sal), ("Salário-maternidade (" + str(af["maternidade"]) + " dias)", smat), ("Horas extras", he), ("DSR sobre horas extras", dsr), ("Adicional noturno", noturno),
            ("Insalubridade", insal), ("Periculosidade", peric), ("Outros proventos", outros_p)]
    fer_v = sal_cheio / 30 * fer * 4 / 3  # remuneração das férias + 1/3 do mês: base do INSS, FGTS e DCTFWeb do mês (eSocial S-1200)
    if fer_v:
        prov.append((f"Férias + 1/3 ({fer} dias, pagas no recibo)", fer_v))
    bruto = sal + smat + he + dsr + noturno + insal + peric + outros_p - faltas - atrasos + fer_v
    vi = inss(bruto)
    ir = irrf(bruto, vi, int(f.get("dependentes") or 0))
    vt = min(sal * .06, float(f.get("vt_valor") or sal * .06)) if f.get("vt") and trab else 0
    # vale-alimentação (PAT): benefício sem INSS/FGTS/IR; a parte do funcionário é descontada (até 20%, art. 2º Decreto 10.854/2021)
    va_bruto = 0.0
    if f.get("va") and trab:
        if f.get("va_modo") == "diario":
            seg_sex = sum(1 for d in range(1, ultimo_dia(comp).day + 1) if date.fromisoformat(f"{comp}-{d:02d}").weekday() < 5)  # dias de segunda a sexta
            va_dias = float(lan["va_dias"]) if lan.get("va_dias") not in (None, "") else max(0, seg_sex - float(lan.get("faltas_dias") or 0))
            va_bruto = float(f.get("va_valor") or 0) * va_dias
        else:
            va_bruto = float(f.get("va_valor") or 0) * trab / 30
    va_desc = va_bruto * min(20.0, float(f.get("va_desconto_pct") or 0)) / 100
    fer_liq = 0.0
    if fer_v:  # já pago no recibo de férias, com INSS e IRRF próprios: desconta o líquido e o mês recolhe só a diferença
        vf = inss(fer_v)
        fer_liq = fer_v - vf - irrf(fer_v, vf, int(f.get("dependentes") or 0))
    desc = [("Faltas", faltas), ("Atrasos (ponto)", atrasos), ("INSS", vi), ("IRRF", ir), ("Vale-transporte (6%)", vt), (f"Vale-alimentação ({min(20.0, float(f.get('va_desconto_pct') or 0)):g}%)", va_desc),
            ("Outros descontos", outros_d), ("Férias já pagas no recibo (líquido)", fer_liq)]
    tot_d = vi + ir + vt + va_desc + outros_d + fer_liq
    return {"func_id": f["func_id"], "nome": f.get("nome"), "cpf": f.get("cpf"), "cargo": f.get("cargo"),
            "proventos": [(k, r2(v)) for k, v in prov if v], "descontos": [(k, r2(v)) for k, v in desc if v],
            "bruto": r2(bruto), "base_inss": r2(bruto), "inss": vi, "irrf": ir, "fgts": r2((bruto + sal_cheio / 30 * af["acidente"]) * .08), "liquido": r2(bruto - tot_d),
            "sal_maternidade": r2(smat), "dias_inss": af["inss"], "afastado": bool(af["inss"] or af["maternidade"]), "dias_ferias": fer, "ferias_valor": r2(fer_v), "rescisao_no_mes": bool(resc),
            "resc": (f.get("rescisao_mes") or {}) if resc else {}, "va_valor": r2(va_bruto), "va_desconto": r2(va_desc)}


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
    # termo de rescisão emitido no mês: saldo e 13º entram no INSS, IRRF, patronal e FGTS do mês (DCTFWeb e FGTS Digital); a multa vai na guia rescisória
    rs = [x["resc"] for x in linhas if x.get("resc")]
    r_base = sum(r.get("tributavel", 0) + r.get("decimo", 0) for r in rs)
    base_pat = bruto + r_base - sum(x.get("sal_maternidade", 0) for x in linhas)  # STF, Tema 72: sem contribuição patronal sobre o salário-maternidade
    pat = 0 if simples else r2(base_pat * (PATRONAL + rat + TERCEIROS))
    tot = {"funcionarios": len(linhas), "bruto": r2(bruto), "cpp": 0 if simples else r2(base_pat * PATRONAL), "rat": 0 if simples else r2(base_pat * rat),
           "terceiros": 0 if simples else r2(base_pat * TERCEIROS), "vt": r2(sum(v for x in linhas for k, v in x["descontos"] if k.startswith("Vale"))),
           "outros_descontos": r2(sum(v for x in linhas for k, v in x["descontos"] if k == "Outros descontos")), "inss_segurados": r2(sum(x["inss"] for x in linhas) + sum(r.get("inss", 0) + r.get("inss_13", 0) for r in rs)),
           "irrf": r2(sum(x["irrf"] for x in linhas) + sum(r.get("irrf", 0) + r.get("irrf_13", 0) for r in rs)),
           "fgts": r2(sum(x["fgts"] for x in linhas) + sum(r.get("fgts_mes", 0) for r in rs)), "rescisao_base": r2(r_base), "fgts_multa": r2(sum(r.get("multa", 0) for r in rs)), "liquido": r2(sum(x["liquido"] for x in linhas)), "inss_patronal": pat}
    tot["deducao_maternidade"] = r2(sum(x.get("sal_maternidade", 0) for x in linhas))  # salário-maternidade pago pela empresa: deduzido na DCTFWeb
    tot["dctfweb"] = r2(max(0, tot["inss_segurados"] + pat - tot["deducao_maternidade"]) + tot["irrf"])
    venc = vencimentos(comp)
    guias = [{"guia": "DCTFWeb (DARF): INSS dos empregados" + ("" if simples else " + patronal, RAT e terceiros") + " + IRRF", "valor": tot["dctfweb"], "vencimento": venc["inss_irrf_dctfweb"],
              "onde": "eSocial (S-1200/S-1210 e fechamento S-1299) → DCTFWeb → emitir DARF"},
             {"guia": "FGTS Digital (GFD)", "valor": tot["fgts"], "vencimento": venc["fgts_digital"], "onde": "FGTS Digital → Gestão de guias → emitir guia da competência"},
             *([{"guia": "FGTS Digital — guia rescisória (multa do FGTS)", "valor": tot["fgts_multa"], "vencimento": "até 10 dias da saída",
                 "onde": "FGTS Digital → Gestão de guias → guia rescisória do trabalhador"}] if tot["fgts_multa"] else []),
             {"guia": "Salários líquidos", "valor": tot["liquido"], "vencimento": venc["salarios"], "onde": "pagamento aos empregados até o 5º dia útil"}]
    nota = "Empresa do Simples: a contribuição patronal entra no DAS (exceto anexo IV)." if simples else None
    fers = [f"{x['nome']} ({x['dias_ferias']} dias)" for x in linhas if x.get("dias_ferias")]
    rescs = [x["nome"] for x in linhas if x.get("rescisao_no_mes")]
    if fers:
        nota = ((nota + " ") if nota else "") + f"Férias no mês, pagas no recibo de férias: {', '.join(fers)}."
    if rescs:
        nota = ((nota + " ") if nota else "") + f"Rescisão no mês, saldo de salário pago no termo: {', '.join(rescs)}" + (
            f" (verbas do termo somadas ao INSS, IRRF e FGTS do mês: base {brl(r_base)})." if r_base else ". Emita o termo de rescisão para somar as verbas às guias do mês.")
    afs = [x["nome"] for x in linhas if x.get("afastado")]
    if afs:
        nota = ((nota + " ") if nota else "") + f"Afastados pelo INSS no mês: {', '.join(afs)} (salário só dos dias pagos pela empresa; benefício pago pelo INSS)." + (
            f" Salário-maternidade de {brl(tot['deducao_maternidade'])} deduzido da DCTFWeb." if tot["deducao_maternidade"] else "")
    return {"competencia": comp, "linhas": linhas, "totais": tot, "guias": guias, "vencimentos": venc, "nota": nota}


def ultimo_dia(comp: str) -> date:
    y, m = map(int, comp.split("-"))
    return date(y, m, calendar.monthrange(y, m)[1])


CONTAS = {  # código e nome sugeridos (plano referencial); cada empresa pode salvar o próprio plano de contas
    "desp_salarios": "3.1.1.01 Salários e ordenados (despesa)", "salarios_pagar": "2.1.3.01 Salários a pagar", "inss_recolher": "2.1.4.01 INSS a recolher",
    "irrf_recolher": "2.1.4.02 IRRF a recolher", "vt_recuperar": "1.1.5.01 Vale-transporte a recuperar", "adiantamentos": "1.1.5.02 Adiantamentos a empregados",
    "desp_inss": "3.1.1.02 INSS patronal, RAT e terceiros (despesa)", "desp_fgts": "3.1.1.03 FGTS (despesa)", "fgts_recolher": "2.1.4.03 FGTS a recolher",
    "desp_ferias": "3.1.1.04 Férias e 1/3 (despesa)", "prov_ferias": "2.1.3.02 Provisão de férias", "desp_13": "3.1.1.05 13º salário (despesa)",
    "prov_13": "2.1.3.03 Provisão de 13º salário", "desp_encargos": "3.1.1.06 Encargos sobre provisões (despesa)", "prov_encargos": "2.1.3.04 Provisão de encargos sobre férias e 13º"}
CONTAS_NOME = {"desp_salarios": "Despesa de salários", "salarios_pagar": "Salários a pagar", "inss_recolher": "INSS a recolher", "irrf_recolher": "IRRF a recolher",
               "vt_recuperar": "Vale-transporte a recuperar", "adiantamentos": "Adiantamentos a empregados", "desp_inss": "Despesa de INSS da empresa",
               "desp_fgts": "Despesa de FGTS", "fgts_recolher": "FGTS a recolher", "desp_ferias": "Despesa de férias", "prov_ferias": "Provisão de férias",
               "desp_13": "Despesa de 13º", "prov_13": "Provisão de 13º", "desp_encargos": "Despesa de encargos sobre provisões", "prov_encargos": "Provisão de encargos"}


def contabil(calc: dict, empresa: dict) -> list:
    """Lançamentos contábeis da competência (partidas dobradas), prontos para o livro Diário e para importar no sistema contábil.
    Contas com código sugerido do plano referencial; o contador ajusta ao plano de contas da empresa."""
    t, d = calc["totais"], ultimo_dia(calc["competencia"]).strftime("%d/%m/%Y")
    ref = calc["competencia"][5:] + "/" + calc["competencia"][:4]
    simples = empresa.get("regime") == "simples"
    prov_f, prov_13 = r2(t["bruto"] / 12 * 4 / 3), r2(t["bruto"] / 12)
    enc = r2((prov_f + prov_13) * (.08 + (0 if simples else PATRONAL + float(empresa.get("rat_pct") or 2) / 100 + TERCEIROS)))
    pc = {**CONTAS, **{k: v for k, v in (empresa.get("plano_contas") or {}).items() if k in CONTAS and v}}
    L = [(pc["desp_salarios"], pc["salarios_pagar"], t["bruto"], f"Folha de pagamento {ref}"),
         (pc["salarios_pagar"], pc["inss_recolher"], t["inss_segurados"], f"INSS descontado dos empregados {ref}"),
         (pc["salarios_pagar"], pc["irrf_recolher"], t["irrf"], f"IRRF descontado dos empregados {ref}"),
         (pc["salarios_pagar"], pc["vt_recuperar"], t["vt"], f"Desconto de vale-transporte {ref}"),
         (pc["salarios_pagar"], pc["adiantamentos"], t["outros_descontos"], f"Outros descontos em folha {ref}"),
         (pc["desp_inss"], pc["inss_recolher"], t["inss_patronal"], f"Contribuição da empresa {ref}"),
         (pc["desp_fgts"], pc["fgts_recolher"], t["fgts"], f"FGTS da competência {ref}"),
         (pc["desp_ferias"], pc["prov_ferias"], prov_f, f"Provisão mensal de férias {ref}"),
         (pc["desp_13"], pc["prov_13"], prov_13, f"Provisão mensal de 13º {ref}"),
         (pc["desp_encargos"], pc["prov_encargos"], enc, f"FGTS{'' if simples else ' e INSS'} sobre provisões {ref}")]
    return [{"data": d, "debito": a, "credito": b, "valor": v, "historico": h} for a, b, v, h in L if v]


def receita(calc: dict, empresa: dict) -> list:
    """Valores por código de receita para conferir a DCTFWeb e o DARF (os totais do eSocial S-1200/S-1299 devem bater)."""
    t, simples = calc["totais"], empresa.get("regime") == "simples"
    L = [("1082", "Contribuição dos segurados empregados", t["bruto"], t["inss_segurados"])]
    if not simples:
        L += [("1138", "Contribuição patronal (20%)", t["bruto"], t["cpp"]), ("1646", f"GILRAT/RAT ajustado ({float(empresa.get('rat_pct') or 2):g}%)", t["bruto"], t["rat"]),
              ("FPAS", "Outras entidades e fundos (terceiros, 5,8% — códigos conforme o FPAS da empresa)", t["bruto"], t["terceiros"])]
    if t.get("deducao_maternidade"):
        L.append(("DED", "Dedução: salário-maternidade pago pela empresa", t["deducao_maternidade"], -t["deducao_maternidade"]))
    L.append(("0561", "IRRF sobre rendimentos do trabalho assalariado", t["bruto"], t["irrf"]))
    return [{"codigo": c, "descricao": d, "base": r2(b), "valor": v} for c, d, b, v in L]


def informe(ano: int, linhas: list, eventos: list) -> dict:
    """Comprovante de Rendimentos Pagos e de IRRF (modelo da Receita): salários das folhas fechadas do ano, férias, 13º e rescisão emitidos no app.
    linhas: [(competencia, linha do funcionário)]; eventos: férias/13º/rescisão gravados na emissão do recibo."""
    trib = sum(l["bruto"] for _, l in linhas)
    inss_v = sum(l["inss"] for _, l in linhas)
    ir = sum(l["irrf"] for _, l in linhas)
    isento = d13 = inss13 = ir13 = 0.0
    p1 = sum(e["valores"].get("decimo", 0) for e in eventos if e["tipo"] == "decimo_1")
    tem_p2 = any(e["tipo"] in ("decimo_2", "rescisao") for e in eventos)
    fechados = {c for c, l in linhas if l.get("ferias_valor")}
    for e in eventos:
        v = e["valores"]
        if e["tipo"] == "ferias" and e.get("ref", "")[:7] in fechados:  # já somadas na folha fechada do mês: só o abono (isento) entra aqui
            isento += v.get("isento", 0)
            continue
        trib, inss_v, ir, isento = trib + v.get("tributavel", 0), inss_v + v.get("inss", 0), ir + v.get("irrf", 0), isento + v.get("isento", 0)
        d13, inss13, ir13 = d13 + v.get("decimo", 0) * (e["tipo"] != "decimo_1"), inss13 + v.get("inss_13", 0), ir13 + v.get("irrf_13", 0)
    if not tem_p2:
        d13 += p1  # só a 1ª parcela paga no ano: entra no 13º, sem desconto (o imposto vem na 2ª)
    meses = sorted({c for c, _ in linhas})
    falta = [f"{m:02d}/{ano}" for m in range(1, 13) if f"{ano}-{m:02d}" not in meses]
    return {"ano": ano, "tributaveis": r2(trib), "previdencia": r2(inss_v), "irrf": r2(ir), "isentos": r2(isento), "decimo_bruto": r2(d13),
            "decimo_inss": r2(inss13), "decimo_liquido": r2(d13 - inss13), "decimo_irrf": r2(ir13), "meses": meses, "meses_sem_folha": falta}


def _mais_anos(d: date, n: int) -> date:
    return date(d.year + n, d.month, min(d.day, 28) if d.month == 2 else d.day)


def ferias_situacao(f: dict, hoje: date) -> dict:
    """Período aquisitivo em aberto mais antigo e o limite para conceder as férias (fim do período concessivo, CLT art. 134).
    Passou do limite: férias em dobro (art. 137). "Perto de vencer o 2º período" = faltam 60 dias ou menos para esse limite."""
    base = date.fromisoformat(f["ferias_quitadas_ate"]) + timedelta(days=1) if f.get("ferias_quitadas_ate") else date.fromisoformat(f["admissao"])
    fim_aq, limite = _mais_anos(base, 1) - timedelta(days=1), _mais_anos(base, 2) - timedelta(days=1)
    vencidos = 0
    while _mais_anos(base, vencidos + 1) - timedelta(days=1) < hoje and vencidos < 10:
        vencidos += 1
    dias = (limite - hoje).days
    return {"periodo_inicio": base.isoformat(), "periodo_fim": fim_aq.isoformat(), "limite": limite.isoformat(), "dias_para_limite": dias,
            "periodos_vencidos": vencidos, "alerta": vencidos >= 1 and dias <= 60, "em_dobro": dias < 0}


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


# PLR (Lei 10.101/2000): tributação exclusiva na fonte, tabela própria e anual (sem INSS e sem FGTS). Tabela vigente desde 05/2025.
PLR_TABELA = [(7640.80, 0, 0), (9922.28, .075, 573.06), (13167.00, .15, 1317.23), (16380.38, .225, 2304.76), (float("inf"), .275, 3123.78)]


def ir_plr(valor_ano: float) -> float:
    """IR da PLR sobre o total recebido no ano (a tabela é anual: o 2º pagamento soma o 1º e desconta o IR já retido)."""
    for teto, aliq, ded in PLR_TABELA:
        if valor_ano <= teto:
            return r2(max(0.0, valor_ano * aliq - ded))
    return 0.0


def plr_dividir(funcs: list, modo: str, base: float, valores: dict) -> dict:
    """Divide a PLR: 'percentual'/'total' rateiam a base proporcional ao salário; 'igual' dá o mesmo valor a cada um; 'individual' usa o valor de cada um."""
    if modo == "individual":
        return {f["func_id"]: r2(float(valores.get(f["func_id"]) or 0)) for f in funcs}
    if modo == "igual":
        return {f["func_id"]: r2(base) for f in funcs}
    soma = sum(float(f.get("salario") or 0) for f in funcs) or 1
    return {f["func_id"]: r2(base * float(f.get("salario") or 0) / soma) for f in funcs}
