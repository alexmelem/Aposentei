"""Critérios fixos de informação e análise por documento e por pedido. Depois da leitura, a IA responde TODOS os critérios
e diz se cada resposta é favorável ou não ao segurado; o que faltar vira "não verificado" (nunca some do relatório)."""

# (id, critério, exigência legal que o fundamenta)
POR_DOC = {
    "cnis": [
        ("cnis_vinculos", "Todos os vínculos têm data de início e de saída registradas?", "Lei 8.213/91, art. 29-A; Decreto 3.048/99, art. 19; IN PRES/INSS 128/2022, arts. 9º a 12"),
        ("cnis_remuneracoes", "Há remuneração em todas as competências de cada vínculo?", "Lei 8.213/91, art. 29-A, § 2º; Decreto 3.048/99, art. 19, § 1º; IN 128/2022, art. 12"),
        ("cnis_indicadores", "Existem indicadores de pendência (PEXT, PREC-MENOR-MIN, AEXT-VI, IREM-INDPEND, PVIN)?", "IN PRES/INSS 128/2022, arts. 10 e 11; Portaria DIRBEN/INSS 990/2022"),
        ("cnis_abaixo_minimo", "Há contribuições abaixo do salário mínimo que precisam de complementação ou agrupamento?", "EC 103/2019, art. 29; Decreto 3.048/99, art. 19-E"),
        ("cnis_tempo_ec103", "Qual o tempo de contribuição até 13/11/2019 (direito adquirido e regras de transição)?", "EC 103/2019, arts. 3º, 15 a 21"),
        ("cnis_carencia", "A carência mínima de 180 contribuições está cumprida?", "Lei 8.213/91, arts. 24, 25, II, e 142"),
    ],
    "ctps": [
        ("ctps_vinculos_fora", "Há vínculos anotados na carteira que não constam no CNIS?", "Lei 8.213/91, art. 55, § 3º; Decreto 3.048/99, art. 19-B; Súmula 75/TNU"),
        ("ctps_datas", "As datas de admissão e saída da carteira conferem com o CNIS?", "Decreto 3.048/99, art. 19, § 2º; IN 128/2022, art. 19"),
        ("ctps_funcao", "A função anotada permite enquadramento por categoria profissional até 28/04/1995?", "Decretos 53.831/64 e 83.080/79; Lei 9.032/95; IN 128/2022, art. 269"),
        ("ctps_anotacoes", "Há anotações (alteração salarial, férias, afastamentos) que comprovem o vínculo?", "Decreto 3.048/99, art. 62, § 2º; IN 128/2022, art. 19"),
    ],
    "ppp": [
        ("ppp_formal", "O PPP está assinado pelo representante da empresa e tem responsável técnico pelos registros ambientais em todo o período?", "Lei 8.213/91, art. 58, §§ 1º e 4º; Decreto 3.048/99, art. 68, §§ 3º e 8º; IN 128/2022, art. 281"),
        ("ppp_agente", "O agente nocivo está identificado, com intensidade ou concentração?", "Decreto 3.048/99, art. 68 e Anexo IV; IN 128/2022, art. 278"),
        ("ppp_limite", "A exposição supera o limite de tolerância (NR-15) ou o agente é qualitativo/cancerígeno (LINACH)?", "Decreto 3.048/99, art. 68, §§ 4º e 11; NR-15; Portaria Interministerial 9/2014 (LINACH)"),
        ("ppp_tecnica", "A técnica de medição está informada (NHO da Fundacentro ou NR-15)?", "Decreto 3.048/99, art. 68, § 12; Tema 174/TNU"),
        ("ppp_epi", "O EPI eficaz afasta o tempo especial no caso (não afasta para ruído nem para cancerígenos)?", "Lei 8.213/91, art. 58, § 2º; STF ARE 664.335 (Tema 555); Tema 213/TNU"),
        ("ppp_habitual", "A profissiografia mostra exposição habitual e permanente, não ocasional nem intermitente?", "Lei 8.213/91, art. 57, § 3º; Decreto 3.048/99, art. 65"),
        ("ppp_gfip", "O código GFIP/eSocial indica exposição a agente nocivo?", "Lei 8.212/91, art. 22, II; Lei 8.213/91, art. 57, § 6º"),
    ],
    "ltcat": [
        ("ltcat_periodo", "O LTCAT cobre o período trabalhado?", "Lei 8.213/91, art. 58, § 1º; IN 128/2022, art. 276"),
        ("ltcat_confirma", "O LTCAT confirma ou supera o que está no PPP (agente, intensidade, setor)?", "Lei 8.213/91, art. 58, §§ 1º e 3º; Decreto 3.048/99, art. 68, § 3º"),
        ("ltcat_diverge", "Há divergência entre o LTCAT e o PPP que favoreça o segurado?", "Lei 8.213/91, art. 58, § 3º; IN 128/2022, art. 281"),
        ("ltcat_responsavel", "O LTCAT é assinado por engenheiro de segurança ou médico do trabalho?", "Lei 8.213/91, art. 58, § 1º; Decreto 3.048/99, art. 68, § 3º"),
        ("ltcat_limite", "O agente medido no LTCAT supera o limite de tolerância, com técnica correta (NR-15, NHO)?", "Decreto 3.048/99, art. 68, §§ 4º e 12; NR-15; NHO-01 e NHO-06"),
        ("ltcat_epi", "O LTCAT declara EPI/EPC eficaz que possa afastar o tempo especial (não afasta ruído nem cancerígenos)?", "Lei 8.213/91, art. 58, § 2º; STF ARE 664.335 (Tema 555)"),
        ("ltcat_contemporaneo", "O LTCAT é da época do trabalho ou, se posterior, mantém as mesmas condições?", "Súmula 68/TNU; IN 128/2022, art. 276"),
        ("ltcat_efeito", "No conjunto, o LTCAT é favorável ou prejudicial ao tempo especial? Por quê?", "Lei 8.213/91, art. 58; Decreto 3.048/99, art. 68; IN 128/2022, arts. 276 a 281"),
    ],
}

POR_PEDIDO = {
    "tempo_especial": [
        ("te_periodos", "Quais períodos cumprem os requisitos legais do tempo especial?", "Lei 8.213/91, arts. 57 e 58; Decreto 3.048/99, arts. 64 a 70"),
        ("te_conversao", "Há tempo especial convertível em comum até 13/11/2019?", "EC 103/2019, art. 25, § 2º; Decreto 3.048/99, art. 70; Tema 422/STJ"),
        ("te_aposentadoria", "O segurado já cumpre a aposentadoria especial ou a regra de transição?", "EC 103/2019, arts. 19, § 1º, e 21; Lei 8.213/91, art. 57"),
        ("te_prova", "Faltam provas legais (PPP, LTCAT, laudo) para algum período?", "Lei 8.213/91, art. 58, § 1º; IN 128/2022, arts. 274 a 281"),
    ],
    "conferencia": [
        ("cf_beneficio", "Qual o benefício mais vantajoso com os documentos (direito ao melhor benefício)?", "Lei 8.213/91, art. 122; STF RE 630.501 (Tema 334); IN 128/2022, art. 577"),
        ("cf_requisitos", "Os requisitos de idade, tempo e carência estão cumpridos?", "EC 103/2019, arts. 15 a 20; Lei 8.213/91, arts. 25 e 48"),
        ("cf_acerto", "Há acertos no CNIS que aumentam o tempo ou a média?", "Lei 8.213/91, art. 29-A, § 2º; IN 128/2022, art. 19"),
    ],
}


def lista(kinds, pedido: str) -> list:
    """Critérios do pedido: os dos documentos enviados mais os do próprio pedido, na ordem."""
    tem = set(kinds) | ({"ltcat"} if "tempo_especial" in pedido.split("+") else set())  # tempo especial: o LTCAT sempre tem critério (não enviado = não verificado)
    out = [c for k in ("cnis", "ctps", "ppp", "ltcat") if k in tem for c in POR_DOC[k]]
    return out + [c for p in pedido.split("+") for c in POR_PEDIDO.get(p, [])]


def prompt(crits: list) -> str:
    return (" Responda TODOS os critérios abaixo, sem pular nenhum, no campo 'criterios' do mesmo JSON: "
            '[{"id":"...","resposta":"resposta objetiva com o dado do documento","favoravel":true|false,"base_legal":"..."}]. '
            "Cada critério é uma exigência legal: responda se ela está atendida no documento e cite a norma em 'base_legal'. 'favoravel' diz se a resposta é a favor do segurado. Se o documento não permitir responder, diga isso em 'resposta' e use favoravel=null.\nCritérios:\n"
            + "\n".join(f"{i}: {t} (exigência legal: {b})" for i, t, b in crits))


def _fav(v):
    if isinstance(v, bool) or v is None:
        return v
    t = str(v).strip().lower()
    return True if t in ("true", "sim", "1", "favoravel", "favorável") else False if t in ("false", "nao", "não", "0", "desfavoravel", "desfavorável") else None


def normalizar(crits: list, resp) -> list:
    por = {str(x.get("id")): x for x in resp or [] if isinstance(x, dict)}
    out = []
    for i, t, b in crits:
        x = por.get(i) or {}
        r = str(x.get("resposta") or "").strip()[:1200]
        out.append({"id": i, "criterio": t, "resposta": r or "Não verificado: o documento enviado não permitiu responder.",
                    "favoravel": _fav(x.get("favoravel")) if r else None, "base_legal": str(x.get("base_legal") or "").strip()[:300] or b})
    return out
