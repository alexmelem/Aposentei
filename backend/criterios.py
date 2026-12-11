"""Critérios fixos de informação e análise por documento e por pedido. Depois da leitura, a IA responde TODOS os critérios
e diz se cada resposta é favorável ou não ao segurado; o que faltar vira "não verificado" (nunca some do relatório)."""

POR_DOC = {
    "cnis": [
        ("cnis_vinculos", "Todos os vínculos têm data de início e de saída?"),
        ("cnis_remuneracoes", "Há remuneração em todas as competências de cada vínculo?"),
        ("cnis_indicadores", "Existem indicadores de pendência (PEXT, PREC-MENOR-MIN, AEXT-VI, IREM-INDPEND, PVIN)?"),
        ("cnis_abaixo_minimo", "Há contribuições abaixo do salário mínimo que precisam de complementação?"),
        ("cnis_tempo_ec103", "Qual o tempo de contribuição até 13/11/2019 (direito adquirido e regras de transição)?"),
        ("cnis_carencia", "A carência mínima de 180 contribuições está cumprida?"),
    ],
    "ctps": [
        ("ctps_vinculos_fora", "Há vínculos na carteira que não constam no CNIS?"),
        ("ctps_datas", "As datas de admissão e saída conferem com o CNIS?"),
        ("ctps_funcao", "A função anotada permite enquadramento por categoria profissional até 28/04/1995?"),
        ("ctps_anotacoes", "Há anotações de alteração salarial, férias ou afastamentos que comprovem o vínculo?"),
    ],
    "ppp": [
        ("ppp_formal", "O PPP está assinado e tem responsável técnico (registros ambientais) para todo o período?"),
        ("ppp_agente", "O agente nocivo está identificado com intensidade ou concentração?"),
        ("ppp_limite", "A exposição está acima do limite de tolerância (NR-15) ou o agente é qualitativo/cancerígeno?"),
        ("ppp_tecnica", "A técnica de medição está informada (NHO/Fundacentro ou NR-15)?"),
        ("ppp_epi", "O EPI eficaz afasta o tempo especial no caso (não afasta para ruído nem cancerígenos)?"),
        ("ppp_habitual", "A profissiografia mostra exposição habitual e permanente?"),
        ("ppp_gfip", "O código GFIP/eSocial indica exposição?"),
    ],
    "ltcat": [
        ("ltcat_periodo", "O LTCAT cobre o período trabalhado?"),
        ("ltcat_confirma", "O LTCAT confirma ou supera o que está no PPP (agente, intensidade, setor)?"),
        ("ltcat_diverge", "Há divergência entre o LTCAT e o PPP que favoreça o segurado?"),
    ],
}

POR_PEDIDO = {
    "tempo_especial": [
        ("te_periodos", "Quais períodos podem ser reconhecidos como especiais?"),
        ("te_conversao", "Há tempo especial convertível em comum até 13/11/2019?"),
        ("te_aposentadoria", "O segurado já cumpre a aposentadoria especial ou alguma regra de transição (art. 21 EC 103/2019)?"),
        ("te_prova", "Faltam provas (PPP, LTCAT, laudo de colega) para algum período?"),
    ],
    "conferencia": [
        ("cf_beneficio", "Qual o benefício mais vantajoso com os documentos?"),
        ("cf_requisitos", "Os requisitos de idade, tempo e carência estão cumpridos?"),
        ("cf_acerto", "Há acertos no CNIS que aumentam o tempo ou a média?"),
    ],
}


def lista(kinds, pedido: str) -> list:
    """Critérios do pedido: os dos documentos enviados mais os do próprio pedido, na ordem."""
    out = [c for k in ("cnis", "ctps", "ppp", "ltcat") if k in kinds for c in POR_DOC[k]]
    return out + [c for p in pedido.split("+") for c in POR_PEDIDO.get(p, [])]


def prompt(crits: list) -> str:
    return (" Responda TODOS os critérios abaixo, sem pular nenhum, no campo 'criterios' do mesmo JSON: "
            '[{"id":"...","resposta":"resposta objetiva com o dado do documento","favoravel":true|false,"base_legal":"..."}]. '
            "'favoravel' diz se a resposta é a favor do segurado. Se o documento não permitir responder, diga isso em 'resposta' e use favoravel=null.\nCritérios:\n"
            + "\n".join(f"{i}: {t}" for i, t in crits))


def _fav(v):
    if isinstance(v, bool) or v is None:
        return v
    t = str(v).strip().lower()
    return True if t in ("true", "sim", "1", "favoravel", "favorável") else False if t in ("false", "nao", "não", "0", "desfavoravel", "desfavorável") else None


def normalizar(crits: list, resp) -> list:
    por = {str(x.get("id")): x for x in resp or [] if isinstance(x, dict)}
    out = []
    for i, t in crits:
        x = por.get(i) or {}
        r = str(x.get("resposta") or "").strip()[:1200]
        out.append({"id": i, "criterio": t, "resposta": r or "Não verificado: o documento enviado não permitiu responder.",
                    "favoravel": _fav(x.get("favoravel")) if r else None, "base_legal": str(x.get("base_legal") or "").strip()[:300]})
    return out
