from __future__ import annotations
from core import precos, servicos
_POSICAO = {s.slug: i for i, s in enumerate(servicos.CATALOGO)}
def item(slug: str, perfil: str) -> dict:
    s = servicos.obter(slug)
    return {
        "slug": s.slug,
        "nome": s.nome,
        "perfil": perfil,
        "ato": s.etapa_nome,
        "ordem": _POSICAO[s.slug],
        "modelo": "assinatura",
        "usa_ia": s.usa_ia,
        "creditos": s.creditos,
        "creditos_ia": s.creditos,
        "preco_centavos": None,
        "preco_mensal_centavos": None,
        "preco_anual_centavos": None,
        "rotulo_plano": ("Incluido na assinatura - " + str(s.creditos) + " credito") if s.creditos
                        else "Incluido na assinatura - sem credito",
        "destaque": slug in servicos.DESTAQUES.get(perfil, ()),
        "etapa": s.etapa,
    }
def lista(perfil: str, etapa: int = None) -> list:
    itens = [s for s in servicos.CATALOGO if perfil in s.perfis]
    if etapa:
        itens = [s for s in itens if s.etapa == etapa]
    return [item(s.slug, perfil) for s in itens]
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
