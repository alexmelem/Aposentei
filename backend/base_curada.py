"""Base curada da IA (Base_Curada_IA_v1.xlsx): atos, teses, prazos e serviço x tese, mais a varredura de proibições
(Orientação Peças e Defesas v1 + regras RIA-01 a RIA-24). Nenhum valor normativo nasce aqui: tudo vem da planilha."""
import os
import re
from pathlib import Path

ARQ = Path(__file__).parent / "data" / "Base_Curada_IA_v1.xlsx"
VERSAO_BASE = "base-curada-v1.1"
VERSAO_MOTOR_PECA = "pecas-v2"
VERSAO_MODELO_FORMA = "forma-v1"
CURADORIA_PADRAO = "Representante legal"
MODO = os.environ.get("BASE_CURADA_MODO", "construcao")  # RIA-23: construcao gera relatório de fatos; producao recusa pela regra de lacuna

FAIXA_MODELO = "Documento de apoio elaborado a partir dos documentos enviados. Não é parecer jurídico e não substitui a análise de advogado."
FAIXA_DEGRADADA = "SEM FUNDAMENTAÇÃO. NÃO PROTOCOLAR"
TEMPESTIVIDADE = "Prazo contado da data da ciência do ato, conforme a base vigente na data do ato."

# Regras de linguagem e as cinco proibições, para todas as IAs do produto (RIA-06 a RIA-12, RIA-21)
REGRAS_IA = (
    " REGRAS DA BASE CURADA (obrigatórias): nunca cite julgado, acórdão, súmula, tema ou precedente; nunca escreva número, data ou ementa de ato "
    "normativo de memória; nunca use norma genérica como 'conforme a legislação vigente', 'nos termos da lei' ou 'segundo a norma aplicável'; "
    "nunca calcule ou estime valor de benefício, de causa ou de multa; nunca afirme direito adquirido nem garanta resultado, chance, percentual de êxito "
    "ou prazo de órgão; afirme só o que o documento comprova; campo sem dado fica ausente, nunca estimado; quando a base não cobrir o ponto, diga que "
    "a base não cobre e não complete com conhecimento próprio.")

LINGUAGEM = ("Linguagem: uma ideia por período, no máximo 25 palavras; voz ativa; sem adjetivos de reforço (evidente, incontestável, notório); "
             "datas de ciência e marcos por extenso; dispositivo citado só literal, entre aspas, como está na base; sem promessa; sem percentual; fecho sóbrio.")

_JURIS = r"\b(s[úu]mula|ac[óo]rd[ãa]o|jurisprud[êe]ncia|precedente|julgado|REsp|RE\s?\d|AgRg|STJ|STF|TNU|TRF\s?\d|Tema\s+\d+)\b"
_PROMESSA = r"\b(garant\w+|certeza de (?:êxito|vit[óo]ria|aprova\w+)|com certeza ser[áa]|ser[áa] (?:deferid\w+|aprovad\w+|concedid\w+|provid\w+)|direito adquirido)\b"
_PERCENT = r"\b\d{1,3}\s?%\s*(?:de\s+)?(?:chance|probabilidade|êxito|sucesso)|\b(?:chance|probabilidade)s?\s+de\s+\d"
_GENERICA = r"(conforme a legisla[çc][ãa]o vigente|nos termos da lei|segundo a norma aplic[áa]vel|na forma da lei|de acordo com a legisla[çc][ãa]o)"
_PRAZO_ORGAO = r"\b(o INSS (?:ir[áa]|vai) (?:responder|decidir|pagar) em|ser[áa] julgad\w+ em \d+)"
_ATO = r"\b(?:Lei|Decreto(?:-Lei)?|Instru[çc][ãa]o Normativa|IN|Resolu[çc][ãa]o|Portaria)\s*(?:n[ºo°.]*\s*)?(\d[\d.]*(?:/\d+)?)"
_ARTIGO = r"\bart(?:igo)?\.?\s*\d+"
_DINHEIRO = r"R\$\s?\d"


def _s(v) -> str:
    return "" if v is None else str(v).strip()


def carregar(path: Path = ARQ) -> dict:
    """Lê a planilha. Linha 'A PREENCHER' nunca vira valor (fica pendente)."""
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)

    def linhas(aba):
        rows = [r for r in wb[aba].iter_rows(values_only=True) if any(c is not None for c in r)]
        cab = [_s(c) for c in rows[0]]
        return [{cab[i]: _s(v) for i, v in enumerate(r) if i < len(cab) and cab[i]} for r in rows[1:]]
    teses = linhas("05_teses_conferencia") + linhas("06_teses_peca")
    opc = lambda aba: linhas(aba) if aba in wb.sheetnames else []  # noqa: E731
    return {"atos": linhas("04_atos"), "teses": teses, "prazos": linhas("07_prazos"), "servico_tese": linhas("08_servico_tese"),
            "sementes": [x for x in opc("24_teses_semente") if x.get("codigo")], "pontos": [x for x in opc("25_pontos_recurso") if x.get("codigo")],
            "versao": VERSAO_BASE}


def _vazio(v: str) -> bool:
    return not v or v.upper().startswith("A PREENCHER")


def ato_publicado(a: dict) -> bool:
    return a.get("status") == "PUBLICADO" and not _vazio(a.get("numero")) and not _vazio(a.get("data")) and not _vazio(a.get("fonte"))


def tese_enunciada(t: dict, atos: dict) -> bool:
    """RIA-24: a tese sai do modo degradado sozinha quando está ENUNCIADA, com requisito e ato de fundamento publicado."""
    a = atos.get(t.get("ato_fundamento") or "")
    return t.get("status") == "ENUNCIADA" and not _vazio(t.get("enunciado")) and not _vazio(t.get("requisitos")) and bool(a) and ato_publicado(a)


FAMILIA = {"recurso_guiado": ("recurso administrativo", "PAR-01"), "recurso": ("recurso administrativo", "PAR-01"),
           "peca_judicial": ("peça judicial", "PAR-02"), "peticao_revisao": ("peça judicial", "PAR-02"), "defesa_auto": ("defesa administrativa", "PAR-03")}


def teses_da_familia(base: dict, tipo: str) -> tuple:
    """Devolve (teses aplicáveis enunciadas, códigos em lacuna). Só a tese de peça da família e as de conferência ligadas a ela."""
    atos = {a["codigo"]: a for a in base["atos"]}
    cod = FAMILIA[tipo][1]
    alvo = [t for t in base["teses"] if t.get("codigo") == cod]
    ok = [dict(t, ato=atos[t["ato_fundamento"]]) for t in alvo if tese_enunciada(t, atos)]
    return ok, [t["codigo"] for t in alvo if not tese_enunciada(t, atos)] or ([] if alvo else [cod])


def atos_citaveis(base: dict) -> list:
    return [a for a in base["atos"] if ato_publicado(a)]


def varrer(texto: str, citaveis: list) -> list:
    """G6: varredura bloqueante. Devolve os trechos acusados com o motivo."""
    achados = []
    for rx, motivo in ((_JURIS, "citação de julgado"), (_PROMESSA, "promessa ou garantia de resultado"), (_PERCENT, "percentual de êxito"),
                       (_GENERICA, "norma genérica sem identificação"), (_PRAZO_ORGAO, "promessa de prazo de órgão"), (_DINHEIRO, "valor calculado")):
        for m in re.finditer(rx, texto, re.I):
            achados.append({"motivo": motivo, "trecho": texto[max(0, m.start() - 40): m.end() + 40].strip()})
    nums = {re.sub(r"\D", "", a.get("numero") or "") for a in citaveis}
    for m in re.finditer(_ATO, texto, re.I):
        if re.sub(r"\D", "", m.group(1).split("/")[0]) not in nums:
            achados.append({"motivo": "ato citado fora da base", "trecho": texto[max(0, m.start() - 30): m.end() + 30].strip()})
    if not citaveis:
        for m in re.finditer(_ARTIGO, texto, re.I):
            achados.append({"motivo": "artigo citado sem ato publicado na base", "trecho": texto[max(0, m.start() - 30): m.end() + 30].strip()})
    vistos, out = set(), []
    for a in achados:  # um trecho por motivo
        if a["motivo"] not in vistos:
            vistos.add(a["motivo"]); out.append(a)
    return out


def bloco_teses(teses: list) -> str:
    if not teses:
        return ""
    return "TESES DA BASE (use somente estas, pelo código; cite o dispositivo literal entre aspas):\n" + "\n".join(
        f"{t['codigo']} v{t.get('versao') or '1'}: {t['enunciado']} | requisitos: {t['requisitos']} | não afirma: {t.get('nao_afirma') or '-'} | "
        f"ato: {t['ato'].get('tipo')} {t['ato'].get('numero')} de {t['ato'].get('data')} (v{t['ato'].get('versao') or '1'})" for t in teses)


ROTULO_SEMENTE = "tese candidata, sem enunciado na base"
NOTA_SEMENTE = "Esta tese ainda não tem enunciado na base. O sistema indica o caminho e não fundamenta com ele."


def sementes_do_tipo(base: dict, tipo: str) -> list:
    """BS-01: semente indica e nunca fundamenta. Recurso usa as ligadas aos pontos PR; judicial usa revisão e contagem; defesa usa os eixos de defesa."""
    sem = [x for x in base.get("sementes") or [] if x.get("pode_indicar", "SIM").upper() == "SIM"]
    fam = FAMILIA[tipo][1]
    if fam == "PAR-01":
        cods = {c.strip() for p in base.get("pontos") or [] for c in (p.get("teses_vinculadas") or "").split(";")}
        return [x for x in sem if x["codigo"] in cods or x["codigo"].startswith("CF-")]
    if fam == "PAR-02":
        return [x for x in sem if x["codigo"].startswith(("RV-", "CF-"))]
    return [x for x in sem if (x.get("eixo") or "").startswith("Defesa")]


def bloco_sementes(sem: list, pontos: list) -> str:
    out = []
    if pontos:
        out.append("PONTOS DE RECURSO (verifique cada um; só é sustentado quando um documento do caso mostra o fato, com página):\n" + "\n".join(
            f"{p['codigo']} {p['ponto']}: {p.get('pergunta') or ''} | documento: {p.get('documento_de_instrucao') or '-'}" for p in pontos))
    if sem:
        out.append("TESES CANDIDATAS (só para INDICAR caminho; nunca use como fundamento, nunca cite número de artigo, súmula ou tema):\n" + "\n".join(
            f"{x['codigo']} {x.get('titulo_semente')}: {x.get('pergunta_que_responde')} | quando indicar: {x.get('quando_indicar')}" for x in sem))
    if out:
        out.append('Inclua no JSON: "pontos": [{"codigo": "PR-xx", "ancora": "página N do DOCUMENTO"}] só para os pontos que um documento sustenta, '
                   'e "candidatas": ["código"] com até 6 teses candidatas que se aplicam aos fatos.')
    return "\n\n".join(out)
