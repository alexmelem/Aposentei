"""Peças e defesas por IA (Orientação Peças e Defesas v1): fato, tese e forma separados. O fato vem do Motor com página e trecho,
a tese só da base curada (base_curada.py) e a forma do esqueleto fixo de cada família. Sem tese na base, a saída é o
'Relatório de fatos e lacunas' (modo degradado, RIA-19), com o direito em branco e a faixa SEM FUNDAMENTAÇÃO."""
import json
import re

import base_curada as _bc

DIREITO = ("do direito", "do mérito", "das preliminares", "da tutela de urgência")
TIPOS = {
    "recurso": {"nome": "Recurso administrativo contra o indeferimento", "secoes": [
        "Identificação do recorrente e do benefício", "Ato recorrido e data da ciência", "Tempestividade", "Dos fatos", "Do direito",
        "Do pedido de reforma", "Dos documentos que instruem", "Fecho, local, data e assinatura"]},
    "recurso_guiado": {"nome": "Recurso guiado contra a negativa do INSS (assessoramento)", "secoes": [
        "Seus dados e o benefício", "Ato recorrido e data da ciência", "Tempestividade", "Dos fatos", "Do direito",
        "Do pedido de reforma", "Dos documentos que instruem", "Fecho, local, data e assinatura"]},
    "peca_judicial": {"nome": "Petição inicial previdenciária", "secoes": [
        "Endereçamento", "Qualificação das partes", "Síntese do ato impugnado", "Dos fatos", "Do direito", "Da tutela de urgência",
        "Dos pedidos", "Das provas", "Valor da causa", "Fecho, local, data e assinatura"], "condicionais": ["Da tutela de urgência"]},
    "peticao_revisao": {"nome": "Petição de revisão do benefício", "secoes": [
        "Endereçamento", "Qualificação das partes", "Síntese do ato impugnado", "Dos fatos", "Do direito", "Da tutela de urgência",
        "Dos pedidos", "Das provas", "Valor da causa", "Fecho, local, data e assinatura"], "condicionais": ["Da tutela de urgência"]},
    "defesa_auto": {"nome": "Guia de defesa administrativa do auto de infração (subsídio)", "secoes": [
        "Identificação do auto", "Identificação do autuado", "Tempestividade", "Dos fatos apurados", "Das preliminares", "Do mérito",
        "Da prova documental", "Dos pedidos", "Fecho e encaminhamento ao profissional habilitado"], "condicionais": ["Das preliminares"]},
}
SLUG_TIPO = {"recurso-negativa": "recurso_guiado", "recurso-indeferimento": "recurso", "peca-judicial-recurso": "peca_judicial", "acao-justica": "peca_judicial",
             "peticao-revisao": "peticao_revisao", "analise-revisao": "peticao_revisao", "revisao-beneficio": "peticao_revisao",
             "tese-defensiva-auto": "defesa_auto", "guia-defesa-administrativa": "defesa_auto", "guia-orientacao-defesa": "defesa_auto"}
# G2: documentos obrigatórios por serviço (Tabela 1), em tipos de documento do app
DOCS_OBRIGATORIOS = {"recurso_guiado": ["cnis", "carta_inss"], "recurso": ["cnis", "carta_inss"], "peca_judicial": ["cnis", "carta_inss"],
                     "peticao_revisao": ["cnis", "carta_inss"], "defesa_auto": []}  # auto de infração ainda não é tipo de documento do app
AVISO = "Minuta montada a partir dos documentos e da conferência do caso. A responsabilidade técnica é de quem assina. O produto não protocola."
AVISO_GUIADO = ("Assessoramento guiado, não é peça jurídica: a IA sugere e você decide o texto final. Confira cada fato antes de enviar "
                "o recurso pelo Meu INSS (Recurso > Novo recurso).")
_JSON = ('Responda SOMENTE JSON: {"titulo": "", "secoes": [{"titulo": "", "paragrafos": [{"texto": "", "origem": ""}]}], "pendencias": [""]}. '
         'Em cada parágrafo, "origem" é obrigatória e é uma destas: "fato:<código da regra> página N do DOCUMENTO" (achado com âncora), '
         '"relato:titular" (o que a pessoa contou, sempre apresentado como declaração dela e não como fato comprovado), '
         '"tese:<código da base>", "dado:<campo do caso>", "forma" (endereçamento, transição, fecho) ou "lacuna". Não repita a mesma pendência.')
SYSTEM_GUIADO = ("Você ajuda o próprio segurado a escrever o recurso administrativo dele ao INSS, em primeira pessoa e linguagem simples. "
                 "Use SOMENTE os fatos entregues; nunca invente data, número, documento ou norma; onde faltar dado, escreva [A PREENCHER: o que falta]; "
                 "cite a origem do fato documental entre parênteses (página N do DOCUMENTO). Siga a orientação do segurado quando houver, desde que não "
                 "contrarie os fatos nem a ordem do recurso. Achado divergente entra como ressalva nomeada, com as duas origens, nunca como questão resolvida. "
                 + _bc.LINGUAGEM + _bc.REGRAS_IA + _bc.PROTOCOLO + " " + _JSON)
SYSTEM = ("Você monta documentos previdenciários brasileiros em português claro e formal. Você NÃO cria tese jurídica: seleciona e ordena as teses "
          "da base entregue, preenche a forma e conecta ao fato. Use SOMENTE os fatos, datas e trechos entregues; cite a origem de cada fato documental "
          "entre parênteses (página N do DOCUMENTO); onde faltar dado, escreva [A PREENCHER: o que falta]. Achado divergente entra como ressalva nomeada, "
          "com as duas origens, nunca como afirmação resolvida. Nunca calcule valor de benefício, de causa ou de multa. "
          + _bc.LINGUAGEM + _bc.REGRAS_IA + _bc.PROTOCOLO + " " + _JSON)


def fatos_do_caso(saida: dict | None, entrada: dict | None, titular: dict, tempo: dict | None, documentos: list, relato: str) -> str:
    """Pacote de fatos entregue à IA: só o que foi lido e conferido, com a âncora de cada ponto."""
    linhas = [f"Titular: {titular.get('nome') or '[A PREENCHER: nome]'}; CPF: {titular.get('cpf') or '[A PREENCHER: CPF]'}; "
              f"nascimento: {titular.get('nascimento') or '[A PREENCHER]'}; sexo: {titular.get('sexo') or '[A PREENCHER]'}"]
    k = (entrada or {}).get("concessao") or {}
    if k:
        linhas.append(f"Benefício: espécie {k.get('especie') or '[A PREENCHER]'}; DER {k.get('der') or '-'}; DIB {k.get('dib') or '-'}")
    if tempo:
        linhas.append(tempo["texto"] + (f" Carência: {tempo['carencia']} meses." if tempo.get("carencia") is not None else ""))
    for r in (saida or {}).get("resultados") or []:
        if r["estado"] == "ausente" and not r.get("itens"):
            continue
        anc = "; ".join(f"página {a['pagina']} do {a.get('documento') or 'documento'}: “{a['trecho']}”" for a in (r.get("ancora") or [])[:3])
        itens = "; ".join(i.get("descricao") or "" for i in (r.get("itens") or [])[:8])
        linhas.append(f"[{r['regra']['id']} {r['regra']['nome']}] {r['estado'].upper()}: {r.get('memoria') or ''} {itens} ({anc})".strip())
    if documentos:
        linhas.append("Documentos no caso: " + ", ".join(documentos))
    if relato.strip():
        linhas.append("Relato do titular ou do profissional (não é documento, não serve de âncora): " + relato.strip()[:3000])
    return "\n".join(linhas)


def _e_direito(titulo: str) -> bool:
    return titulo.strip().lower() in DIREITO


def secoes_do_tipo(tipo: str, teses: list) -> list:
    """G4: ordem obrigatória; a seção condicional só entra quando a base tiver tese aplicável."""
    t = TIPOS[tipo]
    return [s for s in t["secoes"] if s not in t.get("condicionais", []) or teses]


def lacuna_txt(lacunas: list, cliente: bool = False) -> str:
    if cliente:  # código de tese é informação interna
        return "[A PREENCHER: fundamentação. A base ainda não cobre este ponto.]"
    return f"[A PREENCHER: fundamentação. A base curada ainda não cobre este ponto ({', '.join(lacunas) or 'sem tese'}).]"


def prompt(tipo: str, fatos: str, teses: list | None = None, lacunas: list | None = None, apoio: str = "") -> str:
    teses, lacunas = teses or [], lacunas or []
    secs = secoes_do_tipo(tipo, teses)
    direito = (_bc.bloco_teses(teses) if teses else
               f"A BASE CURADA NÃO TEM TESE PARA ESTE DOCUMENTO. Nas seções de direito ({', '.join(s for s in secs if _e_direito(s))}) escreva só o parágrafo "
               f"\"{lacuna_txt(lacunas, tipo == 'recurso_guiado')}\" com origem \"lacuna\", sem citar nenhuma norma, lei, artigo ou ato.")
    extra = " A seção 'Valor da causa' é só o campo [A PREENCHER: valor da causa declarado pelo responsável técnico]." if "Valor da causa" in secs else ""
    return (f"Monte: {TIPOS[tipo]['nome']}. Use exatamente estas seções, nesta ordem: {', '.join(secs)}.{extra} "
            f"Em 'pendencias', liste cada [A PREENCHER] e cada documento que ainda falta.\n\n{direito}\n\n{apoio}\n\nFATOS DO CASO:\n{fatos}")


def _par(p) -> tuple:
    if isinstance(p, dict):
        return str(p.get("texto") or "").strip()[:4000], str(p.get("origem") or "").strip()[:120]
    return str(p).strip()[:4000], ""


def ler(raw: str, tipo: str, teses: list | None = None, lacunas: list | None = None, sementes: list | None = None, pontos: list | None = None, grau: str | None = None) -> dict:
    """Lê a saída do modelo e aplica G4 (ordem) e G5 (origem por parágrafo). Parágrafo sem origem é retirado e vira pendência."""
    teses, lacunas = teses or [], lacunas or []
    m = re.search(r"\{.*\}", raw or "", re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except Exception:
        d = {}
    vindas = [s for s in d.get("secoes") or [] if isinstance(s, dict)]
    if not vindas:
        raise ValueError("resposta_invalida")
    codigos = {t["codigo"] for t in teses}
    pend = [str(p)[:300] for p in d.get("pendencias") or []][:40]
    bloqueados = 0
    secoes = []
    esperadas = secoes_do_tipo(tipo, teses)
    nomes = {x.lower() for x in esperadas}
    for i, titulo in enumerate(esperadas):
        src = next((s for s in vindas if str(s.get("titulo") or "").strip().lower() == titulo.lower()), None)
        if src is None:  # por posição só se aquela seção não tiver o título de outra seção do esqueleto
            pos = vindas[i] if i < len(vindas) else {}
            src = {} if str(pos.get("titulo") or "").strip().lower() in nomes else pos
        pars, origens = [], []
        for p in (src.get("paragrafos") or [])[:30]:
            texto, origem = _par(p)
            if not texto:
                continue
            o = origem.lower()
            if _e_direito(titulo):
                if not teses or not any(o.startswith(f"tese:{c.lower()}") for c in codigos):
                    continue  # direito só com tese da base; sem tese, a lacuna é fixa abaixo
            elif "fato" in titulo.lower() and not (o.startswith(("fato:", "relato")) or o == "lacuna" or "[A PREENCHER" in texto):
                bloqueados += 1
                continue
            elif not o:
                bloqueados += 1
                continue
            pars.append(texto)
            origens.append(origem)
        if _e_direito(titulo) and not pars:
            pars, origens = [lacuna_txt(lacunas, tipo == "recurso_guiado")], ["lacuna"]
        if titulo == "Valor da causa":
            pars, origens = ["[A PREENCHER: valor da causa declarado pelo responsável técnico]"], ["campo"]
        if titulo == "Tempestividade":
            pars, origens = [_bc.TEMPESTIVIDADE] + pars, ["forma"] + origens
        if not pars:
            pars, origens = [f"[A PREENCHER: {titulo.lower()}]"], ["lacuna"]
        secoes.append({"titulo": titulo, "paragrafos": pars, "origens": origens})
    if bloqueados:
        pend.append(f"{bloqueados} parágrafo(s) retirado(s) por não ter origem (fato com página ou tese com código)")
    texto = "\n".join(p for s in secoes for p in s["paragrafos"])
    pend += [x.strip() or "dado faltante" for x in re.findall(r"\[A PREENCHER:?([^\]]*)\]", texto)]  # toda lacuna do texto entra nas pendências
    vistos, unicas = set(), []
    for x in pend:  # sem repetição: mesma lacuna com e sem colchetes conta uma vez
        k = re.sub(r"[^a-z0-9]+", " ", re.sub(r"\[?A PREENCHER:?", "", x, flags=re.I).lower()).strip()
        if k and k not in vistos:
            vistos.add(k); unicas.append(re.sub(r"^\[?A PREENCHER:?\s*|\]$", "", x.strip(), flags=re.I))
    pend = unicas[:30]
    degradado = not teses
    nome = TIPOS[tipo]["nome"]
    sus = {str(x.get("codigo")): str(x.get("ancora") or "")[:200] for x in d.get("pontos") or [] if isinstance(x, dict) and x.get("ancora")}
    mapa = [{"codigo": p["codigo"], "ponto": p["ponto"], "camada": p.get("camada"), "documento": re.sub(r"\bD-\d+\s*", "", p.get("documento_de_instrucao") or "").strip(" ,;"),
             "pergunta": p.get("pergunta"),
             "estado": "sustentado" if sus.get(p["codigo"]) else "levantado", "ancora": sus.get(p["codigo"], "")} for p in pontos or []]
    por_cod = {x["codigo"]: x for x in sementes or []}
    cand = [{"codigo": c, "titulo": por_cod[c].get("titulo_semente"), "pergunta": por_cod[c].get("pergunta_que_responde"),
             "documentos": por_cod[c].get("documentos_que_sustentam"), "nao_afirma": por_cod[c].get("o_que_nao_afirma"), "versao": por_cod[c].get("versao") or "1",
             "ficha": por_cod[c].get("ficha"), "resposta": _bc.RESPOSTAS["pendente"] if por_cod[c].get("ficha") != "APROVADA" else _bc.RESPOSTAS["citavel"]}
            for c in dict.fromkeys(str(x) for x in d.get("candidatas") or []) if c in por_cod][:6]
    return {"titulo": (f"Relatório de fatos e lacunas: {nome}" if degradado else str(d.get("titulo") or nome))[:200], "secoes": secoes,
            "pendencias": pend, "aviso": AVISO_GUIADO if tipo == "recurso_guiado" else AVISO, "degradado": degradado,
            "lacunas": lacunas if degradado else [], "teses_usadas": [f"{t['codigo']} v{t.get('versao') or '1'}" for t in teses],
            "pontos": mapa, "candidatas": cand, "grau": (grau or "primeiro_grau") if tipo in ("recurso", "recurso_guiado") else None,
            "resposta": _bc.RESPOSTAS["sem_tese"] if degradado else _bc.RESPOSTAS["citavel"]}


def faixa(p: dict) -> str:
    """Faixa fixa no rodapé de todas as páginas; não existe configuração que a desligue."""
    partes = []
    if p.get("degradado"):
        partes.append(_bc.FAIXA_DEGRADADA)
    if p.get("tipo") in ("recurso_guiado", "defesa_auto"):
        partes.append(_bc.FAIXA_MODELO)
    return " · ".join(partes)


def carimbo(modelo: str, responsavel: str, quando: str, teses_usadas: list, lacunas: list, motor_id: str | None, grau: str | None = None,
            versao_base: str | None = None) -> dict:
    """G7 / RG-01: versões do motor, da base e do modelo, data e responsável."""
    return {"motor": _bc.VERSAO_MOTOR_PECA, "motor_conferencia": motor_id, "base": versao_base or _bc.VERSAO_BASE, "forma": _bc.VERSAO_MODELO_FORMA, "modelo": modelo,
            "gerado_em": quando, "responsavel": responsavel, "curadoria": _bc.CURADORIA_PADRAO, "trava": _bc.TRAVA, "termo": _bc.TERMO, "teses": teses_usadas, "lacunas": lacunas, "grau": grau}


def prompt_secao(tipo: str, fatos: str, secao: dict, orientacao: str) -> str:
    """Sugestão para UMA seção, seguindo a orientação de quem controla a peça."""
    regra = " Esta é uma seção de direito: sem tese da base, mantenha o campo [A PREENCHER] e não cite norma." if _e_direito(secao["titulo"]) else ""
    return (f"Reescreva só a seção '{secao['titulo']}' de: {TIPOS[tipo]['nome']}. Texto atual: {' '.join(secao['paragrafos'])[:4000]}\n"
            f"Orientação: {orientacao.strip()[:1000] or 'melhore a clareza mantendo os fatos'}.{regra}\nResponda SOMENTE JSON: "
            '{"secoes": [{"titulo": "", "paragrafos": [{"texto": "", "origem": ""}]}], "pendencias": []}' + f"\n\nFATOS DO CASO:\n{fatos}")


def ler_secao(raw: str) -> dict:
    m = re.search(r"\{.*\}", raw or "", re.S)
    d = json.loads(m.group(0)) if m else {}
    s = (d.get("secoes") or [{}])[0]
    pars = [t for t, _ in (_par(p) for p in s.get("paragrafos") or []) if t]
    if not pars:
        raise ValueError("resposta_invalida")
    return {"paragrafos": pars, "pendencias": [str(x)[:300] for x in d.get("pendencias") or []][:20]}


GRAU_TXT = {"primeiro_grau": "Grau: primeiro grau (recurso contra a decisão do INSS). O grau seguinte é nova contratação.",
            "segundo_grau": "Grau: segundo grau (recurso contra a decisão que negou o primeiro recurso)."}


CODIGO_INTERNO = re.compile(r"\s*\(?\b(?:PR|CF|BE|PAR|PA|PJ|PG|RV|CA|AL|AT|F|D)-\d{1,3}\b\)?[,;]?")


def limpar(t: str) -> str:
    """Remove código interno (tese, ponto, documento, verificação) de texto que o cliente vê."""
    return re.sub(r"\s{2,}", " ", re.sub(r"\(\s*\)", "", CODIGO_INTERNO.sub("", t or ""))).strip()


def paragrafos(p: dict, interno: bool = True) -> list:
    """interno=False (cliente): sem teses, pontos com código nem modo de aplicação; só o texto, as pendências e a ressalva."""
    out = [GRAU_TXT[p["grau"]], ""] if p.get("grau") in GRAU_TXT else []
    for s in p["secoes"]:
        out.append(s["titulo"].upper())
        out.extend(s["paragrafos"])
        out.append("")
    if p.get("pendencias"):
        out.append("PENDÊNCIAS ANTES DE USAR O DOCUMENTO")
        out.extend(f"• {x}" for x in p["pendencias"])
        out.append("")
    if p.get("pontos") and interno:
        out.append("MAPA DOS PONTOS DE RECURSO")
        out.extend(f"• {x['codigo']} {x['ponto']}: " + (f"sustentado ({x['ancora']})" if x["estado"] == "sustentado" else f"levantado, falta documento ({x.get('documento') or '-'})")
                   for x in p["pontos"])
        out.append("")
    if not interno and any(x["estado"] != "sustentado" for x in p.get("pontos") or []):
        out.append("DOCUMENTOS QUE AINDA FORTALECEM O RECURSO")
        out.extend(f"• {x.get('documento') or 'documento'}: sustenta o ponto “{x['ponto']}”." for x in p["pontos"] if x["estado"] != "sustentado")
        out.append("")
    if p.get("candidatas") and interno:
        out.append("TESES CANDIDATAS")
        for x in p["candidatas"]:
            out.append(f"{_bc.ROTULO_SEMENTE}. {x['titulo']} (tese {x['codigo']}, versão {x['versao']}, do banco de sementes). O que esta tese não afirma: {x['nao_afirma']}.")
            if x.get("pergunta"):
                out.append(f"Pergunta que responde: {x['pergunta']} Documentos que sustentam: {x['documentos']}.")
            if x.get("ficha") != "APROVADA":
                out.append("A fundamentação desta tese ainda não passou por revisão da curadoria: o que se entrega é a direção e a lista do que comprovar.")
        out.append(_bc.NOTA_SEMENTE)
        out.append("")
    if not interno:
        out = [limpar(x) if x else x for x in out]
    out.append(p["aviso"])
    if p.get("carimbo"):
        out.append(_bc.ressalva(str(p["carimbo"].get("gerado_em") or "")[:10]))
    if p.get("validada"):
        v = p["validada"]
        out.append(f"Validado em {v['em_txt']}, por {v['nome']}. Versão {p.get('versao')}. A edição acontece no arquivo baixado.")
    c = p.get("carimbo")
    if c:
        out.append(f"Carimbo: motor {c['motor']}; base {c['base']}; forma {c['forma']}; modelo {c['modelo']}; gerado em {c['gerado_em']}; "
                   f"responsável técnico: {c['responsavel']}; curadoria: {c['curadoria']}; trava: {c.get('trava') or '-'}; termo: {c.get('termo') or '-'}"
                   + (f"; teses: {', '.join(c['teses']) or 'nenhuma'}; lacunas de base: {', '.join(c['lacunas']) or 'nenhuma'}" if interno else "") + (f"; grau: {c['grau'].replace('_', ' ')}" if c.get("grau") else "") + ".")
    return out


# Questionário de decisão (o segurado escolhe; o sistema monta). Códigos ficam só no servidor.
ETAPAS = ["Seus dados e o benefício", "Ato recorrido e data da ciência", "Tempestividade", "Dos fatos", "Do pedido de reforma", "Dos documentos que instruem"]
SYSTEM_QUEST = ("Você prepara um questionário curto para o próprio segurado decidir o rumo do recurso dele ao INSS. Leia os fatos (a decisão ou notificação "
                "lida, com página e trecho) e os PONTOS e TESES internos entregues. Formule de 4 a 8 perguntas em linguagem simples, na ordem de montagem "
                "do recurso, com o campo etapa igual a uma destas: " + ", ".join(ETAPAS) + ". Primeiro confirme os dados e o benefício, depois a decisão e a "
                "data em que a pessoa soube dela, depois o prazo, depois os fatos que ela quer contestar, depois o que ela pede e por fim os documentos. "
                "Use tipo 'escolha' (2 a 4 opções, a última sempre 'Não sei ou prefiro não incluir') quando o caso oferecer caminhos; use tipo 'texto' "
                "(sem opções) quando faltar uma informação que só a pessoa sabe e que o documento não traz, como a data da ciência. Nunca escreva código, nome de tese, norma, artigo, julgado, "
                "chance, valor ou promessa nos textos. Cada opção aponta, só no campo interno, os códigos de ponto (PR-xx) e de tese que ela aciona."
                + _bc.REGRAS_IA + ' Responda SOMENTE JSON: {"perguntas": [{"etapa": "", "tipo": "escolha", "texto": "", "porque": "", "opcoes": [{"texto": "", "pontos": [""], "teses": [""]}]}]}')


def prompt_questionario(fatos: str, pontos: list, sementes: list) -> str:
    return (_bc.bloco_sementes(sementes, pontos).split("Inclua no JSON")[0] + f"\n\nFATOS DO CASO:\n{fatos}")


def ler_questionario(raw: str, pontos: list, sementes: list) -> list:
    """Valida o questionário: só códigos que existem e não estão bloqueados; texto sem código nem proibição."""
    m = re.search(r"\{.*\}", raw or "", re.S)
    d = json.loads(m.group(0)) if m else {}
    ok_p, ok_t = {p["codigo"] for p in pontos}, {x["codigo"] for x in sementes}
    out = []
    for i, q in enumerate((d.get("perguntas") or [])[:8]):
        etapa = next((e for e in ETAPAS if e.lower() == str(q.get("etapa") or "").strip().lower()), "Dos fatos")
        texto_q = str(q.get("texto") or "").strip()[:300]
        if str(q.get("tipo")) == "texto":  # informação que só a pessoa sabe
            if texto_q and not _bc.varrer(texto_q, []) and not CODIGO_INTERNO.search(texto_q):
                out.append({"id": f"q{i}", "etapa": etapa, "tipo": "texto", "texto": texto_q, "porque": limpar(str(q.get("porque") or ""))[:240], "opcoes": []})
            continue
        ops = []
        for j, o in enumerate((q.get("opcoes") or [])[:5]):
            texto = str(o.get("texto") or "").strip()[:240]
            if not texto or re.search(r"\b[A-Z]{1,3}-\d{2}\b", texto) or _bc.varrer(texto, []):
                continue
            ops.append({"id": f"o{j}", "texto": texto, "pontos": [c for c in o.get("pontos") or [] if c in ok_p], "teses": [c for c in o.get("teses") or [] if c in ok_t]})
        if len(ops) >= 2 and texto_q and not CODIGO_INTERNO.search(texto_q):
            if not any("não sei" in o["texto"].lower() for o in ops):
                ops.append({"id": "nao_sei", "texto": "Não sei ou prefiro não incluir", "pontos": [], "teses": []})
            out.append({"id": f"q{i}", "etapa": etapa, "tipo": "escolha", "texto": texto_q, "porque": limpar(str(q.get("porque") or ""))[:240], "opcoes": ops})
    if len(out) < 2:
        raise ValueError("questionario_invalido")
    return sorted(out, key=lambda x: ETAPAS.index(x["etapa"]))  # sequência de montagem do recurso


DOC_PALAVRA = [("cnis", "cnis"), ("ppp", "ppp"), ("carteira", "ctps"), ("ctps", "ctps"), ("laudo", "laudo"), ("carta", "carta_inss"), ("decisão", "carta_inss"),
               ("exig", "carta_inss"), ("junta", "decisao_junta"), ("extrato", "extrato_pagamento")]


def avaliar(perguntas: list, respostas: dict, pontos: list, kinds: set, notas: dict | None = None) -> dict:
    """Confere as escolhas com a base e com os documentos enviados: diz o que falta antes de montar."""
    por = {p["codigo"]: p for p in pontos}
    escolhidas, avisos, cods_p, cods_t = [], [], [], []
    notas = notas or {}
    for q in perguntas:
        if q.get("tipo") == "texto":
            v = str(respostas.get(q["id"]) or "").strip()[:500]
            if not v:
                avisos.append(f"Responda: {q['texto']}")
            else:
                escolhidas.append({"etapa": q.get("etapa"), "pergunta": q["texto"], "resposta": v, "nota": str(notas.get(q["id"]) or "").strip()[:500]})
            continue
        o = next((x for x in q["opcoes"] if x["id"] == respostas.get(q["id"])), None)
        if not o:
            avisos.append(f"Responda: {q['texto']}")
            continue
        escolhidas.append({"etapa": q.get("etapa"), "pergunta": q["texto"], "resposta": o["texto"], "nota": str(notas.get(q["id"]) or "").strip()[:500]})
        cods_p += o["pontos"]
        cods_t += o["teses"]
        for c in o["pontos"]:
            doc = (por.get(c) or {}).get("documento_de_instrucao") or ""
            precisa = {k for w, k in DOC_PALAVRA if w in doc.lower()}
            if precisa and not precisa & kinds:
                avisos.append(f"Para sustentar “{o['texto']}”, envie: {re.sub(r'D-[0-9]+[ ]*', '', doc).strip(' ,;')}.")
    return {"escolhas": escolhidas, "avisos": list(dict.fromkeys(avisos)), "pontos": list(dict.fromkeys(cods_p)), "teses": list(dict.fromkeys(cods_t)),
            "completo": len(escolhidas) == len(perguntas)}
