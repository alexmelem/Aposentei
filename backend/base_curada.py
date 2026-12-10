"""Base curada da IA (Base_Curada_IA_v1.xlsx): atos, teses, prazos e serviço x tese, mais a varredura de proibições
(Orientação Peças e Defesas v1 + regras RIA-01 a RIA-24). Nenhum valor normativo nasce aqui: tudo vem da planilha."""
import os
import re
from pathlib import Path

ARQ = Path(__file__).parent / "data" / "Base_Curada_IA_v1.xlsx"
ARQ_INDICE = Path(__file__).parent / "data" / "Indice_Mestre_Fichas_v2.xlsx"
TRAVA = "BASE-TRAVADA-2026-12-04"
TERMO = "TC-2026-01"
VERSAO_BASE = "base-curada-v1.1"
VERSAO_MOTOR_PECA = "pecas-v2"
VERSAO_MODELO_FORMA = "forma-v1"
CURADORIA_PADRAO = "Representante legal"
MODO = os.environ.get("BASE_CURADA_MODO", "construcao")  # RIA-23: construcao gera relatório de fatos; producao recusa pela regra de lacuna

FAIXA_MODELO = "Documento de apoio elaborado a partir dos documentos enviados. Não é parecer jurídico e não substitui a análise de advogado."
FAIXA_DEGRADADA = "SEM FUNDAMENTAÇÃO. NÃO PROTOCOLAR"
TEMPESTIVIDADE = "Prazo contado da data da ciência do ato, conforme as normas vigentes na data do ato."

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


def carregar_indice(src=ARQ_INDICE) -> list:
    """Índice mestre das fichas: código, eixo, tese, estado da tese e estado da ficha (150 teses)."""
    import openpyxl
    wb = openpyxl.load_workbook(src, read_only=True, data_only=True)
    rows = [r for r in wb["01_Indice"].iter_rows(values_only=True) if any(c is not None for c in r)]
    return [{"codigo": _s(r[1]), "eixo": _s(r[2]), "tese": _s(r[3]), "estado_tese": _s(r[4]), "estado_ficha": _s(r[5]), "arquivo": _s(r[6]), "secao": _s(r[7])}
            for r in rows[1:] if r[1]]


def fora_de_uso(base: dict) -> set:
    """BE-09, BE-10, BE-23 e BE-24 hoje: nunca indicadas nem citadas (Protocolo de Indicação, etapa 5)."""
    return {i["codigo"] for i in base.get("indice") or [] if i.get("estado_tese") != "ACEITO_FUNDAMENTA" or i.get("estado_ficha", "").startswith("NAO_APLICAVEL")}


def carregar(path=ARQ, indice=ARQ_INDICE) -> dict:
    """Lê a planilha. Linha 'A PREENCHER' nunca vira valor (fica pendente)."""
    import openpyxl
    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    for aba in ("04_atos", "05_teses_conferencia", "06_teses_peca", "07_prazos", "08_servico_tese"):
        if aba not in wb.sheetnames:
            raise ValueError(f"aba_ausente:{aba}")

    def linhas(aba):
        rows = [r for r in wb[aba].iter_rows(values_only=True) if any(c is not None for c in r)]
        cab = [_s(c) for c in rows[0]]
        return [{cab[i]: _s(v) for i, v in enumerate(r) if i < len(cab) and cab[i]} for r in rows[1:]]
    teses = linhas("05_teses_conferencia") + linhas("06_teses_peca")
    opc = lambda aba: linhas(aba) if aba in wb.sheetnames else []  # noqa: E731
    return {"atos": linhas("04_atos"), "teses": teses, "prazos": linhas("07_prazos"), "servico_tese": linhas("08_servico_tese"),
            "sementes": [x for x in opc("24_teses_semente") if x.get("codigo")], "pontos": [x for x in opc("25_pontos_recurso") if x.get("codigo")], "defensivas": [x for x in opc("12_teses_defensivas_empresa") if x.get("codigo")],
            "indice": carregar_indice(indice) if indice else [], "versao": VERSAO_BASE}


def _vazio(v: str) -> bool:
    return not v or v.upper().startswith("A PREENCHER")


def ato_publicado(a: dict) -> bool:
    if a.get("codigo") in BLOQUEADOS:
        return False
    return a.get("status") == "PUBLICADO" and not _vazio(a.get("numero")) and not _vazio(a.get("data")) and not _vazio(a.get("fonte"))


BLOQUEADOS: set = set()  # AR-06: registro com divergência bloqueante aberta não é citado (preenchido pela saúde da base)


def tese_enunciada(t: dict, atos: dict) -> bool:
    """RIA-24: a tese sai do modo degradado sozinha quando está ENUNCIADA, com requisito e ato de fundamento publicado."""
    a = atos.get(t.get("ato_fundamento") or "")
    if t.get("codigo") in BLOQUEADOS:
        return False
    return t.get("status") == "ENUNCIADA" and not _vazio(t.get("enunciado")) and not _vazio(t.get("requisitos")) and bool(a) and ato_publicado(a)


FAMILIA = {"recurso_guiado": ("recurso administrativo", "PAR-01"), "recurso": ("recurso administrativo", "PAR-01"),
           "peca_judicial": ("peça judicial", "PAR-02"), "peticao_revisao": ("peça judicial", "PAR-02"), "defesa_auto": ("defesa administrativa", "PAR-03")}


def teses_da_familia(base: dict, tipo: str) -> tuple:
    """Devolve (teses aplicáveis enunciadas, códigos em lacuna). Só a tese de peça da família e as de conferência ligadas a ela."""
    atos = {a["codigo"]: a for a in base["atos"]}
    cod = FAMILIA[tipo][1]
    alvo = [t for t in base["teses"] if t.get("codigo") == cod]
    # além da tese da peça, as teses de impugnação (F-) e as de conferência/revisão (CF-, RV-) fundamentam o recurso e a peça judicial
    pref = ("F-", "CF-", "RV-", "TS-") if cod in ("PAR-01", "PAR-02") else ()  # TS-: teses e decisões incluídas e aprovadas pela curadoria
    ligadas = [t for t in base["teses"] if pref and str(t.get("codigo") or "").startswith(pref)]
    ok = [dict(t, ato=atos[t["ato_fundamento"]], apoio=atos_apoio(t, atos)) for t in alvo + ligadas if tese_enunciada(t, atos)]
    return ok, [t["codigo"] for t in alvo if not tese_enunciada(t, atos)] or ([] if alvo else [cod])


def atos_citaveis(base: dict) -> list:
    return [a for a in base["atos"] if ato_publicado(a)]


# Decisões aprovadas pela curadoria (tema/súmula com órgão): só elas podem ser citadas, pelo número e órgão registrados
DECISOES: list = []
_ORGAO_NOME = {"TNU": "Turma Nacional de Uniformiza\\w+", "STJ": "Superior Tribunal de Justi\\w+", "STF": "Supremo Tribunal Federal"}


def decisao_ref(t: dict) -> dict | None:
    """Tese de origem judicial aprovada: devolve número do tema/súmula, sigla do órgão e processo."""
    org = str(t.get("orgao") or "").upper()
    sig = next((k for k in _ORGAO_NOME if k in org or _ORGAO_NOME[k].split("\\")[0].upper() in org), "")
    m = re.search(r"(Tema|S[úu]mula)\s*(?:n[ºo°.]*\s*)?(\d+)", str(t.get("processo") or "") + " " + str(t.get("titulo") or ""), re.I)
    if not sig or not m:
        return None
    proc = re.search(r"PEDILEF\s*[\d.\-/A-Z]+|REsp\s*[\d.]+|ARE\s*[\d.]+|RE\s*[\d.]+", str(t.get("processo") or ""))
    return {"tipo": m.group(1).capitalize().replace("Sumula", "Súmula"), "numero": m.group(2), "orgao": sig, "processo": proc.group(0).strip(" /") if proc else ""}


def _sem_decisoes(texto: str) -> str:
    """Retira do texto as citações de decisões aprovadas (ex.: "Tema 213 da TNU", "TNU, Tema 213", o número do processo)."""
    for d in DECISOES:
        org = f"(?:{d['orgao']}|{_ORGAO_NOME[d['orgao']]})"
        tp = "Tema" if d["tipo"] == "Tema" else "S[úu]mula"
        ref = rf"{tp}\s*(?:n[ºo°.]*\s*)?{d['numero']}\b"
        texto = re.sub(rf"(?:\b(?:a|o|da|do|pela|pelo)\s+)?{org}\s*,?\s*(?:[a-zçãéêíóõú]+\s+){{0,4}}{ref}", " ", texto, flags=re.I)  # "a TNU decidiu no Tema 213"
        texto = re.sub(rf"{ref}(?:\s*(?:/|,|-|da|do|pela|pelo)\s*(?:a\s+|o\s+)?{org})?", " ", texto, flags=re.I)
        if d.get("processo"):
            texto = texto.replace(d["processo"], " ")
    return texto


def varrer(texto: str, citaveis: list) -> list:
    """G6: varredura bloqueante. Devolve os trechos acusados com o motivo. Decisão aprovada pela curadoria pode ser citada."""
    texto = _sem_decisoes(texto)
    achados = []
    for rx, motivo in ((_JURIS, "citação de julgado"), (_PROMESSA, "promessa ou garantia de resultado"), (_PERCENT, "percentual de êxito"),
                       (_GENERICA, "norma genérica sem identificação"), (_PRAZO_ORGAO, "promessa de prazo de órgão"), (_DINHEIRO, "valor calculado")):
        for m in re.finditer(rx, texto, re.I):
            achados.append({"motivo": motivo, "trecho": texto[max(0, m.start() - 40): m.end() + 40].strip()})
    nums = set()
    for a in citaveis:  # aceita "1/2022", "nº 1, de 28/12/2022", "2.110/2022" e "128/2022 (PRES/INSS)"
        n = str(a.get("numero") or "")
        nums |= {re.sub(r"\D", "", n), re.sub(r"\D", "", n.split("/")[0]), re.sub(r"\D", "", re.split(r"\s|\(", n)[0])}
    nums.discard("")
    for m in re.finditer(_ATO, texto, re.I):
        g = m.group(1)
        if re.sub(r"\D", "", g.split("/")[0]) not in nums and re.sub(r"\D", "", g) not in nums:
            achados.append({"motivo": "ato citado fora da base", "trecho": texto[max(0, m.start() - 30): m.end() + 30].strip()})
    if not citaveis:
        for m in re.finditer(_ARTIGO, texto, re.I):
            achados.append({"motivo": "artigo citado sem ato publicado na base", "trecho": texto[max(0, m.start() - 30): m.end() + 30].strip()})
    vistos, out = set(), []
    for a in achados:  # um trecho por motivo
        if a["motivo"] not in vistos:
            vistos.add(a["motivo"]); out.append(a)
    return out


def atos_apoio(t: dict, atos: dict) -> list:
    """Atos de apoio da tese (coluna atos_apoio, separados por ;): só os publicados entram como fundamento complementar."""
    out = []
    for c in str(t.get("atos_apoio") or "").replace(",", ";").split(";"):
        a = atos.get(c.strip())
        if a and ato_publicado(a):
            out.append(a)
    return out


def _frase(t, n: int = 220) -> str:
    """Corta a observação no fim de uma frase, nunca no meio."""
    t = str(t or "")
    if len(t) <= n:
        return t
    c = t[:n]
    return c[: c.rfind(".") + 1] if "." in c else c.rsplit(" ", 1)[0]


def _ato_txt(a: dict) -> str:
    d = str(a.get("data") or "")
    d = f"{d[8:10]}/{d[5:7]}/{d[:4]}" if re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) else d  # dd/mm/aaaa para o leitor
    return f"{a.get('tipo')} {a.get('numero')} de {d}"


def bloco_teses(teses: list) -> str:
    if not teses:
        return ""
    return ("TESES DA BASE (use somente estas, pelo código; a tese marcada com 'decisão' é exceção à regra de não citar julgado: cite só aquela decisão, do jeito indicado; cite o ato pelo tipo, número e data, ex.: Lei nº 8.213, de 24/07/1991). "
            "No texto ao titular nunca escreva versão (v1), 'a base registra', 'nível de verificação' nem códigos internos:\n") + "\n".join(
        f"{t['codigo']} v{t.get('versao') or '1'}: {t['enunciado']} | requisitos: {t['requisitos']} | não afirma: {t.get('nao_afirma') or '-'} | "
        f"ato: {_ato_txt(t['ato'])}"
        + (f" | decisão: pode citar exatamente como \"{d['tipo']} {d['numero']} da {d['orgao']}\"" + (f" ({d['processo']})" if d.get("processo") else "")
           if (d := decisao_ref(t)) and t.get("status") == "ENUNCIADA" else "")
        + ("".join(f" | apoio: {_ato_txt(x)} ({_frase(x.get('observacao'))})" for x in t.get("apoio") or []))
        for t in teses) + ("\nAtos de apoio: cite junto com o ato principal quando o caso tratar do assunto descrito; enunciado do CRPS só quando o benefício for o do enunciado, e então use o que o enunciado afirma como argumento. "
        "Escreva como o titular escreveria: nunca 'como apoio', 'tese', 'fundamento da camada' nem regras internas de montagem.")


ROTULO_SEMENTE = "tese candidata, sem enunciado na base"
NOTA_SEMENTE = "Esta tese ainda não tem enunciado na base. O sistema indica o caminho e não fundamenta com ele."


def sementes_do_tipo(base: dict, tipo: str) -> list:
    """BS-01: semente indica e nunca fundamenta. Recurso usa as ligadas aos pontos PR; judicial usa revisão e contagem; defesa usa os eixos de defesa."""
    fora = fora_de_uso(base)
    ficha = {i["codigo"]: i.get("estado_ficha") for i in base.get("indice") or []}
    ja = {x["codigo"] for x in base.get("sementes") or []}
    extra = [{"codigo": i["codigo"], "eixo": i["eixo"], "titulo_semente": i["tese"], "pergunta_que_responde": "", "documentos_que_sustentam": "",
              "o_que_nao_afirma": "Não afirma direito, valor nem resultado.", "quando_indicar": "", "versao": "1"} for i in base.get("indice") or [] if i["codigo"] not in ja]
    sem = [dict(x, ficha=ficha.get(x["codigo"], "SEM_FICHA")) for x in (base.get("sementes") or []) + extra
           if x.get("pode_indicar", "SIM").upper() == "SIM" and x["codigo"] not in fora and x["codigo"] not in BLOQUEADOS]
    fam = FAMILIA[tipo][1]
    if fam == "PAR-01":
        cods = {c.strip() for p in base.get("pontos") or [] for c in (p.get("teses_vinculadas") or "").split(";")}
        return [x for x in sem if x["codigo"] in cods or x["codigo"].startswith(("CF-", "PA-", "BE-"))]
    if fam == "PAR-02":
        return [x for x in sem if x["codigo"].startswith(("RV-", "CF-", "PJ-", "BE-"))]
    return [x for x in sem if (x.get("eixo") or "").startswith(("Defesa", "Empresa")) or x["codigo"].startswith("F-")]


def bloco_sementes(sem: list, pontos: list) -> str:
    out = []
    if pontos:
        out.append("PONTOS DE RECURSO (verifique cada um; só é sustentado quando um documento do caso mostra o fato, com página):\n" + "\n".join(
            f"{p['codigo']} {p['ponto']}: {p.get('pergunta') or ''} | documento: {p.get('documento_de_instrucao') or '-'}" for p in pontos))
    if sem:
        out.append("TESES CANDIDATAS (só para INDICAR caminho; nunca use como fundamento, nunca cite número de artigo, súmula ou tema):\n" + "\n".join(
            f"{x['codigo']} {x.get('titulo_semente')}: {x.get('pergunta_que_responde')} | quando indicar: {x.get('quando_indicar')}" for x in sem[:45]))
    if out:
        out.append('Inclua no JSON: "pontos": [{"codigo": "PR-xx", "ancora": "página N do DOCUMENTO"}] só para os pontos que um documento sustenta, '
                   'e "candidatas": ["código"] com até 6 teses candidatas que se aplicam aos fatos.')
    return "\n\n".join(out)


# Respostas Padronizadas ao Cliente v1 (texto literal, por estado)
RESPOSTAS = {
    "citavel": "Esse tema tem caminho na nossa base. Ele depende de conferir os documentos que você tem e do período a que se refere. Vou olhar o seu caso por esse ângulo e te dizer o que já está comprovado e o que falta comprovar.",
    "pendente": ("Esse tema tem caminho na nossa base e eu posso te indicar por onde começar. Uma ressalva de transparência: a fundamentação detalhada dessa tese ainda está "
                 "em revisão pela nossa curadoria, então o que eu te entrego agora é a direção e a lista do que comprovar. A peça em si depende da revisão final."),
    "sem_tese": ("O que o seu documento mostra é um ponto que a nossa base ainda não cobre. Vou te entregar o que foi encontrado e o que falta, em formato de conferência, "
                 "sem indicar caminho. Assim você não recebe uma direção que a base não sustenta, e o que eu te dou continua sendo útil para a conversa com um advogado."),
}


def fundamentos(teses: list, usados: set) -> list:
    """Teses aprovadas que a peça usou (origem tese:<código> em algum parágrafo), com o texto e a norma: vão ao fim do documento."""
    out = []
    for t in teses:
        if t["codigo"] not in usados:
            continue
        d = decisao_ref(t)
        out.append({"codigo": t["codigo"], "titulo": t.get("titulo") or t.get("tese") or t["codigo"], "enunciado": t.get("enunciado") or "",
                    "norma": _ato_txt(t["ato"]) + "".join(f"; {_ato_txt(x)}" for x in t.get("apoio") or []),
                    "decisao": f"{d['tipo']} {d['numero']} da {d['orgao']}" + (f" ({d['processo']})" if d.get("processo") else "") if d else ""})
    return out


def ressalva(data_txt: str) -> str:
    """Regra da ressalva: condição sob a qual a citação é permitida."""
    return (f"Ressalva: consulta à base em {data_txt}. Nenhuma norma está em nível curado; confira o dispositivo e a versão de cada ato na fonte "
            "antes do protocolo. A base é instrumento de apoio e não substitui a leitura da fonte por quem assina.")


# Protocolo de Indicação de Tese v1, Parte II (instrução de sistema, adaptada ao produto)
PROTOCOLO = (
    " PROTOCOLO DE INDICAÇÃO (obrigatório): 1. identifique o documento e o grau; 2. extraia achados com página e trecho; 3. descreva o ponto antes de qualquer tese; "
    "4. busque a tese pelo gatilho na base; 5. confira o estado da tese (não aprovada: não indique; em revisão: diga que aguarda decisão de curadoria); "
    "6. confira o estado da ficha (proposta pendente: indique e declare que a fundamentação ainda não passou por revisão); 7. confira o nível de verificação do ato; "
    "8. declare o marco temporal no formato 'a tese alcança X e não alcança Y', ou declare que não há marco registrado e peça a data do fato; "
    "9. monte a saída com o permitido, o limite e a ressalva; 10. registre a tese usada. Nunca comece pela tese. Nunca afirme nulidade, valor, nexo, incapacidade, "
    "suficiência de prova ou efeito futuro. Nunca presuma boa-fé em devolução de valores. Nunca apresente como caminho BE-09, BE-10, BE-23 ou BE-24.")
