"""Etapa 6: catálogo, planos e taxas. Fonte de verdade: data/catalogo_v1.csv (o CSV prevalece sobre o prompt).

Nada de nome, preço ou crédito inventado. O bloco contábil é estrutura provisória (nomes não definidos).
"""
import csv
import unicodedata
from pathlib import Path

CSV = Path(__file__).parent / "data" / "catalogo_v1.csv"
CONTAGEM = {"consumidor": 9, "escritorio": 15, "empresa": 6}
CONTABIL_NIVEIS = {"habilitado": 8, "restrito": 3, "bloqueado": 6}
# nomes completos de benefício previdenciário: item de catálogo não pode se chamar assim
NOMES_BENEFICIO = ("aposentadoria por idade", "aposentadoria por tempo", "aposentadoria especial", "aposentadoria por invalidez", "aposentadoria por incapacidade",
                   "aposentadoria da pessoa com deficiencia", "aposentadoria do professor", "aposentadoria rural", "auxilio-doenca", "auxilio doenca",
                   "auxilio por incapacidade", "auxilio-acidente", "auxilio acidente", "pensao por morte", "salario-maternidade", "salario maternidade",
                   "beneficio de prestacao continuada", "bpc", "loas", "auxilio-reclusao")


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
    contabil, n = [], 0
    for nivel, q in CONTABIL_NIVEIS.items():
        for _ in range(q):
            n += 1
            contabil.append({"perfil": "contabil", "slug": f"contabil-{n:02d}", "nome": f"PROVISÓRIO {n:02d}: nome não definido", "nivel": nivel, "provisorio": True, "creditos": None})
    itens["contabil"] = contabil
    return itens


def validar(itens: dict) -> list:
    erros = []
    for perfil, q in CONTAGEM.items():
        if len(itens.get(perfil, [])) != q:
            erros.append(f"contagem_{perfil}")
    for perfil in CONTAGEM:
        for it in itens.get(perfil, []):
            nm = _ascii(it["nome"])
            if any(b in nm for b in NOMES_BENEFICIO):
                erros.append(f"nome_de_beneficio:{it['slug']}")
    if any(not it["provisorio"] for it in itens.get("contabil", [])):
        erros.append("contabil_sem_marca_provisoria")
    return erros


def consumir_credito(itens: dict, perfil: str, slug: str, reaproveita: bool = False, funcoes: int = 0) -> int:
    """Crédito interno do serviço (só escritório, contábil habilitado e empresa)."""
    if perfil == "contabil":
        it = next((x for x in itens["contabil"] if x["slug"] == slug), None)
        if not it:
            raise KeyError(slug)
        if it["nivel"] == "bloqueado":
            raise PermissionError("servico_bloqueado")
        raise LookupError("servico_provisorio")  # sem crédito definido: não cobra, não executa
    it = next((x for x in itens[perfil] if x["slug"] == slug), None)
    if not it:
        raise KeyError(slug)
    if slug == "auditoria-exposicao" and funcoes > 50:
        return it["creditos"] + 1  # regra condicional do CSV: quatro créditos acima de cinquenta funções
    return it["creditos_reaproveitamento"] if reaproveita and it["creditos_reaproveitamento"] is not None else it["creditos"]


def vitrine(itens: dict) -> list:
    """Consumidor: preço em real, nunca crédito."""
    return [{k: v for k, v in it.items() if k not in ("creditos", "creditos_reaproveitamento")} for it in itens["consumidor"]]


def prateleira(itens: dict, perfil: str = "escritorio") -> list:
    """Escritório/empresa: crédito, nunca preço de varejo."""
    return [{k: v for k, v in it.items() if not k.startswith("preco")} for it in itens[perfil]]


def faixas_planos(planos: dict, categoria: str = "escritorio") -> list:
    """Três faixas: categoria (sem preço nem número), opções (casos completos em destaque e preço mensal) e detalhe."""
    return [{"faixa": 1, "categoria": categoria, "titulo": "Planos para escritório"},
            {"faixa": 2, "opcoes": [{"plano": k, "nome": p["nome"], "casos_completos": p["casos"], "mensal": p["mensal"]} for k, p in planos.items()]},
            {"faixa": 3, "detalhe": [{"plano": k, "creditos": p["creditos"], "assentos": p["assentos"], "anual": p["anual"]} for k, p in planos.items()]}]
