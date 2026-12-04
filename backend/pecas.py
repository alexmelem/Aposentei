"""Peças guiadas por IA: recurso administrativo, peça judicial e pedido de revisão, montados a partir dos documentos
e da conferência do caso (Motor). A IA só redige com os fatos entregues; o que falta vira [A PREENCHER] e pendência."""
import json
import re

TIPOS = {
    "recurso": {"nome": "Recurso ordinário à Junta de Recursos do CRPS",
                "secoes": ["Endereçamento e qualificação", "Síntese do pedido negado", "Dos fatos", "Do direito", "Das provas", "Dos pedidos", "Fecho"]},
    "recurso_guiado": {"nome": "Recurso guiado ao INSS (assessoramento)",
                       "secoes": ["Seus dados", "O que você pediu e o que o INSS respondeu", "Por que você não concorda", "Documentos que comprovam", "O que você pede"]},
    "peca_judicial": {"nome": "Petição inicial previdenciária (Juizado Especial Federal)",
                      "secoes": ["Endereçamento", "Qualificação das partes", "Dos fatos", "Do prévio requerimento administrativo", "Do direito",
                                 "Das provas", "Da tutela de urgência (se cabível)", "Dos pedidos", "Do valor da causa", "Fecho"]},
    "peticao_revisao": {"nome": "Pedido de revisão do benefício",
                        "secoes": ["Endereçamento e qualificação", "Do benefício concedido", "Dos pontos a revisar", "Do direito", "Das provas", "Dos pedidos", "Fecho"]},
}
SLUG_TIPO = {"recurso-negativa": "recurso_guiado", "recurso-indeferimento": "recurso", "peca-judicial-recurso": "peca_judicial", "acao-justica": "peca_judicial",
             "peticao-revisao": "peticao_revisao", "analise-revisao": "peticao_revisao", "revisao-beneficio": "peticao_revisao"}
AVISO = ("Minuta montada a partir dos documentos e da conferência do caso. Confira cada fato e cada trecho citado antes de protocolar. "
         "Peça judicial deve ser revisada e assinada por advogado.")
AVISO_GUIADO = ("Assessoramento guiado, não é peça jurídica: a IA sugere e você decide o texto final. Confira cada fato antes de enviar "
                "o recurso pelo Meu INSS (Recurso > Novo recurso).")
SYSTEM_GUIADO = ("Você ajuda o próprio segurado a escrever o recurso administrativo dele ao INSS, em primeira pessoa e linguagem simples. "
                 "Use SOMENTE os fatos entregues; nunca invente data, número, documento ou norma; onde faltar dado, escreva [A PREENCHER: o que falta]; "
                 "cite a origem do fato documental entre parênteses (página N do DOCUMENTO); não prometa resultado. Siga a orientação do segurado quando "
                 "houver, desde que não contrarie os fatos nem a lógica do recurso (pedido negado, motivo, discordância, prova, pedido). Responda SOMENTE JSON: "
                 '{"titulo": "", "secoes": [{"titulo": "", "paragrafos": [""]}], "pendencias": [""]}')
SYSTEM = ("Você redige peças previdenciárias brasileiras em português claro e formal. Regras fixas: use SOMENTE os fatos, datas, números e trechos "
          "entregues; nunca invente número de benefício, data, valor, nome, CPF, jurisprudência ou artigo que você não tenha certeza de existir; "
          "cite a origem de cada fato documental entre parênteses no formato (página N do DOCUMENTO); onde faltar um dado, escreva [A PREENCHER: o que falta]; "
          "não prometa resultado nem chance de êxito. Responda SOMENTE JSON: "
          '{"titulo": "", "secoes": [{"titulo": "", "paragrafos": [""]}], "pendencias": [""]}')


def fatos_do_caso(saida: dict | None, entrada: dict | None, titular: dict, tempo: dict | None, documentos: list, relato: str) -> str:
    """Pacote de fatos entregue à IA: só o que foi lido e conferido, com a âncora de cada ponto."""
    linhas = [f"Titular: {titular.get('nome') or '[A PREENCHER: nome]'}; CPF: {titular.get('cpf') or '[A PREENCHER: CPF]'}; "
              f"nascimento: {titular.get('nascimento') or '[A PREENCHER]'}; sexo: {titular.get('sexo') or '[A PREENCHER]'}"]
    k = (entrada or {}).get("concessao") or {}
    if k:
        linhas.append(f"Benefício: espécie {k.get('especie') or '[A PREENCHER]'}; DER {k.get('der') or '-'}; DIB {k.get('dib') or '-'}; "
                      f"renda mensal inicial em centavos {k.get('rmi_centavos') if k.get('rmi_centavos') is not None else '-'}")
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
        linhas.append("Relato do titular ou do profissional (não é documento): " + relato.strip()[:3000])
    return "\n".join(linhas)


def prompt(tipo: str, fatos: str) -> str:
    t = TIPOS[tipo]
    return (f"Monte a minuta: {t['nome']}. Use estas seções, nesta ordem: {', '.join(t['secoes'])}. "
            "No 'Do direito', fundamente nas regras que os fatos indicam, de forma objetiva. Em 'pendencias', liste cada [A PREENCHER] e cada documento "
            f"que ainda falta.\n\nFATOS DO CASO:\n{fatos}")


def ler(raw: str, tipo: str) -> dict:
    m = re.search(r"\{.*\}", raw or "", re.S)
    try:
        d = json.loads(m.group(0)) if m else {}
    except Exception:
        d = {}
    secoes = [{"titulo": str(s.get("titulo") or "")[:160], "paragrafos": [str(p)[:4000] for p in (s.get("paragrafos") or []) if str(p).strip()][:30]}
              for s in d.get("secoes") or [] if isinstance(s, dict)]
    if not secoes:
        raise ValueError("resposta_invalida")
    texto = "\n".join([s["titulo"] for s in secoes] + [p for s in secoes for p in s["paragrafos"]])  # texto puro: json.dumps escapava aspas (\") nas pendências
    pend = [str(p)[:300] for p in d.get("pendencias") or []][:40]
    for x in re.findall(r"\[A PREENCHER:?([^\]]*)\]", texto):  # toda lacuna do texto entra nas pendências
        x = x.strip() or "dado faltante"
        if not any(x in p for p in pend):
            pend.append(x)
    return {"titulo": str(d.get("titulo") or TIPOS[tipo]["nome"])[:200], "secoes": secoes, "pendencias": pend, "aviso": AVISO_GUIADO if tipo == "recurso_guiado" else AVISO}


def prompt_secao(tipo: str, fatos: str, secao: dict, orientacao: str) -> str:
    """Sugestão para UMA seção, seguindo a orientação de quem controla a peça."""
    return (f"Reescreva só a seção '{secao['titulo']}' de: {TIPOS[tipo]['nome']}. Texto atual: {' '.join(secao['paragrafos'])[:4000]}\n"
            f"Orientação: {orientacao.strip()[:1000] or 'melhore a clareza mantendo os fatos'}\nResponda SOMENTE JSON: "
            '{"secoes": [{"titulo": "", "paragrafos": [""]}], "pendencias": []}' + f"\n\nFATOS DO CASO:\n{fatos}")


def paragrafos(p: dict) -> list:
    out = []
    for s in p["secoes"]:
        out.append(s["titulo"].upper())
        out.extend(s["paragrafos"])
        out.append("")
    if p.get("pendencias"):
        out.append("PENDÊNCIAS ANTES DE PROTOCOLAR")
        out.extend(f"• {x}" for x in p["pendencias"])
        out.append("")
    out.append(p["aviso"])
    return out
