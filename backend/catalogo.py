"""Etapa 6: catálogo, planos e taxas. Fonte de verdade: data/catalogo_v1.csv (o CSV prevalece sobre o prompt) e, no contábil, data/catalogo_contabil_v2.csv.

Nada de nome, preço ou crédito inventado. O bloco contábil é estrutura provisória (nomes não definidos).
"""
import csv
import unicodedata
from pathlib import Path

CSV = Path(__file__).parent / "data" / "catalogo_v1.csv"
CONTAGEM = {"consumidor": 13, "escritorio": 21, "empresa": 9}  # dez/2026: + folha de pagamento na empresa
CONTABIL_NIVEIS = {"habilitado": 19, "restrito": 3, "bloqueado": 1}  # dez/2026: + folha de pagamento
# dez/2026 (decisão do responsável pelo produto): serviços do trabalhador liberados ao contador; a peça para a Justiça segue
# bloqueada porque é ato privativo de advogado (Lei 8.906/1994, art. 1º)
CONTABIL_LIBERADOS = ("revisao-beneficio-trabalhador", "requerimento-beneficio-trabalhador", "recurso-indeferimento-trabalhador",
                      "simulacao-aposentadoria-trabalhador", "preparacao-pericia-trabalhador")
CONTABIL_NOVOS = [(18, "isencao-ir-doenca-grave", "Isenção de IR por doença grave", 2), (19, "restituicao-teto", "Restituição de contribuição acima do teto", 2),
                  (20, "guia-contribuicao-atraso", "Guia de contribuição em atraso", 1), (21, "planejamento-empresario", "Planejamento previdenciário do empresário", 2)]
# nomes completos de benefício previdenciário: item de catálogo não pode se chamar assim
NOMES_BENEFICIO = ("aposentadoria por idade", "aposentadoria por tempo", "aposentadoria especial", "aposentadoria por invalidez", "aposentadoria por incapacidade",
                   "aposentadoria da pessoa com deficiencia", "aposentadoria do professor", "aposentadoria rural", "auxilio-doenca", "auxilio doenca",
                   "auxilio por incapacidade", "auxilio-acidente", "auxilio acidente", "pensao por morte", "salario-maternidade", "salario maternidade",
                   "beneficio de prestacao continuada", "bpc", "loas", "auxilio-reclusao")


NOMES_CLAROS = {
    "diagnostico-caso": "Descobrir o meu direito — análise inicial grátis do caso",
    "relatorio-caso": "Raio-X do meu CNIS e da carteira — o que conta e o que falta",
    "relatorio-caso-especial": "Raio-X com tempo especial — CNIS, carteira e PPP em um relatório",
    "revisao-beneficio": "Conferir o valor do meu benefício — revisão da carta de concessão",
    "pagamento-nao-recebido": "Meu pagamento não caiu — o que aconteceu e como receber",
    "simulacao-beneficio": "Quando e com quanto eu me aposento — simulação por todas as regras",
    "recurso-negativa": "Recorrer da negativa do INSS — recurso guiado, pronto para enviar",
    "requerimento-beneficio": "Pedir o meu benefício ao INSS — documentos, passo a passo e valor estimado",
    "bpc-loas": "BPC/LOAS — 1 salário mínimo para idoso ou pessoa com deficiência de baixa renda",
    "auxilio-acidente": "Auxílio-acidente — indenização mensal por sequela de acidente, junto com o salário",
    "preparacao-pericia": "Me preparar para a perícia médica — roteiro e documentos certos",
    "acompanhamento-caso": "Acompanhar o meu pedido no INSS — prazos e próximos passos",
    "isencao-ir-doenca-grave": "Parar de pagar IR por doença grave — pedido de isenção e restituição",
    "restituicao-teto": "Receber de volta o INSS pago acima do teto — cálculo e pedido",
    "guia-contribuicao-atraso": "Pagar contribuições atrasadas — guia calculada para não perder tempo",
    "planejamento-empresario": "Planejamento Previdenciário do Empresário — pró-labore e contribuição ideais",
    "leitura-cnis": "Leitura e conferência do CNIS — tempo e pendências em minutos",
    "leitura-cnis-ppp": "Leitura do CNIS e do PPP — tempo comum e especial conferidos juntos",
    "conferencia-carta": "Conferência da carta de concessão — erros de cálculo apontados",
    "conferencia-pagamento": "Conferência dos pagamentos do benefício — atrasados e diferenças",
    "correcao-vinculos": "Correção de vínculos do CNIS — requerimento pronto para o INSS",
    "simulacao-aposentadoria": "Simulação de aposentadoria — todas as regras e a melhor data",
    "analise-revisao": "Análise de revisão do benefício — descubra se o valor pode aumentar",
    "recurso-indeferimento": "Recurso administrativo do indeferimento — montado com os fatos do caso",
    "peca-judicial-recurso": "Peça judicial a partir do recurso — minuta pronta para revisar",
    "acao-justica": "Petição inicial previdenciária — ação na Justiça com os fatos conferidos",
    "peticao-revisao": "Petição de revisão do benefício — com o cálculo refeito",
    "requerimento-pagamento": "Pedido dos meses não pagos — requerimento de pagamento ao INSS",
    "mapa-auto-infracao": "Defesa de auto de infração — leitura do auto e minuta de defesa",
    "folha-pagamento": "Folha de pagamento completa — cálculo, holerites, guias e contábil",
    "conferencia-enquadramento": "Enquadramento tributário — o anexo, a alíquota e o regime estão certos?",
    "conferencia-evento-folha": "Conferência do eSocial com a folha — diferenças por trabalhador e mês",
    "conferencia-retencao": "Conferência da retenção de 11% — o retido bate com o recolhido?",
    "simulacao-desoneracao": "Simulação da desoneração da folha — qual regime custa menos",
    "conferencia-compensacao": "Conferência de compensação previdenciária — o valor cabe na regra?",
    "auditoria-exposicao": "Auditoria de exposição por função — risco de tempo especial e de autuação",
    "diagnostico-passivo": "Levantamento do passivo previdenciário — risco por competência, em valores",
    "mapa-envelhecimento": "Mapa de aposentadorias da equipe — quem se aposenta e quando",
    "tese-defensiva-auto": "Escolha da tese de defesa do auto — a mais forte para o caso",
    "guia-defesa-administrativa": "Defesa administrativa do auto de infração — pronta para protocolar",
    "guia-orientacao-defesa": "Defesa administrativa do auto de infração — pronta para protocolar",
    "mapa-tecnico-tempo-especial": "Mapa de tempo especial por função — base para PPP e aposentadoria",
    "requerimento-beneficio-trabalhador": "Pedido de benefício do funcionário — requerimento pronto",
    "requerimento-beneficio-cliente": "Pedido de benefício do cliente — requerimento pronto e valor estimado em cada regra",
    "simulacao-aposentadoria-trabalhador": "Simulação de aposentadoria do funcionário — todas as regras",
    "revisao-beneficio-trabalhador": "Revisão do benefício do funcionário — descubra se o valor pode aumentar",
    "recurso-indeferimento-trabalhador": "Recurso da negativa do funcionário — recurso administrativo pronto",
    "preparacao-pericia-trabalhador": "Preparação do funcionário para a perícia — roteiro e documentos",
}


# perfis profissionais: o título fala do serviço prestado ao cliente, não em primeira pessoa
NOMES_PRO = {
    "diagnostico-caso": "Triagem do caso — direito, caminho e documentos que faltam",
    "preparacao-pericia": "Preparação do cliente para a perícia — roteiro e documentos certos",
    "acompanhamento-caso": "Acompanhamento dos casos no INSS — prazos, exigências e andamento",
    "isencao-ir-doenca-grave": "Isenção de IR por doença grave — pedido e restituição do cliente",
    "restituicao-teto": "Restituição do INSS pago acima do teto — cálculo e pedido",
    "guia-contribuicao-atraso": "Guia de contribuição em atraso — valor certo e orientação",
    "planejamento-empresario": "Planejamento Previdenciário do Empresário — pró-labore e contribuição ideais",
}


def _ascii(t: str) -> str:
    return unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode().lower()


def _int(v):
    return int(v) if (v or "").strip() else None


def carregar(path: Path = CSV) -> dict:
    sep = "\t" if "\t" in path.read_text(encoding="utf-8").splitlines()[0] else ","
    itens = {"consumidor": [], "escritorio": [], "empresa": []}
    with path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f, delimiter=sep):
            itens[r["perfil"]].append({"perfil": r["perfil"], "ato": r.get("ato") or None, "ordem": int(r["ordem"]), "slug": r["slug"], "nome": r["nome"],
                                       "modelo": r["modelo_cobranca"], "preco_centavos": _int(r.get("preco_centavos")),
                                       "preco_mensal_centavos": _int(r.get("preco_mensal_centavos")), "preco_anual_centavos": _int(r.get("preco_anual_centavos")),
                                       "creditos": _int(r.get("creditos")) or 0, "creditos_reaproveitamento": _int(r.get("creditos_reaproveitamento")),
                                       "regra_condicional": (r.get("regra_condicional") or "").strip() or None})
    for k in itens:
        itens[k].sort(key=lambda x: x["ordem"])
    import bases as _b  # catálogo contábil v2 (FECHADO): nomes e créditos vêm da carga, nunca do código
    nivel_map = {"HABILITADO": "habilitado", "RESTRICAO_SAIDA": "restrito", "BLOQUEADO": "bloqueado"}
    contabil = [{"perfil": "contabil", "ordem": int(r["ordem"]), "slug": r["slug"], "nome": r["nome"], "nivel": nivel_map[r["nivel"]],
                 "creditos": _int(r.get("creditos")), "regra_condicional": r.get("regra_condicional"), "saida_permitida": r.get("saida_permitida"),
                 "provisorio": r["status"] != "FECHADO"} for r in _b.carga()["contabil"]]
    for it in contabil:
        if it["slug"] in CONTABIL_LIBERADOS:
            it.update({"nivel": "habilitado", "saida_permitida": "documento completo"})
    contabil += [{"perfil": "contabil", "ordem": o, "slug": sl, "nome": nm, "nivel": "habilitado", "creditos": cr, "regra_condicional": None,
                  "saida_permitida": "documento completo", "provisorio": False} for o, sl, nm, cr in CONTABIL_NOVOS]
    itens["contabil"] = contabil
    _v12(itens)
    _preco_pf(itens)
    _folha(itens)
    _enquadramento(itens)
    import json
    tx = json.loads(TEXTOS.read_text(encoding="utf-8"))
    for perfil, lst in itens.items():  # dez/2026: títulos dizem a função do serviço + o ganho para quem usa
        rot = tx["rotulos"].get(perfil, {})
        for it in lst:
            it["nome"] = (perfil != "consumidor" and NOMES_PRO.get(it["slug"])) or NOMES_CLAROS.get(it["slug"], it["nome"])
            t = tx.get(perfil, {}).get(it["slug"])  # texto comercial: o que é, vantagem do plano e resultado (sem detalhe interno do motor)
            if t:
                # profissionais (dez/2026): tudo está incluído na assinatura do perfil; a vantagem do plano não se repete em cada serviço
                it.update({"descricao": t["descricao"], "vantagem_plano": t.get("plano") if perfil == "consumidor" else None, "resultado_cliente": t.get("cliente"),
                           "resultado_profissional": t.get("profissional"), "rotulo_plano": rot.get("plano") if perfil == "consumidor" else None,
                           "rotulo_cliente": rot.get("cliente"), "rotulo_profissional": rot.get("profissional")})
    return itens


TEXTOS = Path(__file__).parent / "data" / "textos_servicos.json"


V12 = Path(__file__).parent / "data" / "catalogo_v12.json"


# dez/2026: o serviço do consumidor custa o mesmo que o serviço parecido do escritório (créditos × R$ 7, o crédito avulso da cobrança)
PRECO_CREDITO_CENT = 700
SIMILAR_PF = {"relatorio-caso": "leitura-cnis", "relatorio-caso-especial": "leitura-cnis-ppp", "revisao-beneficio": "analise-revisao",
              "pagamento-nao-recebido": "conferencia-pagamento", "simulacao-beneficio": "simulacao-aposentadoria", "recurso-negativa": "recurso-indeferimento",
              "preparacao-pericia": "preparacao-pericia", "isencao-ir-doenca-grave": "isencao-ir-doenca-grave", "restituicao-teto": "restituicao-teto",
              "guia-contribuicao-atraso": "guia-contribuicao-atraso", "planejamento-empresario": "planejamento-empresario", "requerimento-beneficio": "requerimento-pagamento", "bpc-loas": "requerimento-pagamento", "auxilio-acidente": "requerimento-pagamento"}


def _preco_pf(itens: dict):
    esc = {x["slug"]: x.get("creditos") or 0 for x in itens.get("escritorio", [])}
    for it in itens.get("consumidor", []):
        sim = SIMILAR_PF.get(it["slug"])
        if it["modelo"] == "avulso" and sim and esc.get(sim):
            it["preco_centavos"] = esc[sim] * PRECO_CREDITO_CENT


def _folha(itens: dict):
    """Folha de pagamento completa (dez/2026): cadastro, lançamentos ou planilha, holerites, resumo, guias, férias, 13º e rescisão."""
    for perfil in ("contabil", "empresa"):
        lista = itens.get(perfil, [])
        base = next((x for x in lista if x["slug"] == "conferencia-evento-folha"), None)
        if base and not any(x["slug"] == "folha-pagamento" for x in lista):
            lista.insert(0, {**base, "slug": "folha-pagamento", "nome": "Folha de pagamento — cadastro, cálculo e documentos",
                             "descricao": "Cadastre empresas e funcionários ou importe a planilha, lance o mês e emita holerites, resumo, guias, férias, 13º e rescisão.",
                             "saida_permitida": "holerites, resumo da folha, guias, valores para a DCTFWeb e o DARF, lançamentos contábeis, recibos de férias e 13º, termo de rescisão",
                             "adicional_mensal": 49.90, "modelo": "adicional_recorrente"})  # dez/2026: adicional de R$ 49,90/mês na Assinatura (valor da menor assinatura)


def _enquadramento(itens: dict):
    """Conferência de enquadramento tributário (dez/2026): notas, anexo, Fator R, alíquota e comparação Simples x Presumido x Real."""
    for perfil in ("contabil", "empresa"):
        lista = itens.get(perfil, [])
        base = next((x for x in lista if x["slug"] == "conferencia-evento-folha"), None)
        if base and not any(x["slug"] == "conferencia-enquadramento" for x in lista):
            lista.append({**base, "slug": "conferencia-enquadramento", "ordem": 99, "creditos": 9, "nome": "Enquadramento tributário — conferência das notas, do anexo e da alíquota",
                          "descricao": "Lê as notas fiscais e o extrato do Simples, confere anexo, Fator R e alíquota, compara Simples, Presumido e Real e entrega a cartilha do que fazer.",
                          "saida_permitida": "relatório de enquadramento, comparação de regimes e cartilha de passo a passo", "modelo": base.get("modelo")})


def _v12(itens: dict):
    """Planilha v12 (dez/2026): nome comercial (gancho — serviço), descrição única (prateleira, tela e PDF), créditos de consumo
    (preço ÷ 40, mínimo 3) e preço de venda do consumidor. Slug e motor não mudam; o preço em reais nunca sai do crédito."""
    import json
    if not V12.exists():
        return
    d = json.loads(V12.read_text(encoding="utf-8"))
    for perfil, lista in itens.items():
        for it in lista:
            v = d.get(perfil, {}).get(it["slug"])
            if not v:
                continue
            it["nome"], it["descricao"] = v["nome"], v["descricao"]
            if perfil == "consumidor":
                if it["modelo"] == "avulso" and v.get("preco_centavos"):
                    it["preco_centavos"] = v["preco_centavos"]
            else:
                it["creditos"] = v["creditos"]


def validar(itens: dict) -> list:
    erros = []
    for perfil, q in CONTAGEM.items():
        if len(itens.get(perfil, [])) != q:
            erros.append(f"contagem_{perfil}")
    for perfil in CONTAGEM:
        for it in itens.get(perfil, []):
            if " — " not in it["nome"] and it.get("descricao"):  # v12: gancho e serviço separados por travessão
                erros.append(f"nome_sem_travessao:{it['slug']}")
    if len(itens.get("contabil", [])) != sum(CONTABIL_NIVEIS.values()) or [sum(1 for x in itens["contabil"] if x["nivel"] == n) for n in CONTABIL_NIVEIS] != list(CONTABIL_NIVEIS.values()):
        erros.append("contagem_contabil")
    return erros


def consumir_credito(itens: dict, perfil: str, slug: str, reaproveita: bool = False, funcoes: int = 0) -> int:
    """Crédito interno do serviço (só escritório, contábil habilitado e empresa)."""
    if perfil == "contabil":
        it = next((x for x in itens["contabil"] if x["slug"] == slug), None)
        if not it:
            raise KeyError(slug)
        if it["nivel"] == "bloqueado":
            raise PermissionError("servico_bloqueado")
        if it["provisorio"] or it["creditos"] is None:
            raise LookupError("servico_provisorio")  # sem crédito definido: não cobra, não executa
        if slug == "auditoria-exposicao" and funcoes > 50:
            return it["creditos"] + 1  # regra condicional: quatro créditos acima de cinquenta funções
        return it["creditos"]
    it = next((x for x in itens[perfil] if x["slug"] == slug), None)
    if not it:
        raise KeyError(slug)
    if slug == "auditoria-exposicao" and funcoes > 50:
        return it["creditos"] + 1  # regra condicional do CSV: quatro créditos acima de cinquenta funções
    return it["creditos_reaproveitamento"] if reaproveita and it["creditos_reaproveitamento"] is not None else it["creditos"]


# serviço do consumidor -> serviços semelhantes de cada perfil profissional (quando o perfil já tem, o do consumidor não aparece nele)
SEMELHANTE = {
    "diagnostico-caso": {"escritorio": ["diagnostico-caso"]},
    "relatorio-caso": {"escritorio": ["leitura-cnis"]},
    "relatorio-caso-especial": {"escritorio": ["leitura-cnis-ppp"], "contabil": ["mapa-tecnico-tempo-especial"]},
    "revisao-beneficio": {"escritorio": ["analise-revisao", "conferencia-carta"], "contabil": ["revisao-beneficio-trabalhador"]},
    "pagamento-nao-recebido": {"escritorio": ["conferencia-pagamento", "requerimento-pagamento"]},
    "simulacao-beneficio": {"escritorio": ["simulacao-aposentadoria"], "contabil": ["simulacao-aposentadoria-trabalhador"]},
    "recurso-negativa": {"escritorio": ["recurso-indeferimento"], "contabil": ["recurso-indeferimento-trabalhador"]},
    "preparacao-pericia": {"escritorio": ["preparacao-pericia"], "contabil": ["preparacao-pericia-trabalhador"]},
    "acompanhamento-caso": {"escritorio": ["acompanhamento-caso"]},
    "requerimento-beneficio": {"escritorio": ["requerimento-beneficio-cliente"], "contabil": ["requerimento-beneficio-trabalhador"]},
    **{x: {"escritorio": [x], "contabil": [x]} for x in ("isencao-ir-doenca-grave", "restituicao-teto", "guia-contribuicao-atraso")},
    "planejamento-empresario": {"escritorio": ["planejamento-empresario"], "contabil": ["planejamento-empresario"], "empresa": ["planejamento-empresario"]},
}


def vitrine_para(itens: dict, perfil: str | None) -> list:
    """Serviços do consumidor que aparecem num perfil profissional: só os que o perfil ainda não tem de forma semelhante."""
    vis = vitrine(itens)
    if perfil not in ("escritorio", "contabil", "empresa"):
        return vis
    tem = {it["slug"] for it in itens.get(perfil, []) if it.get("nivel") != "bloqueado"}
    return [it for it in vis if not set(SEMELHANTE.get(it["slug"], {}).get(perfil, [])) & tem]


def vitrine(itens: dict) -> list:
    """Consumidor: preço em real, nunca crédito."""
    return [{k: v for k, v in it.items() if k not in ("creditos", "creditos_reaproveitamento")} for it in itens["consumidor"]]


# grupos do Prompt de Adaptação de Layout v1 (ordem fixa); bloqueado do contábil não aparece em menu nem busca
GRUPOS = {
    "escritorio": [("Leitura e conferência", ["leitura-cnis", "leitura-cnis-ppp", "conferencia-carta", "conferencia-pagamento"]),
                   ("Análise e simulação", ["correcao-vinculos", "simulacao-aposentadoria", "requerimento-beneficio-cliente", "analise-revisao"]),
                   ("Recurso e entrega", ["recurso-indeferimento", "peca-judicial-recurso", "acao-justica", "peticao-revisao", "requerimento-pagamento", "preparacao-pericia"]),
                   ("Imposto e contribuição", ["isencao-ir-doenca-grave", "restituicao-teto", "guia-contribuicao-atraso", "planejamento-empresario", "mapa-auto-infracao"]),
                   ("Sem custo", ["diagnostico-caso", "acompanhamento-caso"])],
    "contabil": [("Folha e contribuição", ["folha-pagamento", "conferencia-evento-folha", "conferencia-retencao", "simulacao-desoneracao", "conferencia-compensacao"]),
                 ("Risco e passivo", ["auditoria-exposicao", "diagnostico-passivo", "mapa-envelhecimento"]),
                 ("Auto de infração", ["mapa-auto-infracao", "tese-defensiva-auto", "guia-defesa-administrativa"]),
                 ("Tempo especial", ["mapa-tecnico-tempo-especial"]),
                 ("Serviços do trabalhador", ["requerimento-beneficio-trabalhador", "simulacao-aposentadoria-trabalhador", "revisao-beneficio-trabalhador",
                                              "recurso-indeferimento-trabalhador", "preparacao-pericia-trabalhador"]),
                 ("Imposto e contribuição", ["conferencia-enquadramento", "isencao-ir-doenca-grave", "restituicao-teto", "guia-contribuicao-atraso", "planejamento-empresario"])],
}


def prateleira(itens: dict, perfil: str = "escritorio") -> list:
    """Escritório/empresa/contábil: crédito, nunca preço de varejo. Contábil bloqueado fica fora."""
    vis = [{k: (v.replace("mapa técnico", "mapa") if isinstance(v, str) else v) for k, v in it.items() if not k.startswith("preco")}
           for it in itens[perfil] if it.get("nivel") != "bloqueado"]  # sem nome técnico em tela
    if perfil in GRUPOS:
        ordem = {slug: (g, i) for g, (_, slugs) in enumerate(GRUPOS[perfil]) for i, slug in enumerate(slugs)}
        for it in vis:
            it["grupo"] = GRUPOS[perfil][ordem[it["slug"]][0]][0]
        vis.sort(key=lambda it: ordem[it["slug"]])
    return vis


def grupos(itens: dict, perfil: str) -> list:
    pr = prateleira(itens, perfil)
    return [{"grupo": g, "itens": [it for it in pr if it.get("grupo") == g]} for g, _ in GRUPOS.get(perfil, [])]


def faixas_planos(planos: dict, categoria: str = "escritorio") -> list:
    """Três faixas: categoria (sem preço nem número), opções (casos completos em destaque e preço mensal) e detalhe."""
    return [{"faixa": 1, "categoria": categoria, "titulo": "Planos para escritório"},
            {"faixa": 2, "opcoes": [{"plano": k, "nome": p["nome"], "casos_completos": p["casos"], "mensal": p["mensal"],
                                     "anual_exibicao": __import__("cobranca").exibicao_plano(k, "anual")} for k, p in planos.items()]},
            {"faixa": 3, "detalhe": [{"plano": k, "creditos": p["creditos"], "assentos": p["assentos"], "anual": p["anual"]} for k, p in planos.items()]}]
