"""Carga das bases do Aposentei! (planilha Bases_Carga_Aposentei_v1.xlsx + catálogo contábil v2), conforme o Manual de Carga v1.

Regras: FECHADO grava e fica ativo; PROVISORIO grava, fica ativo e leva marca de provisório; A_PREECHER grava como estrutura
pendente e não entra em consulta de negócio, cálculo nem leitura. Campo vazio continua vazio (nada é inferido).
Recusa a carga inteira quando a contagem obrigatória diverge, quando a escada de preço por crédito não é decrescente,
quando há código repetido ou classe de risco fora da lista fechada.
"""
import csv
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).parent / "data"
XLSX = DATA / "Bases_Carga_Aposentei_v1.xlsx"
CONTABIL_CSV = DATA / "catalogo_contabil_v2.csv"
STATUS = ("FECHADO", "PROVISORIO", "A_PREECHER")
CLASSES_RISCO = ("estrutura", "impedimento", "baixa_confianca", "calculo", "informativo")
ABAS = {  # aba -> (colunas obrigatórias, campo-chave)
    "01_catalogo_servicos": (["perfil", "ordem", "slug", "nome", "modelo_cobranca", "preco_centavos", "creditos", "status"], ("perfil", "slug")),
    "02_planos_taxas": (["tipo", "nome", "creditos", "preco_mensal_centavos", "preco_por_credito_centavos", "status"], ("tipo", "nome")),
    "03_protocolo_cnis": (["codigo", "bloco", "classe_risco", "amostravel", "descricao", "rotulo_ancora", "status"], ("codigo",)),
    "04_protocolo_ppp": (["codigo", "bloco", "classe_risco", "amostravel", "descricao", "rotulo_ancora", "status"], ("codigo",)),
    "05_protocolo_pagamento": (["codigo", "bloco", "classe_risco", "amostravel", "descricao", "rotulo_ancora", "status"], ("codigo",)),
    "06_protocolo_exposicao": (["codigo", "bloco", "classe_risco", "amostravel", "descricao", "rotulo_ancora", "status"], ("codigo",)),
    "07_protocolo_auto_infracao": (["codigo", "bloco", "classe_risco", "amostravel", "descricao", "rotulo_ancora", "status"], ("codigo",)),
    "08_dicionario_siglas": (["sigla", "familia", "descricao", "status"], ("sigla",)),
    "09_matriz_agentes": (["agente", "categoria", "tecnica_avaliacao", "exige_especificacao_substancia", "limite_numerico_aplicavel", "status"], ("agente",)),
    "10_hipoteses_revisao": (["codigo", "hipotese", "canal_consumidor", "documento_exigido", "estado_tipico", "status"], ("codigo",)),
    "11_rotas_prova": (["codigo", "rota", "o_que_prova", "o_que_nao_prova", "documento_obtido_com", "garantia", "status"], ("codigo",)),
    "12_catalogo_contabil": (["ordem", "nivel", "slug", "nome", "creditos", "status"], ("ordem",)),
    "13_base_normativa_limites": (["competencia", "norma", "status"], ("competencia",)),
    "14_textos_canonicos": (["codigo", "onde_aparece", "texto_exato", "status"], ("codigo",)),
}
ESPERADO = {"consumidor": 9, "escritorio": 15, "empresa": 6, "cnis": 48, "ppp_formal": 30, "ppp_conteudo": 28, "documental": 106,
            "pagamento": 21, "exposicao": 24, "auto_infracao": 18, "agentes": 23, "hipoteses": 13, "rotas": 7, "contabil": 17}


class CargaRecusada(Exception):
    pass


def _v(x):
    if x is None:
        return None
    s = str(x).strip()
    return s if s else None


def _ler_xlsx(path: Path) -> dict:
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    out = {}
    for ws in wb.worksheets:
        rows = [r for r in ws.iter_rows(values_only=True) if any(c is not None and str(c).strip() for c in r)]
        if not rows or ws.title not in ABAS and ws.title != "99_verificacao":
            continue
        head = [_v(c) for c in rows[0]]
        out[ws.title] = {"cabecalho": head, "linhas": [{h: _v(c) for h, c in zip(head, r) if h} for r in rows[1:]]}
    return out


def _ler_contabil(path: Path) -> list:
    with path.open(encoding="utf-8") as f:
        return [{k: _v(v) for k, v in r.items()} for r in csv.DictReader(f, delimiter="\t")]


def validar(abas: dict, contabil: list) -> list:
    """Lista de erros; vazia = carga aceita. Qualquer erro recusa a carga inteira."""
    erros = []
    for aba, (cols, _) in ABAS.items():
        if aba not in abas:
            erros.append(f"aba_ausente:{aba}")
            continue
        falta = [c for c in cols if c not in abas[aba]["cabecalho"]]
        if falta:
            erros.append(f"cabecalho:{aba}:{','.join(falta)}")
        for ln in abas[aba]["linhas"]:
            if ln.get("status") not in STATUS:
                erros.append(f"status_invalido:{aba}:{ln.get('status')}")
    if erros:
        return erros
    cat = abas["01_catalogo_servicos"]["linhas"]
    for p in ("consumidor", "escritorio", "empresa"):
        if sum(1 for x in cat if x["perfil"] == p) != ESPERADO[p]:
            erros.append(f"contagem:{p}")
    vistos = set()
    for x in cat:
        if (x["perfil"], x["slug"]) in vistos:
            erros.append(f"slug_repetido:{x['perfil']}:{x['slug']}")
        vistos.add((x["perfil"], x["slug"]))
        for k in ("preco_centavos", "preco_mensal_centavos", "preco_anual_centavos"):
            if x.get(k) is not None and not str(x[k]).isdigit():
                erros.append(f"preco_nao_inteiro:{x['slug']}:{k}")
    erros += escada(abas["02_planos_taxas"]["linhas"])
    proto = {"03_protocolo_cnis": [("CN-", "cnis")], "04_protocolo_ppp": [("PF-", "ppp_formal"), ("PP-", "ppp_conteudo")],
             "05_protocolo_pagamento": [("PG-", "pagamento")], "06_protocolo_exposicao": [("EX-", "exposicao")], "07_protocolo_auto_infracao": [("AI-", "auto_infracao")]}
    for aba, grupos in proto.items():
        lns = abas[aba]["linhas"]
        cods = [x["codigo"] for x in lns]
        erros += [f"codigo_repetido:{aba}:{c}" for c in sorted({c for c in cods if cods.count(c) > 1})]
        erros += [f"classe_risco_invalida:{aba}:{x['codigo']}" for x in lns if x.get("classe_risco") not in CLASSES_RISCO]
        for pref, k in grupos:
            if sum(1 for c in cods if c.startswith(pref)) != ESPERADO[k]:
                erros.append(f"contagem:{k}")
    for aba, k in (("09_matriz_agentes", "agentes"), ("10_hipoteses_revisao", "hipoteses"), ("11_rotas_prova", "rotas")):
        if len(abas[aba]["linhas"]) != ESPERADO[k]:
            erros.append(f"contagem:{k}")
    if len(contabil) != ESPERADO["contabil"]:
        erros.append("contagem:contabil")
    niveis = [x["nivel"] for x in contabil]
    if (niveis.count("HABILITADO"), niveis.count("RESTRICAO_SAIDA"), niveis.count("BLOQUEADO")) != (8, 3, 6):
        erros.append("contabil_niveis")
    if len(abas["14_textos_canonicos"]["linhas"]) != 4:
        erros.append("contagem:textos")
    return erros


def escada(linhas: list) -> list:
    """Preço por crédito estritamente decrescente: avulso, pacotes (20, 55, 115, 240) e planos (Escritório, Pro, Multi)."""
    av = [int(x["preco_por_credito_centavos"]) for x in linhas if x["tipo"] == "avulso"]
    pac = sorted(((int(x["creditos"]), int(x["preco_por_credito_centavos"])) for x in linhas if x["tipo"] == "pacote"))
    pla = sorted(((int(x["creditos"]), int(x["preco_por_credito_centavos"])) for x in linhas if x["tipo"] == "plano"))
    serie = av + [p for _, p in pac] + [p for _, p in pla]
    if len(serie) != 8 or any(b >= a for a, b in zip(serie, serie[1:])):
        return ["escada_de_preco_nao_decrescente"]
    return []


@lru_cache(maxsize=1)
def carga() -> dict:
    abas, contabil = _ler_xlsx(XLSX), _ler_contabil(CONTABIL_CSV)
    erros = validar(abas, contabil)
    if erros:
        raise CargaRecusada(erros)
    return {"abas": abas, "contabil": contabil}


def ativos(aba: str) -> list:
    """Consulta de negócio: só FECHADO e PROVISORIO (este com marca). A_PREECHER nunca sai daqui."""
    out = []
    for x in carga()["abas"][aba]["linhas"]:
        if x["status"] == "A_PREECHER":
            continue
        out.append({**x, "provisorio": x["status"] == "PROVISORIO"})
    return out


def pendentes(aba: str) -> list:
    return [x for x in carga()["abas"][aba]["linhas"] if x["status"] == "A_PREECHER"]


def texto(codigo: str) -> str:
    return next(x["texto_exato"] for x in ativos("14_textos_canonicos") if x["codigo"] == codigo)


def expressoes_proibidas() -> list:
    return [e.strip() for e in texto("TX-04").split(";") if e.strip()]


def verificacao() -> list:
    """Mesma conferência da aba 99: item, esperado, encontrado, confere."""
    a = carga()["abas"]
    cat = a["01_catalogo_servicos"]["linhas"]
    ppp = [x["codigo"] for x in a["04_protocolo_ppp"]["linhas"]]
    cnis = len(a["03_protocolo_cnis"]["linhas"])
    enc = {"consumidor": sum(x["perfil"] == "consumidor" for x in cat), "escritorio": sum(x["perfil"] == "escritorio" for x in cat),
           "empresa": sum(x["perfil"] == "empresa" for x in cat), "cnis": cnis, "ppp_formal": sum(c.startswith("PF-") for c in ppp),
           "ppp_conteudo": sum(c.startswith("PP-") for c in ppp), "documental": cnis + len(ppp), "pagamento": len(a["05_protocolo_pagamento"]["linhas"]),
           "exposicao": len(a["06_protocolo_exposicao"]["linhas"]), "auto_infracao": len(a["07_protocolo_auto_infracao"]["linhas"]),
           "agentes": len(a["09_matriz_agentes"]["linhas"]), "hipoteses": len(a["10_hipoteses_revisao"]["linhas"]), "rotas": len(a["11_rotas_prova"]["linhas"]),
           "contabil": len(carga()["contabil"])}
    return [{"item": k, "esperado": v, "encontrado": enc[k], "confere": enc[k] == v} for k, v in ESPERADO.items()]


async def gravar(db, arquivo: str = XLSX.name) -> dict:
    """Carga idempotente no banco: uma linha por (aba, chave), índice único; registro da execução em bases_cargas."""
    from datetime import datetime, timezone
    await db.bases.create_index([("aba", 1), ("chave", 1)], unique=True)
    lidas = gravadas = 0
    c = carga()
    fontes = [(aba, d["linhas"], ABAS[aba][1]) for aba, d in c["abas"].items() if aba in ABAS] + [("12_catalogo_contabil_v2", c["contabil"], ("slug",))]
    for aba, linhas, chave in fontes:
        for ln in linhas:
            lidas += 1
            k = "|".join(str(ln.get(f) or "") for f in chave)
            r = await db.bases.update_one({"aba": aba, "chave": k}, {"$set": {"aba": aba, "chave": k, "dados": ln, "status": ln.get("status"),
                                                                             "provisorio": ln.get("status") == "PROVISORIO"}}, upsert=True)
            gravadas += bool(r.upserted_id)
    log = {"arquivo": arquivo, "contabil": CONTABIL_CSV.name, "at": datetime.now(timezone.utc), "lidas": lidas, "novas": gravadas, "rejeitadas": 0,
           "pendentes_a_preencher": sum(len(pendentes(a)) for a in c["abas"] if a in ABAS)}
    if gravadas or not await db.bases_cargas.find_one({"arquivo": arquivo}):  # restart sem mudança não gera nova linha
        await db.bases_cargas.insert_one(dict(log))
    return log
