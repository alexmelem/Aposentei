from __future__ import annotations
from core import apelidos, precos, servicos
_POSICAO = {s.slug: i for i, s in enumerate(servicos.CATALOGO)}
def item(slug: str, perfil: str) -> dict:
    s = servicos.obter(apelidos.resolver(slug))
    return {
        "slug": s.slug,
        "nome": s.nome_em(perfil),
        "descricao": s.descricao_em(perfil),
        "perfil": perfil,
        "ato": s.etapa_nome,
        "ordem": _POSICAO[s.slug],
        "modelo": "assinatura",
        "usa_ia": s.usa_ia,
        "creditos": s.creditos,
        "creditos_ia": s.creditos,
        "medidor": s.medidor,
        "preco_centavos": None,
        "preco_mensal_centavos": None,
        "preco_anual_centavos": None,
        "rotulo_plano": ("Incluido na assinatura - " + str(s.creditos) + " credito") if s.creditos
                        else "Incluido na assinatura",
        "destaque": s.slug in servicos.DESTAQUES.get(perfil, ()),
        "etapa": s.etapa,
    }
def lista(perfil: str, etapa: int = None) -> list:
    """Fonte unica do menu. Nao existe segunda lista em outro modulo."""
    itens = [s for s in servicos.CATALOGO if perfil in s.perfis]
    if etapa:
        itens = [s for s in itens if s.etapa == etapa]
    return [item(s.slug, perfil) for s in itens]
def prateleira(perfil: str) -> list:
    """Cartoes do perfil a partir do registro (ordem pelas ETAPAS, destaques primeiro). Detalhes de motor (nivel,
    saida permitida, adicional) vem da carga quando existirem; preco de varejo nunca sai para o profissional."""
    import cobranca as _cob  # import tardio: a carga depende do registro
    rico = {it["slug"]: it for it in _cob.CATALOGO.get(perfil, [])}
    saida = []
    for it in lista(perfil):
        base = {k: v for k, v in (rico.get(it["slug"]) or {}).items() if not k.startswith("preco")}
        motivo = servicos.TRAVAS.get(it["slug"], {}).get(perfil)
        saida.append({**{k: v for k, v in it.items() if not k.startswith("preco")}, **base,  # creditos da carga valem (o preco nao muda nesta correcao)
                      "slug": it["slug"], "ordem": it["ordem"], "destaque": it["destaque"], "medidor": it["medidor"], "nome": it["nome"], "descricao": it["descricao"] or base.get("descricao"), "etapa": it["etapa"],
                      "grupo": str(it["etapa"]) + ". " + it["ato"], "travado": motivo})
    if perfil == "empresa":  # v6, Tabela 15: o cartão mostra o mesmo crédito que a cobrança usa
        for x in saida:
            if x["slug"] in _cob.CREDITOS_EMPRESA:
                x["creditos"] = _cob.CREDITOS_EMPRESA[x["slug"]]
    saida.sort(key=lambda x: (x["etapa"], not x["destaque"], x["ordem"]))
    return _numerar(saida, perfil)
# v6 (dez/2026), seção 18: a empresa tem quatro grupos próprios; as funções do espaço (notas, caixa, Receita) ficam num quinto
GRUPOS_EMPRESA = (
    ("Exposição e risco", ("auditoria-exposicao", "diagnostico-passivo", "mapa-envelhecimento", "mapa-tecnico-tempo-especial")),
    ("Auto de infração e defesa", ("mapa-auto-infracao", "tese-defensiva-auto", "guia-orientacao-defesa")),
    ("Folha e contribuição", ("folha-pagamento", "conferencia-evento-folha", "conferencia-retencao", "simulacao-desoneracao")),
    ("Crédito e planejamento", ("conferencia-compensacao", "planejamento-empresario", "conferencia-enquadramento")),
)
ROMANO = ("I", "II", "III", "IV", "V", "VI", "VII", "VIII")
def _numerar(saida: list, perfil: str) -> list:
    """Numeral romano no grupo e dois dígitos no item, com contagem contínua entre grupos (seção 8.2)."""
    if perfil == "empresa":
        pos = {slug: (gi, nome) for gi, (nome, slugs) in enumerate(GRUPOS_EMPRESA) for slug in slugs}
        ordem = {slug: i for _, slugs in GRUPOS_EMPRESA for i, slug in enumerate(slugs)}
        for x in saida:
            gi, nome = pos.get(x["slug"], (len(GRUPOS_EMPRESA), "Funções do espaço"))
            x["_g"], x["grupo"] = gi, nome
        saida.sort(key=lambda x: (x["_g"], ordem.get(x["slug"], 99), x["ordem"]))
    else:
        for x in saida:
            x["_g"], x["grupo"] = x["etapa"], x["grupo"].split(". ", 1)[-1]
    gs = []
    for n, x in enumerate(saida, 1):
        if x["_g"] not in gs:
            gs.append(x["_g"])
        x["grupo_ordem"], x["numero"] = ROMANO[gs.index(x["_g"])], f"{n:02d}"
        del x["_g"]
    return saida
def grupos(perfil: str) -> list:
    """Grupos na ordem da prateleira: {"ordem": "I", "nome", "total", "itens"} (seção 8.2)."""
    out = []
    for x in prateleira(perfil):
        if not out or out[-1]["nome"] != x["grupo"]:
            out.append({"ordem": x["grupo_ordem"], "nome": x["grupo"], "grupo": f"{x['grupo_ordem']}. {x['grupo']}", "itens": [], "total": 0})
        out[-1]["itens"].append(x)
        out[-1]["total"] += 1
    return out
def fluxo(perfil: str) -> list:
    return [{"etapa": n, "nome": nome, "itens": [item(s.slug, perfil) for s in itens]}
            for n, nome, itens in servicos.fluxo(perfil)]
def planos() -> list:
    saida = []
    for p in precos.PLANOS:
        saida.append({
            "perfil": p.perfil, "plano": p.codigo, "nome": p.nome,
            "assentos": p.assentos, "mensal": float(p.mensal),
            "orcamento": float(p.orcamento), "franquia": precos.franquia(p.perfil, p.codigo),
            "ciclos": [precos.preco(p.perfil, p.codigo, c) for c in precos.MESES],
            "oabs": precos.oabs_do_plano(p.codigo),
        })
    return saida
