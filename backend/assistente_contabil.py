"""Assistente dos serviços contábeis: preenche sozinho com a ficha, os documentos lidos e o último serviço do cliente,
e antecipa erros enquanto o contador preenche. Tudo é sugestão: nada é gravado nem trocado sem o contador aceitar."""
import re
from datetime import date

import motores as _m

# campos que não mudam de um mês para outro: vêm do último serviço do mesmo cliente
ESTAVEIS = {"desoneracao": ["aliquota_cprb"], "guia_atraso": ["categoria", "nome", "contato", "nit", "media_indenizacao"],
            "isencao_ir": ["doenca", "data_laudo", "nome_fonte", "cnpj_fonte", "tem_65"], "auto": ["contribuinte", "cnpj"],
            "pagamento_requerimento": ["titular", "nb"], "carta": ["especie", "sexo", "nascimento"]}
ALIQ_CPRB = {1.0, 1.5, 2.0, 2.5, 3.0, 4.5}


def so_dig(v) -> str:
    return re.sub(r"\D", "", str(v or ""))


def cpf_ok(d: str) -> bool:
    if len(d) != 11 or d == d[0] * 11:
        return False
    return all(sum(int(d[i]) * (n + 1 - i) for i in range(n)) * 10 % 11 % 10 == int(d[n]) for n in (9, 10))


def cnpj_ok(d: str) -> bool:
    if len(d) != 14 or d == d[0] * 14:
        return False
    for n in (12, 13):
        pesos = list(range(n - 7, 1, -1)) + list(range(9, 1, -1))
        r = sum(int(d[i]) * pesos[i] for i in range(n)) % 11
        if (0 if r < 2 else 11 - r) != int(d[n]):
            return False
    return True


def nit_ok(d: str) -> bool:
    if len(d) != 11:
        return False
    r = sum(int(d[i]) * p for i, p in enumerate([3, 2, 9, 8, 7, 6, 5, 4, 3, 2])) % 11
    return (0 if r < 2 else 11 - r) == int(d[10])


def _fmt(v: float) -> str:
    return f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _cmp_txt(a, b) -> bool:
    """Mesmo valor? Compara número com número e texto sem acento/caixa."""
    if re.fullmatch(r"[\d.,\sR$-]+", str(a or "")) and re.fullmatch(r"[\d.,\sR$-]+", str(b or "")):
        return abs(_m._n(a) - _m._n(b)) < 0.01
    return re.sub(r"\W", "", str(a or "").lower()) == re.sub(r"\W", "", str(b or "").lower())


def _campos(motor: str) -> tuple:
    e = _m.ESQUEMAS[motor]
    return {c["id"]: c for c in e.get("campos", [])}, {c["id"]: c for c in e.get("tabela", [])}


def preencher(motor: str, perfil: dict, historico: dict | None, leitura: dict | None) -> dict:
    """O que dá para preencher sem digitar. Cada valor diz de onde veio; o que o contador já digitou nunca é trocado (a tela só completa o vazio)."""
    campos, _ = _campos(motor)
    dados, origem = {}, {}

    def por(k, v, o):
        if k in campos and str(v or "").strip() and k not in dados:
            dados[k], origem[k] = str(v), o
    doc = so_dig(perfil.get("documento"))
    for k, v in ((leitura or {}).get("dados") or {}).items():
        if k != "linhas":
            por(k, v, "documento lido")
    for k in ("nome", "contribuinte", "titular", "cliente"):
        por(k, perfil.get("nome"), "ficha do cliente")
    if len(doc) == 14:
        por("cnpj", _m_fmt_cnpj(doc), "ficha do cliente")
    por("nit", perfil.get("nit"), "CNIS da ficha")
    por("nascimento", perfil.get("nascimento"), "CNIS da ficha")
    por("sexo", perfil.get("sexo"), "ficha do cliente")
    por("contato", perfil.get("contato"), "ficha do cliente")
    for k in ESTAVEIS.get(motor, []):
        por(k, ((historico or {}).get("dados") or {}).get(k), "último serviço do cliente")
    if motor == "desoneracao":
        por("ano", str(date.today().year), "ano atual")
    linhas = [r for r in ((leitura or {}).get("dados") or {}).get("linhas") or [] if any(str(v or "").strip() for v in r.values())]
    return {"dados": dados, "origem": origem, "linhas": linhas, "linhas_origem": "documento lido" if linhas else ""}


def _m_fmt_cnpj(d: str) -> str:
    return f"{d[:2]}.{d[2:5]}.{d[5:8]}/{d[8:12]}-{d[12:]}"


def revisar(motor: str, dados: dict, linhas: list, perfil: dict, historico: dict | None, leitura: dict | None, hoje: date) -> list:
    """Antecipa erros do preenchimento. Cada item: onde (campo ou linha), o porquê e, quando dá, o valor sugerido. Nunca bloqueia o cálculo."""
    out: list = []
    campos, cols = _campos(motor)

    def add(nivel, texto, campo=None, linha=None, sugestao=None, fonte=""):
        out.append({"id": f"{campo or ''}:{linha if linha is not None else ''}:{len(out)}", "nivel": nivel, "texto": texto, "campo": campo, "linha": linha,
                    "sugestao": sugestao, "fonte": fonte, "rotulo": (campos.get(campo) or cols.get(campo) or {}).get("rotulo", "")})

    # 1) formato de cada campo e de cada linha
    def formato(c, v, linha=None):
        v = str(v or "").strip()
        if not v:
            return
        t = c.get("tipo")
        if t == "competencia":
            cp = _m._comp(v)
            if not cp:
                add("erro", "Competência fora do formato MM/AAAA.", c["id"], linha)
            elif cp > (hoje.year, hoje.month):
                add("alerta", f"Competência {v} ainda não chegou. Confira o mês e o ano.", c["id"], linha)
        elif t == "data":
            d = _m._data(v)
            if not d:
                add("erro", "Data inválida: use dd/mm/aaaa.", c["id"], linha)
            elif d > hoje and c["id"] not in ("data_pagamento", "prazo_exigencia"):
                add("alerta", f"A data {v} está no futuro.", c["id"], linha)
        elif t in ("moeda", "numero") and _m._n(v) < 0:
            add("erro", "Valor negativo: confira o sinal.", c["id"], linha)
    for k, c in campos.items():
        formato(c, dados.get(k))
    for i, ln in enumerate(linhas):
        for k, c in cols.items():
            formato(c, ln.get(k), i)

    # 2) documentos de identificação
    for k in ("cnpj", "cnpj_fonte"):
        d = so_dig(dados.get(k))
        if d and not cnpj_ok(d):
            add("erro", "CNPJ com dígito verificador inválido.", k)
    d = so_dig(dados.get("nit"))
    if d and not nit_ok(d):
        add("erro", "NIT/PIS com dígito verificador inválido.", "nit", sugestao=perfil.get("nit") or None, fonte="CNIS da ficha" if perfil.get("nit") else "")

    # 3) comparação com a ficha do cliente
    pdoc = so_dig(perfil.get("documento"))
    if len(pdoc) == 14 and so_dig(dados.get("cnpj")) and so_dig(dados.get("cnpj")) != pdoc:
        add("alerta", "O CNPJ é diferente do cadastrado na ficha do cliente. Se for outra empresa do grupo, mantenha.", "cnpj", sugestao=_m_fmt_cnpj(pdoc), fonte="ficha do cliente")
    for k in ("nascimento", "nit", "sexo"):
        if perfil.get(k) and str(dados.get(k) or "").strip() and not _cmp_txt(dados[k], perfil[k]) and k in campos:
            add("alerta", f"Diferente do que está no CNIS/ficha do cliente ({perfil[k]}).", k, sugestao=str(perfil[k]), fonte="ficha do cliente")

    # 4) comparação com o documento lido
    lid = {k: v for k, v in ((leitura or {}).get("dados") or {}).items() if k != "linhas" and str(v or "").strip()}
    for k, v in lid.items():
        if k in campos and str(dados.get(k) or "").strip() and not _cmp_txt(dados[k], v):
            add("alerta", f"O documento enviado traz {v}. Confira qual está certo.", k, sugestao=str(v), fonte="documento lido")
    lid_ln = {str(r.get("competencia") or "").strip(): r for r in ((leitura or {}).get("dados") or {}).get("linhas") or [] if _m._comp(r.get("competencia"))}
    if lid_ln and "competencia" in cols and motor not in ("retencao", "restituicao_teto"):  # uma linha por mês: dá para casar com o documento
        for i, ln in enumerate(linhas):
            ref = lid_ln.get(str(ln.get("competencia") or "").strip())
            for k, c in cols.items():
                if ref and c.get("tipo") == "moeda" and str(ln.get(k) or "").strip() and str(ref.get(k) or "").strip() and not _cmp_txt(ln[k], ref[k]):
                    add("alerta", f"{ln['competencia']}: o documento traz {c['rotulo']} = {ref[k]}.", k, i, sugestao=str(ref[k]), fonte="documento lido")

    # 5) linha repetida
    if "competencia" in cols:
        chave = [c for c in ("competencia", "trabalhador", "tipo") if c in cols]
        vistos: dict = {}
        for i, ln in enumerate(linhas):
            kk = tuple(str(ln.get(c) or "").strip().lower() for c in chave)
            if kk[0]:
                if kk in vistos:
                    add("alerta", f"Linha repetida da linha {vistos[kk] + 1}: o mesmo mês entraria duas vezes no cálculo.", "competencia", i)
                vistos.setdefault(kk, i)

    out.extend(_regras(motor, dados, linhas, historico, hoje, add) or [])
    ordem = {"erro": 0, "alerta": 1, "dica": 2}
    return sorted(out, key=lambda x: ordem.get(x["nivel"], 3))


def _regras(motor, d, linhas, historico, hoje, add):
    """Regras de cada serviço (o que mais gera autuação ou retrabalho)."""
    n = _m._n
    if motor == "folha_esocial":
        bases = [n(r.get("base_folha")) for r in ((historico or {}).get("dados") or {}).get("linhas") or [] if n(r.get("base_folha"))]
        media = sum(bases) / len(bases) if bases else 0
        for i, ln in enumerate(linhas):
            bf, be, inf, ind = n(ln.get("base_folha")), n(ln.get("base_esocial")), n(ln.get("inss_folha")), n(ln.get("inss_declarado"))
            if bf and be and abs(bf - be) >= 0.01:
                add("alerta", f"Base na folha ({_fmt(bf)}) diferente da declarada no eSocial ({_fmt(be)}): diferença de {_fmt(abs(bf - be))}. Confira eventos sem incidência ou rubricas mal parametrizadas.", "base_esocial", i, sugestao=_fmt(bf), fonte="base da folha")
            if inf and ind and abs(inf - ind) >= 0.01:
                add("alerta", f"INSS da folha ({_fmt(inf)}) diferente do declarado ({_fmt(ind)}).", "inss_declarado", i, sugestao=_fmt(inf), fonte="INSS da folha")
            if bf and inf and not 0.07 <= inf / bf <= 0.30:
                add("dica", f"O INSS é {inf / bf * 100:.1f}% da base: fora do comum (7,5% a 28,8%). Veja se a base ou o valor estão no campo certo.", "inss_folha", i)
            if media and bf and (bf > media * 1.5 or bf < media * 0.5):
                add("dica", f"Base {(bf / media - 1) * 100:+.0f}% em relação à média do último serviço deste cliente ({_fmt(media)}). Confirme admissões, rescisões ou 13º.", "base_folha", i)
    elif motor in ("retencao", "restituicao_teto"):
        tot: dict = {}
        for i, ln in enumerate(linhas):
            cp = _m._comp(ln.get("competencia"))
            if not cp:
                continue
            rem, desc = n(ln.get("remuneracao")), n(ln.get("descontado"))
            t = _m.teto(cp)
            if motor == "retencao" or ln.get("tipo") != "contribuinte":
                esperado = _m.contrib_empregado(rem + n(ln.get("outros_vinculos")), cp) if rem else None
                if esperado is not None and n(ln.get("outros_vinculos")):
                    esperado = max(0.0, round(esperado - _m.contrib_empregado(n(ln.get("outros_vinculos")), cp), 2))
                if esperado is not None and desc and abs(desc - esperado) > 1:
                    add("alerta", f"{ln.get('competencia')}: pela tabela, o desconto seria {_fmt(esperado)} (informado {_fmt(desc)}).", "descontado", i, sugestao=_fmt(esperado), fonte="tabela do INSS")
            else:
                al = n(ln.get("aliquota"))
                if al and al not in (11, 20):
                    add("erro", "Contribuinte individual paga 20% ou 11% (plano simplificado).", "aliquota", i, sugestao="20")
            if t and rem:
                k = (cp, str(ln.get("trabalhador") or "").lower())
                tot[k] = tot.get(k, 0) + rem + n(ln.get("outros_vinculos"))
                if tot[k] > t and motor == "retencao":
                    add("dica", f"{ln.get('competencia')}: a soma dos vínculos passa do teto ({_fmt(t)}). Cada fonte deve limitar o desconto ao teto.", "outros_vinculos", i)
            if t and motor == "restituicao_teto" and rem and rem > t:
                add("dica", f"{ln.get('competencia')}: remuneração acima do teto ({_fmt(t)}). O que passou do teto pode ser restituído.", "remuneracao", i)
    elif motor == "desoneracao":
        a = n(d.get("aliquota_cprb"))
        if a and a not in ALIQ_CPRB:
            add("alerta", "Alíquota da CPRB fora das previstas (1%, 1,5%, 2%, 2,5%, 3% ou 4,5%). Confira o CNAE do setor.", "aliquota_cprb")
        ano = int(n(d.get("ano")) or 0)
        if ano and not 2024 <= ano <= 2027:
            add("alerta", "A reoneração gradual (Lei 14.973/2024) vai de 2024 a 2027; fora disso a comparação não se aplica.", "ano", sugestao=str(hoje.year))
        rb, fo = n(d.get("receita_bruta")), n(d.get("folha"))
        if rb and fo and fo > rb:
            add("dica", "A folha é maior que a receita bruta: confira se não houve troca dos campos.", "folha")
    elif motor == "compensacao":
        for i, ln in enumerate(linhas):
            pg = _m._data(ln.get("data_pagamento"))
            if pg and (hoje - pg).days > 5 * 365:
                add("alerta", f"Pago há mais de 5 anos ({ln.get('data_pagamento')}): o crédito pode estar prescrito (CTN, art. 168).", "data_pagamento", i)
            if n(ln.get("compensado")) > n(ln.get("valor_indevido")) > 0:
                add("erro", "Já compensado maior que o valor indevido.", "compensado", i, sugestao=ln.get("valor_indevido"))
    elif motor == "auto":
        ci = _m._data(d.get("data_ciencia"))
        if ci:
            dias = 30 - (hoje - ci).days
            add("alerta" if dias <= 10 else "dica", f"Prazo da impugnação: {'vencido' if dias < 0 else f'{dias} dia(s) restante(s)'} (30 dias da ciência, Decreto 70.235/1972, art. 15).", "data_ciencia")
            c0 = _m._comp(d.get("competencia_inicial"))
            if c0 and ci.year - c0[0] > 5:
                add("alerta", "A primeira competência cobrada tem mais de 5 anos antes da ciência: verifique a decadência (CTN, art. 150, § 4º ou 173, I).", "competencia_inicial")
        p, mu = n(d.get("valor_principal")), n(d.get("multa"))
        if p and mu and d.get("tipo_multa") == "oficio" and abs(mu / p - 0.75) > 0.02:
            add("dica", f"Multa de ofício é 75% do principal ({_fmt(p * 0.75)}); a informada é {mu / p * 100:.0f}%. Pode ser qualificada (150%) ou haver erro.", "multa")
    elif motor == "guia_atraso":
        for i, ln in enumerate(linhas):
            cp = _m._comp(ln.get("competencia"))
            if not cp:
                continue
            s, mn, t = n(ln.get("salario")), _m.sm(cp), _m.teto(cp)
            if s and mn and s < mn:
                add("erro", f"Abaixo do salário mínimo de {cp[0]} ({_fmt(mn)}): a contribuição não conta para o INSS.", "salario", i, sugestao=_fmt(mn), fonte="salário mínimo")
            if s and t and s > t:
                add("alerta", f"Acima do teto ({_fmt(t)}): o que passa não é aproveitado.", "salario", i, sugestao=_fmt(t), fonte="teto")
            if (hoje.year - cp[0]) * 12 + hoje.month - cp[1] > 60 and d.get("categoria") in ("socio_20", "ci_20") and not n(d.get("media_indenizacao")):
                add("alerta", "Competência com mais de 5 anos: é indenização e pede a média dos salários.", "media_indenizacao")
            if str(d.get("categoria") or "").endswith("_11") and s and mn and abs(s - mn) > 0.01:
                add("alerta", "No plano simplificado (11%) a contribuição é sobre o salário mínimo.", "salario", i, sugestao=_fmt(mn), fonte="salário mínimo")
    elif motor == "passivo":
        for i, ln in enumerate(linhas):
            if str(ln.get("anos_especial") or "0") != "0" and ln.get("recolhe_adicional") == "nao":
                add("alerta", f"{ln.get('funcao') or 'Função'} exposta sem o adicional do GILRAT: é a maior fonte de autuação.", "recolhe_adicional", i)
            if str(ln.get("anos_especial") or "0") != "0" and ln.get("ltcat_atualizado") == "nao":
                add("dica", "Laudo desatualizado: atualize o LTCAT antes de decidir sobre o recolhimento.", "ltcat_atualizado", i)
    elif motor == "exposicao":
        for i, ln in enumerate(linhas):
            med, lim = n(ln.get("medicao")), n(ln.get("limite"))
            if med and lim and med > lim and str(ln.get("anos_especial") or "0") == "0":
                add("alerta", "Medição acima do limite, mas marcada como não especial. Confira o enquadramento.", "anos_especial", i, sugestao="25")
            if ln.get("epi_eficaz") == "sim" and re.search(r"ru[ií]do", str(ln.get("agente") or ""), re.I):
                add("dica", "Para ruído, o EPI eficaz não afasta o tempo especial (STF, Tema 555).", "epi_eficaz", i)
            if str(ln.get("anos_especial") or "0") != "0" and not str(ln.get("codigo_gfip") or "").strip():
                add("alerta", "Função especial sem código de exposição (GFIP/eSocial).", "codigo_gfip", i)
            ano = int(n(ln.get("ltcat_ano")) or 0)
            if ano and hoje.year - ano > 2:
                add("dica", f"Laudo de {ano}: com mais de 2 anos, revise o LTCAT.", "ltcat_ano", i)
    elif motor == "enquadramento":
        from enquadramento import cbs_ibs_esperado
        reg = d.get("regime_atual") or "simples"
        for i, ln in enumerate(linhas):
            esp = cbs_ibs_esperado(reg, _m._data(ln.get("data")), n(ln.get("valor")))
            if not esp:
                if reg in ("simples", "mei") and (n(ln.get("cbs")) or n(ln.get("ibs"))) and (_m._data(ln.get("data")) or hoje).year == 2026:
                    add("dica", "No Simples, em 2026, não há destaque de CBS e IBS (só se a empresa optou pelo regime regular).", "cbs", i)
                continue
            for k, e in zip(("cbs", "ibs"), esp):
                v = n(ln.get(k))
                if not v:
                    add("alerta", f"Nota {ln.get('numero') or i + 1}: falta o destaque de {k.upper()}" + (f" (esperado {_fmt(e)})." if e is not None else "."), k, i,
                        sugestao=_fmt(e) if e is not None else None, fonte="alíquota de transição")
                elif e is not None and abs(v - e) > max(0.05, e * 0.01):
                    add("alerta", f"Nota {ln.get('numero') or i + 1}: {k.upper()} de {_fmt(v)}; o esperado é {_fmt(e)} ({'0,9%' if k == 'cbs' else '0,1%'} do valor).", k, i,
                        sugestao=_fmt(e), fonte="alíquota de transição")
    elif motor == "isencao_ir":
        for i, ln in enumerate(linhas):
            a = int(n(ln.get("ano")) or 0)
            if a and hoje.year - a > 5:
                add("alerta", f"Ano {a}: só dá para pedir de volta os últimos 5 anos.", "ano", i)
            if n(ln.get("ir_retido")) > n(ln.get("rendimento")) * 0.275 > 0:
                add("alerta", "IR retido maior que 27,5% do rendimento: confira os campos.", "ir_retido", i)
    return []
