"""Conferência de enquadramento tributário (contábil e empresa): lê as notas fiscais e o extrato do Simples, confere o anexo,
o Fator R e a alíquota, compara Simples, Lucro Presumido e Lucro Real e entrega a cartilha de passo a passo.
Tabelas: LC 123/2006, Anexos I a V (redação da LC 155/2016). Valores estimados; a decisão final é do contador."""
from datetime import date

import motores as _m
from motores import _a, _brl, _n, _p, _res, Entrada

# faixa: (limite RBT12, alíquota nominal, parcela a deduzir, parte do ISS/ICMS na alíquota)
ANEXOS = {
    "I": [(180e3, .04, 0, .34), (360e3, .073, 5940, .34), (720e3, .095, 13860, .335), (1.8e6, .107, 22500, .335), (3.6e6, .143, 87300, .335), (4.8e6, .19, 378000, 0)],
    "II": [(180e3, .045, 0, .32), (360e3, .078, 5940, .32), (720e3, .10, 13860, .32), (1.8e6, .112, 22500, .32), (3.6e6, .147, 85500, .325), (4.8e6, .30, 720000, 0)],
    "III": [(180e3, .06, 0, .335), (360e3, .112, 9360, .32), (720e3, .135, 17640, .325), (1.8e6, .16, 35640, .325), (3.6e6, .21, 125640, .335), (4.8e6, .33, 648000, 0)],
    "IV": [(180e3, .045, 0, .445), (360e3, .09, 8100, .40), (720e3, .102, 12420, .40), (1.8e6, .14, 39780, .40), (3.6e6, .22, 183780, .40), (4.8e6, .33, 828000, 0)],
    "V": [(180e3, .155, 0, .14), (360e3, .18, 4500, .17), (720e3, .195, 9900, .19), (1.8e6, .205, 17100, .21), (3.6e6, .23, 62100, .235), (4.8e6, .305, 540000, 0)],
}
PIS_COFINS_I = .155  # parte do PIS e da COFINS no Anexo I (revenda de produto monofásico sai do DAS)
ATIV = {"comercio": ("Comércio (revenda de mercadorias)", "I", .08, .12), "industria": ("Indústria (fabricação)", "II", .08, .12),
        "servico_iii": ("Serviço do Anexo III (manutenção, academia, agência, laboratório)", "III", .32, .32),
        "servico_fator_r": ("Serviço intelectual com Fator R (TI, engenharia, consultoria, saúde, arquitetura)", "V", .32, .32),
        "servico_iv": ("Serviço do Anexo IV (construção, limpeza, vigilância, advocacia)", "IV", .32, .32)}
REGIMES = {"simples": "Simples Nacional", "presumido": "Lucro Presumido", "real": "Lucro Real", "mei": "MEI"}
ENCARGO_FOLHA = .278  # 20% patronal + RAT médio de 2% + terceiros 5,8% (fora do Simples e no Anexo IV)


def cbs_ibs_esperado(regime: str, data, valor: float):
    """Destaque esperado de CBS e IBS na nota pelo ano de emissão (LC 214/2025). None = não se exige destaque.
    Devolve (cbs, ibs); valor None = só a presença é conferida (alíquota cheia ainda não fixada)."""
    if not data or valor <= 0 or data.year < 2026:
        return None
    if data.year == 2026:
        return None if regime in ("simples", "mei") else (round(valor * 0.009, 2), round(valor * 0.001, 2))
    if regime in ("simples", "mei"):
        return None  # a partir de 2027 vai dentro do DAS (salvo opção pelo regime regular)
    return (None, round(valor * 0.001, 2) if data.year <= 2028 else None)


def _faixa(anexo: str, rbt12: float):
    for i, f in enumerate(ANEXOS[anexo]):
        if rbt12 <= f[0]:
            return i, f
    return len(ANEXOS[anexo]) - 1, ANEXOS[anexo][-1]


def efetiva(anexo: str, rbt12: float) -> float:
    if rbt12 <= 0:
        return ANEXOS[anexo][0][1]
    _, (_, nom, ded, _) = _faixa(anexo, rbt12)
    return max((rbt12 * nom - ded) / rbt12, 0)


def _pct(x: float) -> str:
    return f"{x * 100:.2f}%".replace(".", ",")


def enquadramento(d, hoje):
    ativ = d.get("atividade") if d.get("atividade") in ATIV else None
    rbt12, folha12 = _n(d.get("receita_12m")), _n(d.get("folha_12m"))
    if not ativ or rbt12 <= 0:
        raise Entrada("Informe a atividade principal e o faturamento dos últimos 12 meses (RBT12).")
    nome_at, anexo_base, pres_ir, pres_cs = ATIV[ativ]
    regime = d.get("regime_atual") if d.get("regime_atual") in REGIMES else "simples"
    anexo_decl = str(d.get("anexo_declarado") or "").upper().replace("ANEXO", "").strip() or None
    aliq_decl = _n(d.get("aliquota_aplicada")) / 100
    _tem = lambda k: str(d.get(k) if d.get(k) is not None else "").strip() != ""
    iss = _n(d.get("iss_municipal")) / 100 if _tem("iss_municipal") else .05
    icms = _n(d.get("icms_efetivo")) / 100 if _tem("icms_efetivo") else .07  # sem o dado: ICMS efetivo médio de 7% (já com créditos)
    margem = (_n(d.get("margem_lucro")) or 10) / 100
    compras = _n(d.get("compras_12m"))
    mono = min(_n(d.get("receita_monofasica_pct")), 100) / 100
    exporta = min(_n(d.get("receita_exportacao_pct")), 100) / 100
    fator_r = folha12 / rbt12
    anexo_ok = ("III" if fator_r >= .28 else "V") if ativ == "servico_fator_r" else anexo_base
    achados, rot, blocos = [], [], []

    # ---------------------------------------------------------------- enquadramento atual
    limite = rbt12 > 4.8e6
    if regime == "mei" and rbt12 > 81000:
        achados.append(_a("erro", f"Faturamento de {_brl(rbt12)} passa o limite do MEI (R$ 81.000,00 no ano): a empresa precisa migrar para o Simples (ME)."))
    if regime == "simples" and limite:
        achados.append(_a("erro", "Faturamento acima de R$ 4,8 milhões: a empresa está fora do limite do Simples e deve sair no mês seguinte ao excesso."))
    elif regime == "simples" and rbt12 > 3.6e6:
        achados.append(_a("alerta", "Acima do sublimite de R$ 3,6 milhões: ISS e ICMS saem do DAS e são pagos à parte."))
    if regime == "simples" and anexo_decl and anexo_decl != anexo_ok:
        achados.append(_a("erro", f"O DAS está no Anexo {anexo_decl}, mas a atividade informada" + (f" com Fator R de {_pct(fator_r)}" if ativ == "servico_fator_r" else "")
                          + f" é do Anexo {anexo_ok}. Confira o CNAE e a descrição das notas."))
    elif regime == "simples" and anexo_decl:
        achados.append(_a("ok", f"Anexo {anexo_decl} confere com a atividade informada."))
    ef = efetiva(anexo_ok, rbt12)
    fi, fx = _faixa(anexo_ok, rbt12)
    if regime == "simples" and aliq_decl:
        dif = aliq_decl - ef
        achados.append(_a("ok" if abs(dif) <= .001 else "erro", f"Alíquota aplicada de {_pct(aliq_decl)}; a efetiva correta no Anexo {anexo_ok}, faixa {fi + 1}, é {_pct(ef)}"
                          + ("." if abs(dif) <= .001 else f": diferença de {_brl(abs(dif) * rbt12 / 12)} por mês {'paga a mais' if dif > 0 else 'paga a menos (risco de cobrança)'}.")))
    if ativ == "servico_fator_r":
        falta = max(.28 * rbt12 - folha12, 0)
        achados.append(_a("ok" if fator_r >= .28 else "alerta", f"Fator R de {_pct(fator_r)} (folha de 12 meses ÷ faturamento de 12 meses): "
                          + ("acima de 28%, tributa no Anexo III." if fator_r >= .28 else f"abaixo de 28%, cai no Anexo V. Faltam {_brl(falta)} de folha em 12 meses ({_brl(falta / 12)} por mês) para ir ao Anexo III.")))
    # notas fiscais: soma e alíquota de ISS/ICMS destacada
    notas = [r for r in (d.get("linhas") or []) if _n(r.get("valor")) > 0]
    esperado_tributo = ef * fx[3] if regime == "simples" else 0
    if notas:
        tot = sum(_n(r.get("valor")) for r in notas)
        achados.append(_a("ok", f"{len(notas)} nota{'s' if len(notas) > 1 else ''} conferida{'s' if len(notas) > 1 else ''}, somando {_brl(tot)}."))
        rm = _n(d.get("receita_mes"))
        if rm and abs(tot - rm) > max(rm * .01, 1):
            achados.append(_a("alerta", f"As notas somam {_brl(tot)} e a receita declarada no mês é {_brl(rm)}: confira nota faltando ou receita sem nota."))
        if esperado_tributo:
            dif_n = [r for r in notas if _n(r.get("aliquota")) and abs(_n(r.get("aliquota")) / 100 - esperado_tributo) > .0005]
            nome_t = "ICMS" if anexo_ok in ("I", "II") else "ISS"
            if dif_n:
                achados.append(_a("erro", f"{len(dif_n)} nota(s) com alíquota de {nome_t} diferente da esperada no Simples ({_pct(esperado_tributo)}): "
                                  + ", ".join(f"nº {r.get('numero') or '?'} ({str(r.get('aliquota')).replace('.', ',')}%)" for r in dif_n[:6]) + ". Corrija a alíquota na emissão."))
            elif any(_n(r.get("aliquota")) for r in notas):
                achados.append(_a("ok", f"A alíquota de {nome_t} das notas confere com a faixa atual ({_pct(esperado_tributo)})."))
        # destaque de CBS e IBS nas notas (reforma tributária): o regime anterior (ISS/ICMS, PIS/Cofins) continua conferido acima
        falta, errado = [], []
        for r in notas:
            esp = cbs_ibs_esperado(regime, _m._data(r.get("data")), _n(r.get("valor")))
            if not esp:
                continue
            for k, e in zip(("cbs", "ibs"), esp):
                v = _n(r.get(k))
                if not v:
                    falta.append(f"{r.get('numero') or '?'} ({k.upper()})")
                elif e is not None and abs(v - e) > max(0.05, e * 0.01):
                    errado.append(f"{r.get('numero') or '?'} ({k.upper()} {_brl(v)}, esperado {_brl(e)})")
        if falta:
            achados.append(_a("alerta", f"Nota(s) sem destaque de CBS/IBS: {', '.join(falta[:8])}. Em 2026 o destaque com as obrigações acessórias é o que dispensa o recolhimento (LC 214/2025)."))
        if errado:
            achados.append(_a("alerta", f"Destaque de CBS/IBS diferente do esperado: {', '.join(errado[:8])}. Em 2026: CBS 0,9% e IBS 0,1% do valor; em 2027–2028: IBS 0,1%."))
        if not falta and not errado and any(cbs_ibs_esperado(regime, _m._data(r.get("data")), _n(r.get("valor"))) for r in notas):
            achados.append(_a("ok", "As notas trazem o destaque de CBS e IBS esperado para o ano."))
        sem_cnae = [r for r in notas if str(r.get("descricao") or "").strip() == ""]
        if sem_cnae:
            achados.append(_a("alerta", f"{len(sem_cnae)} nota(s) sem descrição do serviço ou produto: a descrição define o anexo e o código do serviço."))

    # ---------------------------------------------------------------- comparação dos regimes (12 meses)
    encargo_folha = folha12 * ENCARGO_FOLHA
    base_trib = rbt12 * (1 - exporta)  # exportação: sem PIS, COFINS, ISS e ICMS (no Simples, a parte desses tributos sai do DAS)
    servico = ativ.startswith("servico")
    tributo_local = base_trib * (iss if servico else icms)
    simples = None
    if not limite:
        das = rbt12 * ef - (mono * rbt12 * ef * PIS_COFINS_I if ativ in ("comercio", "industria") else 0) - exporta * rbt12 * ef * (fx[3] + (.155 if not servico else .16))
        simples = das + (encargo_folha if anexo_ok == "IV" else 0) + (tributo_local if rbt12 > 3.6e6 else 0)  # acima do sublimite ISS/ICMS saem do DAS
    lp_ir = rbt12 * pres_ir
    pres = (lp_ir * .15 + max(lp_ir - 240000, 0) * .10 + rbt12 * pres_cs * .09 + base_trib * (1 - mono) * .0365 + tributo_local + encargo_folha)
    lucro = rbt12 * margem
    real = (lucro * .15 + max(lucro - 240000, 0) * .10 + lucro * .09 + max(base_trib * (1 - mono) * .0925 - compras * .0925, 0) + tributo_local + encargo_folha)
    opcoes = [(k, v) for k, v in (("simples", simples), ("presumido", pres), ("real", real)) if v is not None]
    melhor = min(opcoes, key=lambda x: x[1])
    atual = dict(opcoes).get(regime if regime != "mei" else "simples")
    comp = {"titulo": "Comparação dos regimes (12 meses)", "itens": []}
    for k, v in opcoes:
        comp["itens"].append({"rotulo": REGIMES[k] + (" — o menor custo" if k == melhor[0] else "") + (" (atual)" if k == regime else ""),
                              "valor": f"{_brl(v)} no ano · {_pct(v / rbt12)} do faturamento" + (f" · {_brl(v - melhor[1])} a mais que o melhor" if k != melhor[0] else "")})
    comp["itens"].append({"rotulo": "Premissas", "valor": f"Real com margem de lucro de {_pct(margem)} e créditos de PIS/COFINS sobre {_brl(compras)} de compras; "
                          f"{'ISS' if servico else 'ICMS'} de {_pct(iss if servico else icms)}; encargos da folha de {_pct(ENCARGO_FOLHA)} fora do Simples."})
    blocos.append(comp)
    if atual is not None and melhor[0] != (regime if regime != "mei" else "simples") and atual - melhor[1] > 0:
        achados.append(_a("alerta", f"{REGIMES[melhor[0]]} sairia {_brl(atual - melhor[1])} mais barato em 12 meses do que o regime atual. A troca de regime só vale em janeiro (opção no primeiro DAS ou DARF do ano)."))
    elif not (regime == "mei" and rbt12 > 81000):  # MEI acima do limite já tem o erro de migração
        achados.append(_a("ok", f"O regime atual ({REGIMES[regime]}) é o de menor custo com os números informados."))

    # ---------------------------------------------------------------- como pagar menos, dentro da lei
    eco = {"titulo": "Como pagar menos, dentro da lei", "itens": []}
    if ativ == "servico_fator_r" and fator_r < .28 and not limite:
        falta = .28 * rbt12 - folha12
        ef3 = efetiva("III", rbt12)
        ganho = rbt12 * (ef - ef3) - falta * .11  # pró-labore a mais paga 11% de INSS do sócio
        eco["itens"].append({"rotulo": "Fator R (Anexo V para III)", "valor": f"aumentar o pró-labore em {_brl(falta / 12)} por mês leva a alíquota de {_pct(ef)} para {_pct(ef3)}; "
                             + (f"economia líquida de cerca de {_brl(ganho)} no ano (já descontado o INSS de 11% do sócio)." if ganho > 0 else "o custo do pró-labore a mais supera a economia.")})
    if ativ in ("comercio", "industria") and regime == "simples":
        eco["itens"].append({"rotulo": "Produto monofásico ou com ICMS-ST", "valor": ("já descontado: " if mono else "se vende bebida, cosmético, autopeça, remédio ou combustível, ")
                             + "segregue essas receitas no PGDAS-D: PIS e COFINS (e o ICMS, se houver ST) saem do DAS."})
    if exporta:
        eco["itens"].append({"rotulo": "Exportação", "valor": "declare a receita de exportação separada: no Simples, PIS, COFINS, ISS e ICMS saem do cálculo."})
    if regime == "simples" and fi >= 3 and melhor[0] != "simples":
        eco["itens"].append({"rotulo": "Faixa alta do Simples", "valor": f"na faixa {fi + 1} a alíquota efetiva é {_pct(ef)}: compare com o {REGIMES[melhor[0]]} antes de janeiro."})
    eco["itens"].append({"rotulo": "Retenções", "valor": "confira ISS e INSS retidos pelo tomador nas notas: o que foi retido deve ser abatido do DAS ou da guia do mês."})
    blocos.append(eco)
    blocos.append({"titulo": "Enquadramento conferido", "itens": [
        {"rotulo": "Atividade", "valor": nome_at}, {"rotulo": "Regime atual", "valor": REGIMES[regime]},
        {"rotulo": "Anexo correto", "valor": f"Anexo {anexo_ok}, faixa {fi + 1}" + (f" (Fator R {_pct(fator_r)})" if ativ == "servico_fator_r" else "")},
        {"rotulo": "Alíquota efetiva correta", "valor": _pct(ef) + (f" · {'ICMS' if anexo_ok in ('I', 'II') else 'ISS'} dentro do DAS: {_pct(esperado_tributo)}" if esperado_tributo else "")},
        ]})
    # ---------------------------------------------------------------- reforma tributária (2026-2027)
    clientes = d.get("clientes") or ""
    ref = {"titulo": "Reforma tributária: o que muda para esta empresa", "itens": [
        {"rotulo": "2026 (teste)", "valor": ("no Simples não há destaque nem cobrança da CBS de 0,9% e do IBS de 0,1% neste ano (LC 214/2025, regras de transição de 2026)." if regime in ("simples", "mei") else
                                            "as notas já destacam CBS de 0,9% e IBS de 0,1%; quem cumpre as obrigações acessórias fica dispensado de recolher e o valor é abatido de PIS/COFINS (LC 214/2025, regras de transição de 2026).")},
        {"rotulo": "2027", "valor": "PIS e COFINS acabam e entra a CBS; o IBS segue em 0,1% até 2028 e a troca de ICMS e ISS pelo IBS vai até 2033 (EC 132/2023; LC 214/2025)."}]}
    if regime == "simples":
        ref["itens"] += [
            {"rotulo": "Fim do regime de caixa", "valor": "desde 1º/01/2027 a receita do Simples conta na emissão da nota, não no recebimento; o que ficou a receber em 31/12/2026 entra na apuração de dezembro de 2026 (Res. CGSN 194/2026)."},
            {"rotulo": "IBS e CBS por fora (Simples híbrido)", "valor": "o optante pode recolher IBS e CBS pelo regime regular, fora do DAS, e dar crédito integral ao cliente empresa; a escolha é semestral e irretratável no semestre (LC 123/2006, com a redação da LC 214/2025)."
                                                                          + (" Como os clientes são em maioria empresas, vale simular: o cliente do regime regular só aproveita, dentro do DAS, o crédito do percentual do anexo." if clientes == "empresas" else
                                                                             " Como os clientes são em maioria consumidores finais, ficar com tudo no DAS costuma ser mais simples e barato." if clientes == "consumidor" else "")},
            {"rotulo": "Prazos", "valor": "opção para 2027 de 01/09 a 30/10/2026 no Portal do Simples; cancelamento de 03/11 a 20/12/2026 (Res. CGSN 194/2026)."
                                          + (" A janela de cancelamento está aberta." if date(2026, 11, 3) <= hoje <= date(2026, 12, 20) else "")}]
        if clientes == "empresas":
            achados.append(_a("alerta", "Clientes em maioria empresas: simule o IBS e a CBS por fora do DAS para o próximo semestre; o crédito maior pode valer mais que a economia do DAS (LC 214/2025)."))
    blocos.append(ref)
    # ---------------------------------------------------------------- lucros e dividendos (Lei 15.270/2025)
    lucro_mes = _n(d.get("lucros_mes"))
    if lucro_mes:
        irrf = lucro_mes * .10 if lucro_mes > 50000 else 0
        blocos.append({"titulo": "Lucros e dividendos aos sócios", "itens": [
            {"rotulo": "Maior distribuição a um sócio no mês", "valor": _brl(lucro_mes)},
            {"rotulo": "IR retido na fonte", "valor": (f"{_brl(irrf)} (10% sobre todo o valor, porque passou de R$ 50 mil no mês) (Lei 9.250/1995, art. 6º-A, incluído pela Lei 15.270/2025)." if irrf else
                                                     "isento: até R$ 50 mil por mês, da mesma empresa ao mesmo sócio (Lei 9.250/1995, art. 6º-A).")},
            {"rotulo": "Imposto mínimo anual", "valor": "se a renda do sócio no ano passar de R$ 600 mil, há imposto mínimo de até 10% na declaração, com redutor quando a empresa já pagou muito IRPJ e CSLL (Lei 9.250/1995, arts. 16-A e 16-B)."},
            {"rotulo": "Lucros até 2025", "valor": "lucros apurados até 2025 e com distribuição aprovada até 31/12/2025 seguem isentos, desde que pagos nas condições da ata (Lei 15.270/2025)."}]})
        if irrf:
            achados.append(_a("alerta", f"Distribuição de {_brl(lucro_mes)} no mês a um sócio: retenção de {_brl(irrf)} de IR. Distribuir até R$ 50 mil por mês evita a retenção, mas o imposto mínimo anual pode alcançar a renda acima de R$ 600 mil (Lei 15.270/2025)."))

    # ---------------------------------------------------------------- cartilha de passo a passo
    rot += [_p("Cartão CNPJ", "Confira o CNAE principal e os secundários: cada nota deve sair com o código do serviço ou produto ligado ao CNAE certo (LC 123/2006, art. 18, § 4º)."),
            _p("PGDAS-D", f"No próximo DAS, declare no Anexo {anexo_ok} com a receita segregada por atividade" + (", produto monofásico e ST" if ativ in ("comercio", "industria") else "") + " (Res. CGSN 140/2018)." if regime == "simples" else "Mantenha a apuração mensal e as obrigações do regime atual em dia: DCTFWeb e EFD-Contribuições (IN RFB 2.005/2021)."),
            _p("Emissor de notas", f"Ajuste a alíquota de {'ICMS' if anexo_ok in ('I', 'II') else 'ISS'} das notas para {_pct(esperado_tributo)} (faixa atual) e revise todo mês, porque a faixa muda com o faturamento (LC 123/2006, art. 18, § 1º)." if esperado_tributo else "Revise o código do serviço e a alíquota municipal em cada nota (LC 116/2003, lista de serviços).")]
    if ativ == "servico_fator_r":
        rot.append(_p("Folha e pró-labore", "Mantenha a folha de 12 meses (salários + pró-labore + FGTS) em pelo menos 28% do faturamento e confira o Fator R todo mês antes do DAS (LC 123/2006, art. 18, § 5º-M)."))
    if any(x["nivel"] == "erro" for x in achados):
        rot.append(_p("Correção", "Retifique o PGDAS-D dos meses com anexo ou alíquota errada: o que foi pago a mais pode ser compensado ou restituído em até 5 anos (Res. CGSN 140/2018; CTN, art. 168)."))
    if melhor[0] != (regime if regime != "mei" else "simples"):
        rot.append(_p("Janeiro", f"Para mudar para o {REGIMES[melhor[0]]}, faça a opção no primeiro pagamento do ano (DAS ou DARF de janeiro); antes, refaça esta conferência com o fechamento de dezembro (LC 123/2006, art. 16, § 2º; Lei 9.430/1996, art. 26)."))
    if regime == "simples":
        rot.append(_p("Portal do Simples", "Decida se o IBS e a CBS serão pagos no DAS ou por fora no próximo semestre, olhando quem são os clientes; com o fim do regime de caixa, emita a nota na data do faturamento (LC 214/2025; Res. CGSN 194/2026)."))
    else:
        rot.append(_p("Emissor de notas", "Destaque CBS e IBS em cada nota e entregue as obrigações acessórias: em 2026 isso dispensa o recolhimento do teste (LC 214/2025, regras de transição de 2026)."))
    if lucro_mes > 50000:
        rot.append(_p("Distribuição de lucros", "Planeje os pagamentos aos sócios mês a mês: acima de R$ 50 mil no mês a empresa retém 10% e recolhe por DARF até o último dia útil do mês seguinte (Lei 9.250/1995, art. 6º-A)."))
    rot.append(_p("Todo mês", "Envie as notas do mês e o extrato do PGDAS-D aqui no app para conferir faixa, alíquota e notas antes de pagar (LC 123/2006, art. 18)."))
    resumo = [("Regime atual", REGIMES[regime]), ("Anexo correto", f"Anexo {anexo_ok}"), ("Alíquota efetiva", _pct(ef)),
              ("Menor custo", f"{REGIMES[melhor[0]]} ({_brl(melhor[1])} no ano)")] + ([("Fator R", _pct(fator_r))] if ativ == "servico_fator_r" else [])
    return _res("Conferência de enquadramento tributário" + (f" — {d['empresa']}" if d.get("empresa") else ""), resumo, achados, rot,
                {"colunas": ["Regime", "Custo em 12 meses", "% do faturamento"], "linhas": [[REGIMES[k], _brl(v), _pct(v / rbt12)] for k, v in opcoes]},
                aviso="Estimativa com as tabelas da LC 123/2006 (LC 155/2016) e as alíquotas federais de hoje; a partir de 2027 a CBS substitui PIS/COFINS e os números mudam. ICMS, ISS e incentivos estaduais variam: confirme com a legislação local antes de mudar de regime.",
                blocos=blocos)


_opc = lambda d: [{"v": k, "r": v} for k, v in d.items()]
_m.ESQUEMAS["enquadramento"] = {
    "intro": "Envie as notas fiscais (XML ou PDF) e o extrato do PGDAS-D: o app preenche o que conseguir ler. Confira e complete o resto.",
    "campos": [{"id": "empresa", "rotulo": "Empresa (razão social)", "tipo": "texto"},
               {"id": "cnae", "rotulo": "CNAE principal", "tipo": "texto"},
               {"id": "atividade", "rotulo": "Atividade principal", "tipo": "opcao", "opcoes": [{"v": k, "r": v[0]} for k, v in ATIV.items()]},
               {"id": "regime_atual", "rotulo": "Regime atual", "tipo": "opcao", "opcoes": _opc(REGIMES)},
               {"se": {"regime_atual": ["simples"]}, "id": "anexo_declarado", "rotulo": "Anexo usado no DAS (I a V, se Simples)", "tipo": "texto"},
               {"se": {"regime_atual": ["simples"]}, "id": "aliquota_aplicada", "rotulo": "Alíquota efetiva aplicada no DAS (%)", "tipo": "numero"},
               {"id": "receita_12m", "rotulo": "Faturamento dos últimos 12 meses (RBT12)", "tipo": "moeda"},
               {"id": "receita_mes", "rotulo": "Receita do mês das notas", "tipo": "moeda"},
               {"id": "folha_12m", "rotulo": "Folha dos últimos 12 meses (salários, pró-labore e FGTS)", "tipo": "moeda"},
               {"se": {"atividade": ["servico_iii", "servico_fator_r", "servico_iv"]}, "id": "iss_municipal", "rotulo": "Alíquota do ISS no município (%, para serviços)", "tipo": "numero"},
               {"se": {"atividade": ["comercio", "industria"]}, "id": "icms_efetivo", "rotulo": "ICMS efetivo sobre as vendas (%, para comércio e indústria)", "tipo": "numero"},
               {"se": {"atividade": ["comercio", "industria"]}, "id": "receita_monofasica_pct", "rotulo": "Parte das vendas com produto monofásico ou ICMS-ST (%)", "tipo": "numero"},
               {"id": "receita_exportacao_pct", "rotulo": "Parte da receita com exportação (%)", "tipo": "numero"},
               {"id": "margem_lucro", "rotulo": "Margem de lucro real estimada (%, para comparar com o Lucro Real)", "tipo": "numero"},
               {"id": "clientes", "rotulo": "Quem compra da empresa, na maior parte", "tipo": "opcao", "opcoes": [{"v": "empresas", "r": "Outras empresas"}, {"v": "consumidor", "r": "Pessoas físicas (consumidor final)"}, {"v": "misto", "r": "Metade de cada"}]},
               {"id": "lucros_mes", "rotulo": "Maior lucro pago a um sócio num mês (deixe vazio se não distribui)", "tipo": "moeda"},
               {"id": "compras_12m", "rotulo": "Compras e insumos com crédito de PIS/COFINS em 12 meses", "tipo": "moeda"}],
    "tabela": [{"id": "numero", "rotulo": "Nº da nota", "tipo": "texto"}, {"id": "data", "rotulo": "Data", "tipo": "data"},
               {"id": "descricao", "rotulo": "Serviço ou produto", "tipo": "texto"}, {"id": "valor", "rotulo": "Valor", "tipo": "moeda"},
               {"id": "aliquota", "rotulo": "Alíquota ISS/ICMS na nota (%)", "tipo": "numero"},
               {"id": "cbs", "rotulo": "CBS destacada na nota (R$)", "tipo": "moeda", "opcional": True}, {"id": "ibs", "rotulo": "IBS destacado na nota (R$)", "tipo": "moeda", "opcional": True}],
    "tabela_titulo": "Notas fiscais do mês", "tabela_ajuda": "Uma linha por nota. A leitura das notas preenche sozinha; confira o valor e a alíquota de cada uma.",
    "docs": ["nf", "pgdas", "cartao_cnpj"]}
_m.DOC_REQ.update({"nf": ("Notas fiscais emitidas (XML ou PDF)", ["número e data", "descrição do serviço ou produto", "valor", "código do serviço ou CFOP", "alíquota de ISS ou ICMS", "CBS e IBS destacados (a partir de 2026)"]),
                   "pgdas": ("Extrato do PGDAS-D ou DAS", ["período de apuração", "receita bruta dos 12 meses (RBT12)", "anexo e atividade declarados", "alíquota efetiva e valor do DAS"]),
                   "cartao_cnpj": ("Cartão CNPJ", ["CNAE principal e secundários", "natureza jurídica", "opção pelo Simples"])})
_m._FUN["enquadramento"] = enquadramento
_m.MOTOR_DE["conferencia-enquadramento"] = "enquadramento"
_m.BASE_LEGAL["enquadramento"] = ["LC 123/2006, arts. 3º, 13, 18 e Anexos I a V (LC 155/2016)", "LC 123/2006, art. 18, §§ 5º-J e 5º-M (Fator R)",
                                  "Lei 9.249/1995, art. 15, e Lei 9.430/1996 (Lucro Presumido)", "Lei 10.637/2002 e Lei 10.833/2003 (PIS/COFINS não cumulativos)",
                                  "LC 116/2003 (ISS)", "EC 132/2023 e LC 214/2025 (CBS e IBS)", "Res. CGSN 194/2026 (prazos de 2027 e fim do regime de caixa)",
                                  "Lei 15.270/2025 (IR sobre lucros e dividendos e imposto mínimo)"]
for _f in _m.ESQUEMAS["enquadramento"]["campos"] + _m.ESQUEMAS["enquadramento"]["tabela"]:
    _m.ROTULOS.setdefault(_f["id"], _f["rotulo"].split(" (")[0])
