"""Motor de Conferência v1 (Motor_Conferencia_Regras_v1): 12 regras de núcleo (CF), 13 eixos de revisão (RV) e
7 regras de pagamento (PG) com as 7 situações por competência (ST). Determinístico e sem IA: recebe o que a leitura
extraiu (com âncora e confiança) e devolve resultado em três estados. Não calcula valor de benefício, não dá
percentual de chance e não conclui direito.

Contrato de regra: identificador, versão, entrada, parâmetro (com versão da base), cálculo com memória, saída em um
dos três estados, âncora obrigatória, limiar de confiança e conduta de falha.
"""
import re
import unicodedata
from datetime import date, timedelta

MOTOR_VERSAO = "1.0.0"
LIMIAR = 0.85
ESTADOS = ("comprovado", "divergente", "ausente")
PENDENCIAS = ("documento_faltante", "pagina_ilegivel", "divergencia", "conferencia_humana")
SITUACOES = {"ST-01": "pago", "ST-02": "nao_pago", "ST-03": "pago_a_menor", "ST-04": "pago_a_maior",
             "ST-05": "pago_em_duplicidade", "ST-06": "em_analise", "ST-07": "sem_informacao"}
TRECHO_MAX = 200
# parâmetros padrão; a base curada sobrescreve e o resultado grava a versão que forneceu cada um
PARAMETROS = {"carencia_minima": 180, "graca_meses": 12,
              "ppp_pontos_exposicao": ["agente", "intensidade", "tecnica", "epc", "epi_eficaz"]}
PROIBIDAS = [r"\d\s*%", r"\bpor\s*cento\b", r"\bchance", r"\bprobabilidade", r"valor\s+d[eo]\s+benef[ií]cio", r"direito\s+adquirido",
             r"expectativa\s+de\s+direito"]

REGRAS = {
    "CF-01": "Tempo de contribuição", "CF-02": "Carência", "CF-03": "Qualidade de segurado", "CF-04": "Vínculo sem data de fim",
    "CF-05": "Período concomitante", "CF-06": "Remuneração ausente", "CF-07": "Tempo especial por exposição",
    "CF-08": "Divergência entre CNIS e PPP", "CF-09": "Salário de contribuição por competência", "CF-10": "Data de início do benefício",
    "CF-11": "Renda mensal entre cálculo e pagamento", "CF-12": "Desconto aplicado no pagamento",
    "RV-01": "Tempo de contribuição não computado", "RV-02": "Vínculo não reconhecido", "RV-03": "Remuneração não considerada",
    "RV-04": "Atividade especial não convertida", "RV-05": "Período rural não computado", "RV-06": "Carência averbada de forma diversa",
    "RV-07": "Data de início divergente", "RV-08": "Reajuste não aplicado", "RV-09": "Desconto não autorizado", "RV-10": "Cumulação indevida",
    "RV-11": "Cálculo de renda mensal", "RV-12": "Dados cadastrais divergentes", "RV-13": "Pagamento em competência indevida",
    "PG-01": "Competência devida", "PG-02": "Competência paga", "PG-03": "Diferença por competência", "PG-04": "Duplicidade",
    "PG-05": "Data de pagamento", "PG-06": "Consignação e desconto", "PG-07": "Lacuna de informação",
}
VERSAO_REGRA = {k: "1" for k in REGRAS}


class SemAncora(Exception):
    """TMC-01: nenhuma regra grava resultado sem âncora."""


# ---------------------------------------------------------------- utilidades
def _d(s):
    return date.fromisoformat(s) if s else None


def _br(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _comp_br(c: str) -> str:
    return f"{c[5:7]}/{c[:4]}"


def _reais(c: int) -> str:
    s = f"{abs(c) / 100:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return ("-" if c < 0 else "") + s


def _norm(t: str) -> str:
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\b(ltda|me|epp|s/?a|eireli|cia)\b", " ", t)
    return re.sub(r"[^a-z0-9]+", " ", t).strip()


def _ancora(a: dict | None, doc: str = "") -> dict | None:
    if not a or a.get("pagina") in (None, "") or not str(a.get("trecho") or "").strip():
        return None
    return {"documento": a.get("documento") or doc, "pagina": int(a["pagina"]), "trecho": str(a["trecho"])[:TRECHO_MAX], "posicao": a.get("posicao")}


def _conf(*xs) -> float:
    v = [float(x.get("confianca", 1.0)) for x in xs if isinstance(x, dict)]
    return round(min(v), 4) if v else 1.0


def _comps(ini: date, fim: date) -> list:
    out, y, m = [], ini.year, ini.month
    while (y, m) <= (fim.year, fim.month):
        out.append(f"{y:04d}-{m:02d}")
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def _add_meses(c: str, n: int) -> str:
    y, m = int(c[:4]), int(c[5:7]) + n
    y, m = y + (m - 1) // 12, (m - 1) % 12 + 1
    return f"{y:04d}-{m:02d}"


def _merge(intervalos: list) -> tuple:
    """Une períodos sobrepostos. Devolve (unidos, descontados) com a sobreposição listada (CF-01, TMC-06)."""
    xs = sorted(intervalos, key=lambda p: p[0])
    out, desc = [], []
    for ini, fim, ref in xs:
        if out and ini <= out[-1][1] + timedelta(days=1):
            if ini <= out[-1][1]:
                desc.append({"de": ini, "ate": min(fim, out[-1][1]), "vinculo": ref, "com": out[-1][2]})
            out[-1] = (out[-1][0], max(out[-1][1], fim), out[-1][2])
        else:
            out.append((ini, fim, ref))
    return out, desc


def _amd(dias_por_intervalo: list) -> tuple:
    """Soma em anos, meses e dias pela contagem civil de cada intervalo; sem arredondamento: o resto em dias fica em dias."""
    a = m = d = 0
    for ini, fim in dias_por_intervalo:
        fim1 = fim + timedelta(days=1)
        yy, mm, dd = fim1.year - ini.year, fim1.month - ini.month, fim1.day - ini.day
        if dd < 0:
            mm -= 1
            prev = date(fim1.year, fim1.month, 1) - timedelta(days=1)
            dd += prev.day
        if mm < 0:
            yy, mm = yy - 1, mm + 12
        a, m, d = a + yy, m + mm, d + dd
    m, d = m + d // 30, d % 30
    return a + m // 12, m % 12, d


# ---------------------------------------------------------------- construção do resultado (contrato de saída, Tabela 10)
def resultado(regra: str, estado: str, itens: list, ancoras: list, memoria: str, confianca: float, base: str,
              pendencia: dict | None = None, valores: dict | None = None, parametro: dict | None = None) -> dict:
    if estado not in ESTADOS:
        raise ValueError(estado)
    anc = [a for a in (_ancora(x) for x in ancoras) if a]
    if estado != "ausente" and not anc:
        raise SemAncora(regra)
    if estado in ("ausente", "divergente") and not pendencia:
        pendencia = {"tipo": "documento_faltante" if estado == "ausente" else "divergencia", "acao": "Enviar o documento que comprova o item."}
    r = {"regra": {"id": regra, "nome": REGRAS[regra], "versao": VERSAO_REGRA[regra], "motor": MOTOR_VERSAO, "base": base},
         "estado": estado, "itens": itens, "ancora": anc, "memoria": memoria, "valores": valores or {}, "pendencia": pendencia,
         "confianca": confianca, "parametro": {**(parametro or {}), "base": base} if parametro else None, "automatico": True}
    if confianca < LIMIAR:  # TMC-03: não vira afirmação; o calculado fica como registro interno e abre conferência humana
        r.update({"registro_interno": {"estado": estado, "memoria": memoria}, "estado": "ausente", "automatico": False,
                  "memoria": "Leitura com ressalva: o item vai para conferência da equipe antes de entrar no relatório.",
                  "pendencia": {"tipo": "conferencia_humana", "acao": "Nenhuma ação sua. A equipe confere este item em até 2 dias úteis."}})
    return r


def _falta(regra: str, base: str, oque: str, doc: str) -> dict:
    return resultado(regra, "ausente", [], [], f"{oque} não aparece no documento enviado.", 1.0, base,
                     {"tipo": "documento_faltante", "acao": f"Enviar {doc}, em foto nítida ou PDF."})


def _fim_ultima(v: dict) -> str | None:
    """Vínculo sem data de fim: dia 1º do mês da última remuneração do próprio vínculo (AAAA-MM -> AAAA-MM-01)."""
    u = str(v.get("ultima_competencia") or "")[:7]
    return f"{u}-01" if re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", u) and v.get("inicio") and f"{u}-01" >= v["inicio"] else None


def _com_fim(e) -> list:
    """Vínculos com fim; os sem fim entram com o fim estimado pela última remuneração (marcados com fim_estimado)."""
    out = []
    for v in (e.get("cnis") or {}).get("vinculos") or []:
        if v.get("inicio") and v.get("fim"):
            out.append(v)
        elif v.get("inicio") and _fim_ultima(v):
            out.append({**v, "fim": _fim_ultima(v), "fim_estimado": True})
    return out


# ---------------------------------------------------------------- regras de núcleo
def cf01(e, p, base):
    vs = _com_fim(e)
    if not vs:
        return _falta("CF-01", base, "Período com início e fim", "o CNIS completo")
    unidos, desc = _merge([(_d(v["inicio"]), _d(v["fim"]), v.get("id") or v.get("empregador")) for v in vs])
    a, m, d = _amd([(i, f) for i, f, _ in unidos])
    mem = (f"Somados {len(vs)} períodos do CNIS: " + "; ".join(f"{_br(_d(v['inicio']))} a {_br(_d(v['fim']))}" for v in vs) +
           ("".join(f". {v.get('empregador')}: sem data de fim no CNIS, considerado até {_br(_d(v['fim']))} (dia 1º do mês da última remuneração)" for v in vs if v.get("fim_estimado")) if any(v.get("fim_estimado") for v in vs) else "") +
           (". Descontado por concomitância: " + "; ".join(f"{_br(x['de'])} a {_br(x['ate'])} ({x['vinculo']} com {x['com']})" for x in desc) if desc else ". Sem concomitância.") +
           f" Total: {a} anos, {m} meses e {d} dias.")
    return resultado("CF-01", "comprovado", [{"id": v.get("id"), "descricao": v.get("empregador")} for v in vs], [v.get("ancora") for v in vs], mem, _conf(*vs), base,
                     valores={"anos": a, "meses": m, "dias": d, "descontados": [{"de": x["de"].isoformat(), "ate": x["ate"].isoformat()} for x in desc]})


def _com_recolhimento(e):
    return [c for c in (e.get("cnis") or {}).get("competencias") or [] if (c.get("recolhido_centavos") or c.get("remuneracao_centavos") or 0) > 0]


def cf02(e, p, base):
    cs = _com_recolhimento(e)
    todas = (e.get("cnis") or {}).get("competencias") or []
    if not todas:
        return _falta("CF-02", base, "Competência com recolhimento", "o CNIS com as remunerações")
    have = {c["comp"] for c in cs}
    rng = _comps(_d(min(c["comp"] for c in todas) + "-01"), _d(max(c["comp"] for c in todas) + "-01"))
    faltam = [c for c in rng if c not in have]
    minimo = int(p["carencia_minima"])
    est = "comprovado" if len(have) >= minimo else "divergente"
    mem = (f"{len(have)} competências com recolhimento. Mínimo declarado na base: {minimo}. "
           + ("Competências sem recolhimento no intervalo: " + ", ".join(_comp_br(c) for c in faltam) + "." if faltam else "Nenhuma competência faltante no intervalo."))
    pend = None if est == "comprovado" else {"tipo": "documento_faltante", "acao": "Enviar guia ou documento que comprove o recolhimento das competências faltantes."}
    return resultado("CF-02", est, [{"id": c, "descricao": f"sem recolhimento em {_comp_br(c)}"} for c in faltam], [c.get("ancora") for c in cs or todas],
                     mem, _conf(*(cs or todas)), base, pend, {"total": len(have), "faltantes": faltam}, {"carencia_minima": minimo})


def cf03(e, p, base):
    cs = _com_recolhimento(e)
    if not cs:
        return _falta("CF-03", base, "Último recolhimento", "o CNIS com as remunerações")
    ult = max(cs, key=lambda c: c["comp"])
    ref = _d(e.get("data_referencia")) or date.today()
    lim = _add_meses(ult["comp"], int(p["graca_meses"]) + 1)  # mantém até o dia 15 do 2º mês seguinte ao fim do período de graça
    ate = date(int(lim[:4]), int(lim[5:7]), 15)
    est = "comprovado" if ref <= ate else "divergente"
    txt = (f"Último recolhimento em {_comp_br(ult['comp'])}. Com o período de graça de {p['graca_meses']} meses declarado na base, "
           f"a qualidade de segurado se mantém até {_br(ate)}. Data de referência usada: {_br(ref)}.")
    pend = None if est == "comprovado" else {"tipo": "divergencia", "acao": "Enviar documento de recolhimento ou de vínculo posterior, se houver."}
    return resultado("CF-03", est, [{"id": ult["comp"], "descricao": "último recolhimento"}], [ult.get("ancora")], txt, _conf(ult), base, pend,
                     {"mantida_ate": ate.isoformat(), "referencia": ref.isoformat()}, {"graca_meses": p["graca_meses"]})


def cf04(e, p, base):
    vs = (e.get("cnis") or {}).get("vinculos") or []
    if not vs:
        return _falta("CF-04", base, "Vínculo", "o CNIS completo")
    abertos = [v for v in vs if v.get("inicio") and not v.get("fim")]
    if not abertos:
        return resultado("CF-04", "comprovado", [], [v.get("ancora") for v in vs], "Todos os vínculos têm data de fim.", _conf(*vs), base)
    return resultado("CF-04", "divergente", [{"id": v.get("id"), "descricao": f"{v.get('empregador')} desde {_br(_d(v['inicio']))}, sem data de fim"
                                              + (f"; considerado até {_br(_d(_fim_ultima(v)))}, dia 1º do mês da última remuneração" if _fim_ultima(v) else "")} for v in abertos],
                     [v.get("ancora") for v in abertos], f"{len(abertos)} vínculo(s) com início e sem data de fim.", _conf(*abertos), base,
                     {"tipo": "divergencia", "acao": "Enviar o termo de rescisão ou o extrato do FGTS com a data de saída (ou a carteira com a baixa, se ainda não enviou)."})


def cf05(e, p, base):
    vs = _com_fim(e)
    if len(vs) < 2:
        return resultado("CF-05", "comprovado", [], [v.get("ancora") for v in vs], "Sem vínculos simultâneos.", _conf(*vs), base) if vs else _falta("CF-05", base, "Vínculo", "o CNIS completo")
    sob = []
    for i, a in enumerate(vs):
        for b in vs[i + 1:]:
            ini, fim = max(_d(a["inicio"]), _d(b["inicio"])), min(_d(a["fim"]), _d(b["fim"]))
            if ini <= fim and not (a.get("concomitancia_declarada") and b.get("concomitancia_declarada")):
                sob.append((a, b, ini, fim))
    if not sob:
        return resultado("CF-05", "comprovado", [], [v.get("ancora") for v in vs], "Sem sobreposição não declarada.", _conf(*vs), base)
    return resultado("CF-05", "divergente", [{"id": f"{a.get('id')}+{b.get('id')}", "descricao": f"{a.get('empregador')} e {b.get('empregador')}"} for a, b, _, _ in sob],
                     [x for a, b, _, _ in sob for x in (a.get("ancora"), b.get("ancora"))],
                     "Sobreposição: " + "; ".join(f"{a.get('empregador')} e {b.get('empregador')} de {_br(i)} a {_br(f)}" for a, b, i, f in sob) + ".",
                     _conf(*[x for s in sob for x in s[:2]]), base)


def cf06(e, p, base):
    cs = (e.get("cnis") or {}).get("competencias") or []
    if not cs:
        return _falta("CF-06", base, "Competência", "o CNIS com as remunerações")
    sem = [c for c in cs if c.get("remuneracao_centavos") is None]
    if not sem:
        return resultado("CF-06", "comprovado", [], [c.get("ancora") for c in cs], "Todas as competências têm remuneração.", _conf(*cs), base)
    return resultado("CF-06", "ausente", [{"id": c["comp"], "descricao": f"sem remuneração em {_comp_br(c['comp'])}"} for c in sem], [c.get("ancora") for c in sem],
                     "Competências sem remuneração: " + ", ".join(_comp_br(c["comp"]) for c in sem) + ".", _conf(*sem), base,
                     {"tipo": "documento_faltante", "acao": "Enviar holerite ou declaração do empregador com a remuneração dessas competências."})


def cf07(e, p, base):
    ps = (e.get("ppp") or {}).get("periodos") or []
    if not ps:
        return _falta("CF-07", base, "Período de exposição", "o PPP")
    req = p["ppp_pontos_exposicao"]
    falt = [(x, [k for k in req if x.get(k) in (None, "")]) for x in ps]
    falt = [(x, ks) for x, ks in falt if ks]
    ressalva = " A regra afirma o fato documental e não conclui enquadramento nem conversão."
    if not falt:
        return resultado("CF-07", "comprovado", [{"id": f"{x['inicio']}:{x.get('agente')}", "descricao": f"{x.get('agente')} de {_br(_d(x['inicio']))} a {_br(_d(x['fim']))}"} for x in ps],
                         [x.get("ancora") for x in ps], "O PPP preenche os pontos que a base exige para a exposição: " + ", ".join(req) + "." + ressalva, _conf(*ps), base,
                         parametro={"pontos": req})
    return resultado("CF-07", "ausente", [{"id": x.get("inicio"), "descricao": f"faltam: {', '.join(ks)}"} for x, ks in falt], [x.get("ancora") for x, _ in falt],
                     "O PPP não preenche: " + "; ".join(f"período {_br(_d(x['inicio']))}: {', '.join(ks)}" for x, ks in falt) + "." + ressalva, _conf(*[x for x, _ in falt]), base,
                     {"tipo": "documento_faltante", "acao": "Pedir ao empregador o PPP com os pontos faltantes: " + ", ".join(sorted({k for _, ks in falt for k in ks})) + "."},
                     parametro={"pontos": req})


def cf08(e, p, base):
    vs, ps = (e.get("cnis") or {}).get("vinculos") or [], (e.get("ppp") or {}).get("periodos") or []
    if not vs or not ps:
        return _falta("CF-08", base, "CNIS e PPP do mesmo período", "o CNIS e o PPP")
    div = []
    for x in ps:
        v = next((v for v in vs if _norm(v.get("empregador")) and _norm(v.get("empregador")) == _norm(x.get("empregador"))), None)
        if not v:
            div.append((x, None, "empregador do PPP não aparece no CNIS"))
        elif _d(x["inicio"]) < _d(v["inicio"]) or (v.get("fim") and _d(x["fim"]) > _d(v["fim"])):
            div.append((x, v, f"PPP de {_br(_d(x['inicio']))} a {_br(_d(x['fim']))}; CNIS de {_br(_d(v['inicio']))} a {_br(_d(v['fim'])) if v.get('fim') else 'sem fim'}"))
    if not div:
        return resultado("CF-08", "comprovado", [], [x.get("ancora") for x in ps] + [v.get("ancora") for v in vs], "Períodos e empregadores do PPP conferem com o CNIS.", _conf(*vs, *ps), base)
    return resultado("CF-08", "divergente", [{"id": x.get("empregador"), "descricao": m} for x, _, m in div],
                     [a for x, v, _ in div for a in [x.get("ancora")] + ([v.get("ancora")] if v else [w.get("ancora") for w in vs])], "Origem 1: PPP. Origem 2: CNIS. " + "; ".join(m for *_, m in div) + ".",
                     _conf(*[x for x, _, _ in div]), base, {"tipo": "divergencia", "acao": "Enviar o documento que comprova o período, com o trecho em conflito citado."})


def cf09(e, p, base):
    cs = (e.get("cnis") or {}).get("competencias") or []
    pr = {r["comp"]: r for r in (e.get("ppp") or {}).get("remuneracoes") or []}
    alvo = [c for c in cs if c.get("remuneracao_centavos") is not None and (c.get("recolhido_centavos") is not None or c["comp"] in pr)]
    if not alvo:
        return _falta("CF-09", base, "Remuneração e salário de contribuição da mesma competência", "o CNIS com as remunerações")
    div = []
    for c in alvo:
        if c.get("recolhido_centavos") is not None and c["recolhido_centavos"] != c["remuneracao_centavos"]:
            div.append((c, None, c["recolhido_centavos"]))
        if c["comp"] in pr and pr[c["comp"]].get("valor_centavos") is not None and pr[c["comp"]]["valor_centavos"] != c["remuneracao_centavos"]:
            div.append((c, pr[c["comp"]], pr[c["comp"]]["valor_centavos"]))
    if not div:
        return resultado("CF-09", "comprovado", [], [c.get("ancora") for c in alvo], "Remuneração e salário de contribuição conferem em todas as competências lidas.", _conf(*alvo), base)
    return resultado("CF-09", "divergente",
                     [{"id": c["comp"], "descricao": f"Remuneração de {_comp_br(c['comp'])}: {_reais(c['remuneracao_centavos'])} contra {_reais(v)}, diferença {_reais(v - c['remuneracao_centavos'])}"} for c, _, v in div],
                     [a for c, o, _ in div for a in (c.get("ancora"), (o or {}).get("ancora"))],
                     "Os documentos declaram a mesma competência com valores diferentes.", _conf(*[c for c, _, _ in div]), base,
                     {"tipo": "divergencia", "acao": "Enviar o documento que comprova a remuneração."},
                     {"diferencas": [{"comp": c["comp"], "cnis": c["remuneracao_centavos"], "outro": v} for c, _, v in div]})


def cf10(e, p, base):
    k = e.get("concessao") or {}
    if not k.get("dib") or not k.get("der"):
        return _falta("CF-10", base, "Data de entrada do requerimento ou data de início", "a carta de concessão")
    if k["dib"] == k["der"]:
        return resultado("CF-10", "comprovado", [], [k.get("ancora")], f"Data de início {_br(_d(k['dib']))} igual à data do requerimento.", _conf(k), base)
    return resultado("CF-10", "divergente", [{"id": "dib", "descricao": f"requerimento {_br(_d(k['der']))}, início {_br(_d(k['dib']))}"}], [k.get("ancora")],
                     f"Data do requerimento {_br(_d(k['der']))} e data de início {_br(_d(k['dib']))} são diferentes.", _conf(k), base)


def cf11(e, p, base):
    k, pg = e.get("concessao") or {}, [c for c in (e.get("pagamentos") or {}).get("competencias") or [] if c.get("pagos")]
    if k.get("rmi_centavos") is None or not pg:
        return _falta("CF-11", base, "Renda mensal apurada e valor pago", "a carta de concessão e o extrato de pagamento")
    pri = min(pg, key=lambda c: c["comp"])
    pago = pri["pagos"][0]["valor_centavos"]
    if pago == k["rmi_centavos"]:
        return resultado("CF-11", "comprovado", [], [k.get("ancora"), pri.get("ancora")], "A renda apurada na concessão confere com o primeiro valor pago.", _conf(k, pri), base)
    return resultado("CF-11", "divergente", [{"id": pri["comp"], "descricao": f"apurado {_reais(k['rmi_centavos'])}, pago {_reais(pago)} em {_comp_br(pri['comp'])}"}],
                     [k.get("ancora"), pri.get("ancora")], f"Diferença de {_reais(pago - k['rmi_centavos'])} na competência {_comp_br(pri['comp'])}.", _conf(k, pri), base,
                     valores={"apurado": k["rmi_centavos"], "pago": pago, "competencia": pri["comp"]})


def _descontos_sem_aut(e):
    return [(c, d) for c in (e.get("pagamentos") or {}).get("competencias") or [] for d in c.get("descontos") or [] if not d.get("autorizado")]


def _desc(regra, e, base):
    cs = (e.get("pagamentos") or {}).get("competencias") or []
    if not cs:
        return _falta(regra, base, "Extrato de pagamento", "o extrato de pagamento do benefício")
    sem = _descontos_sem_aut(e)
    if not sem:
        return resultado(regra, "comprovado", [], [c.get("ancora") for c in cs], "Todos os descontos têm autorização declarada.", _conf(*cs), base)
    return resultado(regra, "divergente", [{"id": c["comp"], "descricao": f"{d.get('descricao') or 'desconto'} de {_reais(d['valor_centavos'])} em {_comp_br(c['comp'])}"} for c, d in sem],
                     [c.get("ancora") for c, _ in sem], "Desconto sem autorização declarada, por competência.", _conf(*[c for c, _ in sem]), base,
                     {"tipo": "divergencia", "acao": "Enviar a autorização do desconto, se existir."})


def cf12(e, p, base):
    return _desc("CF-12", e, base)


# ---------------------------------------------------------------- eixos de revisão (comparação documental)
def _cobre(periodos: list, ini: date, fim: date) -> bool:
    return any(_d(x["inicio"]) <= ini and _d(x["fim"]) >= fim for x in periodos if x.get("inicio") and x.get("fim"))


def _rv_periodos(regra, origem, considerados, base, nome_doc, oque):
    if not origem:
        return _falta(regra, base, oque, nome_doc)
    if considerados is None:
        return _falta(regra, base, "Períodos considerados na concessão", "a carta de concessão com a memória de cálculo")
    fora = [x for x in origem if x.get("inicio") and x.get("fim") and not _cobre(considerados, _d(x["inicio"]), _d(x["fim"]))]
    if not fora:
        return resultado(regra, "comprovado", [], [x.get("ancora") for x in origem], "Todos os períodos aparecem na concessão.", _conf(*origem), base)
    return resultado(regra, "divergente", [{"id": x.get("id") or x["inicio"], "descricao": f"{x.get('empregador') or ''} {_br(_d(x['inicio']))} a {_br(_d(x['fim']))}".strip()} for x in fora],
                     [x.get("ancora") for x in fora] + [(considerados[0] if considerados else {}).get("ancora")],
                     f"{len(fora)} período(s) do documento não aparecem entre os considerados na concessão.", _conf(*fora), base,
                     {"tipo": "divergencia", "acao": "Levar a lista ao profissional para conferir a concessão."})


def rv01(e, p, base):
    return _rv_periodos("RV-01", (e.get("cnis") or {}).get("vinculos"), (e.get("concessao") or {}).get("periodos"), base, "o CNIS", "Período")


def rv02(e, p, base):
    vs, k = (e.get("cnis") or {}).get("vinculos") or [], e.get("concessao") or {}
    if not vs or k.get("empregadores") is None:
        return _falta("RV-02", base, "Empregadores do CNIS e da concessão", "o CNIS e a carta de concessão")
    cons = {_norm(x) for x in k["empregadores"]}
    fora = [v for v in vs if _norm(v.get("empregador")) not in cons]
    if not fora:
        return resultado("RV-02", "comprovado", [], [v.get("ancora") for v in vs], "Todos os empregadores do CNIS aparecem na concessão.", _conf(*vs), base)
    return resultado("RV-02", "divergente", [{"id": v.get("id"), "descricao": v.get("empregador")} for v in fora], [v.get("ancora") for v in fora] + [k.get("ancora")],
                     "Empregadores do CNIS que não aparecem na concessão: " + ", ".join(v.get("empregador") or "-" for v in fora) + ".", _conf(*fora), base)


def rv03(e, p, base):
    cs, k = [c for c in (e.get("cnis") or {}).get("competencias") or [] if c.get("remuneracao_centavos")], e.get("concessao") or {}
    if not cs or k.get("competencias_calculo") is None:
        return _falta("RV-03", base, "Competências do cálculo", "o CNIS e a memória de cálculo da concessão")
    fora = [c for c in cs if c["comp"] not in set(k["competencias_calculo"])]
    if not fora:
        return resultado("RV-03", "comprovado", [], [c.get("ancora") for c in cs], "Todas as competências com remuneração estão no cálculo declarado.", _conf(*cs), base)
    return resultado("RV-03", "divergente", [{"id": c["comp"], "descricao": f"{_comp_br(c['comp'])} fora do cálculo"} for c in fora], [c.get("ancora") for c in fora] + [k.get("ancora")],
                     f"{len(fora)} competência(s) com remuneração não aparecem no cálculo declarado.", _conf(*fora), base)


def rv04(e, p, base):
    return _rv_periodos("RV-04", (e.get("ppp") or {}).get("periodos"), (e.get("concessao") or {}).get("conversao_especial"), base, "o PPP", "Período de exposição")


def rv05(e, p, base):
    return _rv_periodos("RV-05", e.get("rural"), (e.get("concessao") or {}).get("rural_considerado"), base, "o documento do período rural", "Período rural")


def rv06(e, p, base):
    cs, k = _com_recolhimento(e), e.get("concessao") or {}
    if not cs or k.get("carencia") is None:
        return _falta("RV-06", base, "Carência registrada", "o CNIS e a carta de concessão")
    n = len({c["comp"] for c in cs})
    if n == int(k["carencia"]):
        return resultado("RV-06", "comprovado", [], [k.get("ancora")] + [c.get("ancora") for c in cs[:1]], f"Carência registrada ({k['carencia']}) confere com o CNIS ({n}).", _conf(k), base)
    return resultado("RV-06", "divergente", [{"id": "carencia", "descricao": f"CNIS {n}, concessão {k['carencia']}"}], [k.get("ancora"), cs[0].get("ancora")],
                     f"O CNIS mostra {n} competências com recolhimento e a concessão registra {k['carencia']}.", _conf(k, *cs), base)


def rv07(e, p, base):
    r = cf10(e, p, base)
    r["regra"].update({"id": "RV-07", "nome": REGRAS["RV-07"]})
    return r


def rv08(e, p, base):
    rj, cs = p.get("reajustes") or [], {c["comp"]: c for c in (e.get("pagamentos") or {}).get("competencias") or [] if c.get("pagos")}
    if not cs:
        return _falta("RV-08", base, "Pagamento por competência", "o extrato de pagamento do benefício")
    alvo = [r for r in rj if r in cs and _add_meses(r, -1) in cs]
    if not alvo:
        return resultado("RV-08", "ausente", [], [], "Nenhuma competência de reajuste da base tem pagamento anterior e posterior no extrato.", 1.0, base,
                         {"tipo": "documento_faltante", "acao": "Enviar o extrato com as competências de reajuste."})
    sem = [r for r in alvo if cs[r]["pagos"][0]["valor_centavos"] <= cs[_add_meses(r, -1)]["pagos"][0]["valor_centavos"]]
    if not sem:
        return resultado("RV-08", "comprovado", [], [cs[r].get("ancora") for r in alvo], "O valor pago muda nas competências de reajuste.", _conf(*[cs[r] for r in alvo]), base)
    return resultado("RV-08", "divergente", [{"id": r, "descricao": f"{_comp_br(r)}: {_reais(cs[r]['pagos'][0]['valor_centavos'])}, igual ou abaixo de {_comp_br(_add_meses(r, -1))}"} for r in sem],
                     [cs[r].get("ancora") for r in sem], "Reajuste não aparece no valor pago, por competência, sem total agregado.", _conf(*[cs[r] for r in sem]), base)


def rv09(e, p, base):
    return _desc("RV-09", e, base)


def rv10(e, p, base):
    bs, ved = e.get("beneficios") or [], [set(x) for x in p.get("acumulacao_vedada") or []]
    if not bs:
        return _falta("RV-10", base, "Benefícios recebidos", "a carta de concessão de cada benefício")
    esp = {b.get("especie") for b in bs}
    hits = [sorted(v) for v in ved if v <= esp]
    if not hits:
        return resultado("RV-10", "comprovado", [], [b.get("ancora") for b in bs], "Nenhuma combinação vedada pela base entre os benefícios recebidos.", _conf(*bs), base)
    return resultado("RV-10", "divergente", [{"id": "+".join(h), "descricao": " e ".join(h)} for h in hits], [b.get("ancora") for b in bs],
                     "Benefícios recebidos em paralelo formam combinação vedada pela base.", _conf(*bs), base)


def rv11(e, p, base):
    k = e.get("concessao") or {}
    sal = k.get("salarios_considerados_centavos")
    if not sal or k.get("media_centavos") is None:
        return _falta("RV-11", base, "Memória de cálculo declarada", "a carta de concessão com a memória de cálculo")
    soma = sum(sal)
    media = -(-soma // len(sal)) if soma % len(sal) else soma // len(sal)
    if media == k["media_centavos"]:
        return resultado("RV-11", "comprovado", [], [k.get("ancora")], f"A média declarada confere com os {len(sal)} salários listados na própria memória.", _conf(k), base)
    return resultado("RV-11", "divergente", [{"id": "media", "descricao": f"declarada {_reais(k['media_centavos'])}, conferida {_reais(media)}"}], [k.get("ancora")],
                     f"A soma dos {len(sal)} salários da memória dividida pela quantidade não confere com a média declarada.", _conf(k), base)


def rv12(e, p, base):
    cad = e.get("cadastro") or {}
    docs = [(n, d) for n, d in cad.items() if isinstance(d, dict)]
    if len(docs) < 2:
        return _falta("RV-12", base, "Dados cadastrais em dois documentos", "dois documentos com nome, CPF e nascimento")
    div = []
    for campo in ("nome", "cpf", "nascimento"):
        vals = {n: (_norm(d.get(campo)) if campo == "nome" else re.sub(r"\D", "", str(d.get(campo) or ""))) for n, d in docs if d.get(campo)}
        if len(set(vals.values())) > 1:
            div.append((campo, vals))
    if not div:
        return resultado("RV-12", "comprovado", [], [d.get("ancora") for _, d in docs], "Nome, CPF e nascimento conferem entre os documentos.", _conf(*[d for _, d in docs]), base)
    return resultado("RV-12", "divergente", [{"id": c, "descricao": "; ".join(f"{n}: {v}" for n, v in vals.items())} for c, vals in div], [d.get("ancora") for _, d in docs],
                     "Dados cadastrais diferentes entre documentos: " + ", ".join(c for c, _ in div) + ".", _conf(*[d for _, d in docs]), base)


def rv13(e, p, base):
    devidas = set(pg01_lista(e))
    cs = [c for c in (e.get("pagamentos") or {}).get("competencias") or [] if c.get("pagos")]
    if not devidas or not cs:
        return _falta("RV-13", base, "Competências devidas e pagas", "a carta de concessão e o extrato de pagamento")
    fora = [c for c in cs if c["comp"] not in devidas]
    if not fora:
        return resultado("RV-13", "comprovado", [], [c.get("ancora") for c in cs], "Todas as competências pagas estão entre as devidas.", _conf(*cs), base)
    return resultado("RV-13", "divergente", [{"id": c["comp"], "descricao": f"paga em {_comp_br(c['comp'])}, fora do período devido"} for c in fora], [c.get("ancora") for c in fora],
                     "Competência paga fora do período devido.", _conf(*fora), base)


# ---------------------------------------------------------------- conferência de pagamento por competência
def pg01_lista(e) -> list:
    k = e.get("concessao") or {}
    if not k.get("dib"):
        return []
    fim = _d(k.get("dcb") or e.get("data_referencia")) or date.today()
    return _comps(_d(k["dib"]), fim)


def situacao(c: dict | None) -> str:
    """Uma situação por competência. Sem dado é sem_informacao e nunca nao_pago (PG-07, TMC-15)."""
    if not c or c.get("pagos") is None:
        return "sem_informacao"
    if c.get("status") == "em_analise":
        return "em_analise"
    if len(c["pagos"]) > 1:
        return "pago_em_duplicidade"
    if c.get("devido_centavos") is None:
        return "sem_informacao" if not c["pagos"] else "pago"
    if not c["pagos"]:
        return "nao_pago"
    v = c["pagos"][0]["valor_centavos"]
    return "pago" if v == c["devido_centavos"] else "pago_a_menor" if v < c["devido_centavos"] else "pago_a_maior"


def pagamento(e, p, base) -> list:
    devidas = pg01_lista(e)
    cs = {c["comp"]: c for c in (e.get("pagamentos") or {}).get("competencias") or []}
    out = []
    if not devidas:
        out.append(_falta("PG-01", base, "Período de concessão", "a carta de concessão"))
    else:
        out.append(resultado("PG-01", "comprovado", [{"id": c, "descricao": _comp_br(c)} for c in devidas], [(e.get("concessao") or {}).get("ancora")],
                             f"{len(devidas)} competências devidas de {_comp_br(devidas[0])} a {_comp_br(devidas[-1])}.", _conf(e.get("concessao") or {}), base))
    pagas = [c for c in cs.values() if c.get("pagos")]
    out.append(resultado("PG-02", "comprovado", [{"id": c["comp"], "descricao": ", ".join(_reais(x["valor_centavos"]) for x in c["pagos"])} for c in pagas],
                         [c.get("ancora") for c in pagas], f"{len(pagas)} competências com pagamento no extrato.", _conf(*pagas), base)
               if pagas else _falta("PG-02", base, "Pagamento", "o extrato de pagamento do benefício"))
    linhas = [{"comp": c, "situacao": situacao(cs.get(c)), "codigo": next(k for k, v in SITUACOES.items() if v == situacao(cs.get(c)))} for c in sorted(set(devidas) | set(cs))]
    ruins = [x for x in linhas if x["situacao"] not in ("pago", "sem_informacao", "em_analise")]
    anc = [cs[x["comp"]].get("ancora") for x in linhas if x["comp"] in cs]
    if linhas and anc:
        out.append(resultado("PG-03", "divergente" if ruins else "comprovado", [{"id": x["comp"], "descricao": x["situacao"]} for x in linhas], anc,
                             "Uma situação para cada competência, sem total agregado.", _conf(*cs.values()), base,
                             {"tipo": "divergencia", "acao": "Levar as competências divergentes ao profissional."} if ruins else None, {"competencias": linhas}))
    else:
        out.append(_falta("PG-03", base, "Competência devida e paga", "a carta de concessão e o extrato"))
    dup = [c for c in cs.values() if c.get("pagos") and len(c["pagos"]) > 1]
    out.append(resultado("PG-04", "divergente", [{"id": c["comp"], "descricao": "; ".join(f"{_reais(x['valor_centavos'])} em {_br(_d(x['data']))}" if x.get("data") else _reais(x["valor_centavos"]) for x in c["pagos"])} for c in dup],
                         [c.get("ancora") for c in dup], "Competência com mais de um pagamento, com valor e data de cada um.", _conf(*dup), base)
               if dup else (resultado("PG-04", "comprovado", [], [c.get("ancora") for c in pagas], "Nenhuma competência com dois pagamentos.", _conf(*pagas), base) if pagas else _falta("PG-04", base, "Pagamento", "o extrato")))
    atr = [c for c in pagas if c.get("data_devida") and c["pagos"][0].get("data") and c["pagos"][0]["data"] > c["data_devida"]]
    out.append(resultado("PG-05", "divergente", [{"id": c["comp"], "descricao": f"devido em {_br(_d(c['data_devida']))}, creditado em {_br(_d(c['pagos'][0]['data']))}"} for c in atr],
                         [c.get("ancora") for c in atr], "Crédito após a data devida, sem cálculo de juros.", _conf(*atr), base)
               if atr else (resultado("PG-05", "comprovado", [], [c.get("ancora") for c in pagas], "Créditos na data devida ou sem data devida declarada.", _conf(*pagas), base) if pagas else _falta("PG-05", base, "Data de crédito", "o extrato")))
    r6 = _desc("CF-12", e, base)
    r6["regra"].update({"id": "PG-06", "nome": REGRAS["PG-06"]})
    out.append(r6)
    lac = [x["comp"] for x in linhas if x["situacao"] == "sem_informacao"]
    out.append(resultado("PG-07", "ausente", [{"id": c, "descricao": f"{_comp_br(c)}: sem informação"} for c in lac], [],
                         "Competências sem dado no documento enviado. Sem informação não é ausência de pagamento.", 1.0, base,
                         {"tipo": "documento_faltante", "acao": "Enviar o extrato que cubra estas competências."})
               if lac else resultado("PG-07", "comprovado", [], anc, "Nenhuma lacuna de informação.", 1.0, base) if anc else _falta("PG-07", base, "Competência", "o extrato de pagamento"))
    return out


NUCLEO = [cf01, cf02, cf03, cf04, cf05, cf06, cf07, cf08, cf09, cf10, cf11, cf12]
EIXOS = [rv01, rv02, rv03, rv04, rv05, rv06, rv07, rv08, rv09, rv10, rv11, rv12, rv13]


def executar(entrada: dict, base_versao: str, parametros: dict | None = None, blocos=("nucleo", "revisao", "pagamento")) -> dict:
    """Mesma entrada e mesma versão produzem o mesmo resultado (TMC-04): nada aqui depende de relógio, exceto
    data_referencia ausente (CF-03 e PG-01 usam a data do dia; a rota grava a data usada na entrada)."""
    p = {**PARAMETROS, **(parametros or {})}
    res = []
    if "nucleo" in blocos:
        res += [f(entrada, p, base_versao) for f in NUCLEO]
    if "revisao" in blocos:
        res += [f(entrada, p, base_versao) for f in EIXOS]
    if "pagamento" in blocos:
        res += pagamento(entrada, p, base_versao)
    falhas = varrer_proibicoes(res)
    if falhas:
        raise ValueError(f"proibicao_no_texto:{falhas}")
    return {"motor": MOTOR_VERSAO, "base": base_versao, "resultados": res, "contagem": {s: sum(1 for r in res if r["estado"] == s) for s in ESTADOS},
            "pendencias": sum(1 for r in res if r.get("pendencia"))}


def _textos(r: dict) -> list:
    return [r.get("memoria") or "", (r.get("pendencia") or {}).get("acao") or ""] + [i.get("descricao") or "" for i in r.get("itens") or []]


def varrer_proibicoes(resultados: list) -> list:
    """TMC-17: zero ocorrências de percentual, chance e valor de benefício no texto de saída."""
    return [(r["regra"]["id"], rx) for r in resultados for t in _textos(r) for rx in PROIBIDAS if re.search(rx, t, re.I)]


def relatorio(saida: dict, documento: str = "", periodo: str = "", lido_em: str = "") -> dict:
    """Saída -> blocos do relatório (Tabela 11): resumo, comprovados por página, divergências, pendências por tipo e carimbo."""
    rs = saida["resultados"]
    pag = lambda r: min([a["pagina"] for a in r["ancora"]] or [9999])
    return {"resumo": {"documento": documento, "periodo": periodo, "lido_em": lido_em},
            "comprovados": sorted([r for r in rs if r["estado"] == "comprovado"], key=pag),
            "divergencias": sorted([r for r in rs if r["estado"] == "divergente"], key=lambda r: (-len(r["itens"]), pag(r))),
            "pendencias": sorted([r for r in rs if r["estado"] == "ausente"], key=lambda r: PENDENCIAS.index((r.get("pendencia") or {}).get("tipo", "documento_faltante"))),
            "carimbo": f"Motor de conferência {saida['motor']} · base {saida['base']}" + (f" · {lido_em}" if lido_em else "")}


def dispensar(resultado_: dict, motivo: str, autor: str, em: str) -> dict:
    """TMC-19: dispensa exige motivo escrito e preserva o histórico (a pendência não é apagada)."""
    if not (motivo or "").strip() or len(motivo.strip()) < 5:
        raise ValueError("motivo_obrigatorio")
    if not resultado_.get("pendencia"):
        raise ValueError("sem_pendencia")
    hist = list(resultado_.get("dispensas") or [])
    hist.append({"motivo": motivo.strip(), "autor": autor, "em": em, "pendencia": dict(resultado_["pendencia"])})
    return {**resultado_, "pendencia": {**resultado_["pendencia"], "dispensada": True}, "dispensas": hist}
