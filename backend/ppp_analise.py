"""Análise técnica do PPP para tempo especial: GFIP, EPI (eficácia, CA e tipo adequado ao agente), responsável pelos
registros ambientais e assinatura, períodos e descrição das atividades, correlacionados aos precedentes sobre tempo
especial (STF, STJ, TNU e CRPS). Regras determinísticas sobre os dados que a IA extrai do PPP."""
import re
import unicodedata
from datetime import date

# Precedentes sobre tempo especial. 'conferido': False = aguarda a curadoria confirmar número e texto; só vai ao
# rascunho da equipe, marcado, e nunca ao texto liberado ao cliente sem a revisão.
PRECEDENTES = [
    {"id": "STF-555", "nome": "STF, Tema 555 (ARE 664.335)", "assunto": "epi", "conferido": True,
     "texto": "O EPI realmente eficaz afasta a atividade especial, salvo no ruído: para ruído acima do limite, a declaração de EPI eficaz no PPP não descaracteriza o tempo especial. Havendo dúvida sobre a eficácia, reconhece-se o tempo especial."},
    {"id": "STF-709", "nome": "STF, Tema 709", "assunto": "aposentadoria", "conferido": True,
     "texto": "Quem recebe aposentadoria especial não pode continuar ou voltar a trabalhar exposto ao agente nocivo."},
    {"id": "STJ-694", "nome": "STJ, Tema 694 (REsp 1.398.260)", "assunto": "ruido", "conferido": True,
     "texto": "Ruído: limite de 90 dB(A) de 06/03/1997 a 18/11/2003; o limite de 85 dB(A) do Decreto 4.882/2003 não retroage."},
    {"id": "STJ-1083", "nome": "STJ, Tema 1083", "assunto": "ruido", "conferido": True,
     "texto": "Ruído variável: vale o Nível de Exposição Normalizado (NEN); sem ele, o nível de pico, desde que comprovada a habitualidade e permanência."},
    {"id": "STJ-534", "nome": "STJ, Tema 534 (REsp 1.306.113)", "assunto": "eletricidade", "conferido": True,
     "texto": "A exposição a eletricidade acima de 250 volts pode ser especial também depois de 05/03/1997, pois a lista de agentes é exemplificativa."},
    {"id": "STJ-1090", "nome": "STJ, Tema 1090", "assunto": "epi", "conferido": True,
     "texto": "A informação de EPI eficaz no PPP descaracteriza, em princípio, o tempo especial; cabe ao segurado provar a ineficácia (inadequação ao risco, CA irregular, falta de troca, manutenção ou treinamento). Havendo divergência ou dúvida sobre a real eficácia, a conclusão favorece o segurado."},
    {"id": "TNU-174", "nome": "TNU, Tema 174", "assunto": "ruido", "conferido": True,
     "texto": "A partir de 19/11/2003, o ruído deve ser medido pela metodologia da NHO-01 (Fundacentro) ou da NR-15, informada no PPP; se o PPP não indicar a técnica, cabe exigir o laudo (LTCAT)."},
    {"id": "TNU-208", "nome": "TNU, Tema 208", "assunto": "responsavel", "conferido": True,
     "texto": "O PPP precisa indicar o responsável técnico pelos registros ambientais para todo o período; sem isso, a prova se completa com o laudo técnico (LTCAT) ou a declaração de que as condições não mudaram."},
    {"id": "TNU-S68", "nome": "TNU, Súmula 68", "assunto": "responsavel", "conferido": True,
     "texto": "O laudo pericial não contemporâneo ao período trabalhado serve para comprovar a atividade especial."},
    {"id": "TNU-213", "nome": "TNU, Tema 213 (PEDILEF 0004439-44.2010.4.03.6318/SP)", "assunto": "epi_nao_ruido", "conferido": True,
     "texto": "A informação de EPI eficaz no PPP pode ser contestada pelo segurado, com impugnação específica: EPI inadequado ao risco, certificado (CA) inexistente ou irregular, falta de manutenção, troca ou higienização, falta de orientação e treinamento, ou outro motivo de ineficácia. Havendo divergência real ou dúvida razoável sobre a eficácia, o período deve ser reconhecido como especial."},
    {"id": "TNU-211", "nome": "TNU, Tema 211 (PEDILEF 0501219-30.2017.4.05.8500/SE)", "assunto": "biologico", "conferido": True,
     "texto": "Para agentes biológicos, basta a probabilidade da exposição ocupacional, avaliada pela profissiografia: a exposição deve ser indissociável da produção do bem ou da prestação do serviço, sem exigência de tempo mínimo de exposição durante a jornada (Lei 8.213/1991, art. 57, § 3º)."},
    {"id": "TNU-383", "nome": "TNU, Tema 383 (PEDILEF 1004356-32.2019.4.01.3802/MG)", "assunto": "saude", "conferido": True,
     "texto": "O EPI eficaz no PPP não afasta o tempo especial de profissionais de saúde (médicos, enfermeiros, técnicos e auxiliares de enfermagem, fisioterapeutas e farmacêuticos) que, em hospital, realizam ou auxiliam procedimentos geradores de aerossol (intubação, ventilação não invasiva, aspiração, reanimação, traqueostomia, broncoscopia), atendem urgência e emergência em setores críticos (CTI/UTI, pronto-socorro, centro cirúrgico) ou atuam em alas de doenças infectocontagiosas. Fora dessas hipóteses, o EPI eficaz só é afastado com impugnação específica (Tema 213 da TNU e Tema 1090 do STJ)."},
    {"id": "TNU-317", "nome": "TNU, Tema 317 (PEDILEF 5000648-28.2020.4.02.5002/ES)", "assunto": "ruido_tecnica", "conferido": True,
     "texto": "A simples menção a dose, dosímetro ou dosimetria no PPP não basta para provar que a medição do ruído seguiu a NHO-01 da Fundacentro ou a NR-15 (Tema 174 da TNU): o PPP precisa mencionar expressamente essas normas. Vale para períodos a partir de 19/11/2003."},
    {"id": "CRPS-12", "nome": "CRPS, Enunciado 12", "assunto": "epi", "conferido": True,
     "texto": "O fornecimento de EPI, por si só, não descaracteriza a atividade especial: só afasta o direito o EPI realmente capaz de neutralizar a nocividade. EPC ou EPI não eliminam a exposição a agentes reconhecidamente cancerígenos nem a ruído acima do limite, ainda que eficazes, e a eficácia do EPI não impede o reconhecimento de períodos trabalhados antes de 03/12/1998 (MP 1.729/98, convertida na Lei 9.732/98)."},
]

# EPI esperado para cada tipo de agente (NR-6, Anexo I): palavras do campo EQUIPAMENTO do CA
EPI_DO_AGENTE = {
    "ruido": ("protetor auditivo", ("auditiv", "auricular", "abafador", "concha", "plug", "insercao")),
    "quimico": ("respirador, luvas ou vestimenta química", ("respirador", "mascara", "filtro", "luva", "vestimenta", "avental", "oculos", "protecao respiratoria")),
    "poeira": ("respirador (máscara com filtro)", ("respirador", "mascara", "filtro", "protecao respiratoria", "pff")),
    "biologico": ("luvas, máscara e vestimenta", ("luva", "mascara", "respirador", "avental", "vestimenta", "oculos")),
    "calor": ("vestimenta de proteção térmica", ("vestimenta", "luva", "avental", "capuz", "manga", "termic")),
    "frio": ("vestimenta para frio", ("vestimenta", "japona", "luva", "frio", "termic")),
    "eletricidade": ("luvas isolantes e vestimenta antichama", ("luva", "isolant", "vestimenta", "eletric", "capacete", "antichama")),
    "vibracao": ("luvas antivibração", ("luva", "vibra")),
    "radiacao": ("vestimenta e protetor contra radiação", ("radia", "vestimenta", "avental", "oculos", "protetor facial")),
}
# Código de ocorrência GFIP (campo 13.7 do PPP): 00/01 sem exposição; 02/03/04 exposição para 15/20/25 anos;
# 05 a 08 o mesmo para quem tem mais de um vínculo.
GFIP_ESPECIAL = {"02": 15, "03": 20, "04": 25, "06": 15, "07": 20, "08": 25}


def _n(t) -> str:
    return unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode().lower()


def _d(v):
    m = re.fullmatch(r"(\d{2})/(\d{2})/(\d{4})", str(v or "").strip())
    try:
        return date(int(m[3]), int(m[2]), int(m[1])) if m else None
    except ValueError:
        return None


def tipo_agente(nome: str) -> str | None:
    n = _n(nome)
    for k, chaves in (("ruido", ("ruido",)), ("eletricidade", ("eletric", "tensao", "volt")), ("calor", ("calor", "ibutg", "temperatura")),
                      ("frio", ("frio",)), ("vibracao", ("vibra",)), ("radiacao", ("radia",)),
                      ("biologico", ("biolog", "microorgan", "virus", "bacteri", "fung", "esgoto", "lixo", "hospital")),
                      ("poeira", ("poeira", "silica", "asbesto", "amianto", "particulad", "fumo")),
                      ("quimico", ("quimic", "benzeno", "tolueno", "xileno", "hidrocarbon", "oleo", "graxa", "solvente", "acido", "chumbo", "mercurio", "manganes", "fenol", "cromo", "agrotox"))):
        if any(c in n for c in chaves):
            return k
    return None


def _db(v) -> float | None:
    m = re.search(r"(\d{2,3}(?:[.,]\d+)?)", str(v or ""))
    return float(m.group(1).replace(",", ".")) if m else None


_PROF_SAUDE = ("medic", "enferm", "tecnico de enfermagem", "auxiliar de enfermagem", "fisioterap", "farmac")
_LOCAL_SAUDE = ("hospital", "uti", "cti", "pronto", "emergencia", "urgencia", "centro cirurg", "enfermaria", "isolamento")
_CRITICO = ("intubac", "aerossol", "ventilacao", "aspirac", "reanimac", "traqueost", "broncosc", "uti", "cti", "pronto", "emergencia", "urgencia",
            "centro cirurg", "infectocontagi", "isolamento", "covid", "tuberculose")


def _txt_periodo(p: dict) -> str:
    return _n(" ".join(str(p.get(k) or "") for k in ("funcao", "setor", "descricao_atividades", "cbo")))


def _tem(t: str, chaves: tuple) -> bool:
    # sigla curta (uti, cti) só como palavra inteira: "utilização" não é UTI
    return any(re.search(r"\b" + k + (r"\b" if len(k) <= 3 else ""), t) for k in chaves)


_NAO_SAUDE = ("limpeza", "higieniz", "servente", "zelador", "recepcion", "almoxarif", "administrativ", "copeir", "vigilan", "porteir",
              "motorista", "cozinh", "lavander", "manutenc", "faturament", "secretari")


def _saude_hospital(p: dict) -> bool:
    """TNU, Tema 383: profissional de saúde (pela função ou CBO) em ambiente hospitalar; limpeza e apoio ficam de fora."""
    fun = _n(" ".join(str(p.get(k) or "") for k in ("funcao", "cbo")))
    return _tem(fun, _PROF_SAUDE) and not _tem(fun, _NAO_SAUDE) and _tem(_txt_periodo(p), _LOCAL_SAUDE)


def _saude_critica(p: dict) -> bool:
    """Hipóteses do item I do Tema 383: aerossol, setor crítico ou ala de doença infectocontagiosa."""
    return _tem(_txt_periodo(p), _CRITICO)


def analisar(ppp: dict, cas: dict, hoje: date) -> dict:
    """ppp: dados extraídos (ver PROMPT_EXTRACAO); cas: {numero_ca: registro CAEPI}. Devolve os achados por período e os precedentes ligados."""
    import caepi as _ca
    achados, assuntos, periodos = [], set(), []
    resp = [{**r, "ini": _d(r.get("inicio")), "fim": _d(r.get("fim")) or hoje} for r in ppp.get("responsaveis_registros") or [] if isinstance(r, dict)]
    for p in ppp.get("periodos") or []:
        if not isinstance(p, dict):
            continue
        ini, fim = _d(p.get("inicio")), _d(p.get("fim")) or hoje
        rot = f"{p.get('inicio') or '?'} a {p.get('fim') or 'hoje'} ({p.get('funcao') or 'função não informada'})"
        itens = []
        desc = str(p.get("descricao_atividades") or "").strip()
        if len(desc) < 30:
            itens.append(("alerta", "A descrição das atividades está ausente ou genérica: sem ela não dá para confirmar exposição habitual e permanente. Peça à empresa a descrição detalhada."))
        cob = [r for r in resp if r["ini"] and ini and r["ini"] <= fim and r["fim"] >= ini]
        if not cob:
            itens.append(("alerta", "Não há responsável pelos registros ambientais neste período. Peça o PPP retificado ou o LTCAT da época."))
            assuntos.add("responsavel")
        elif ini and not any(r["ini"] <= ini for r in cob):
            itens.append(("alerta", "O responsável pelos registros ambientais só começa depois do início deste período: a parte anterior fica sem responsável técnico."))
            assuntos.add("responsavel")
        gfip = re.sub(r"\D", "", str(p.get("gfip") or ""))[:2]
        especial_agente = False
        for a in p.get("agentes") or []:
            if not isinstance(a, dict):
                continue
            tp = tipo_agente(a.get("agente"))
            nome = a.get("agente") or "agente"
            if tp == "ruido":
                assuntos.add("ruido")
            if tp == "ruido" and not ini:
                itens.append(("alerta", "Ruído em período sem data de início: confira as datas do PPP."))
            elif tp == "ruido":
                v = _db(a.get("intensidade"))
                if v is None:
                    itens.append(("alerta", f"Ruído sem o valor medido em dB(A)."))
                else:  # o período pode atravessar mais de um limite: confere cada trecho
                    for a0, a1, lm in ((date(1900, 1, 1), date(1997, 3, 5), 80.0), (date(1997, 3, 6), date(2003, 11, 18), 90.0), (date(2003, 11, 19), date(2999, 1, 1), 85.0)):
                        i0, i1 = max(ini, a0), min(fim, a1)
                        if i0 > i1:
                            continue
                        tr = f"{i0.strftime('%d/%m/%Y')} a {i1.strftime('%d/%m/%Y')}"
                        if v > lm:
                            especial_agente = True
                            itens.append(("favoravel", f"Ruído de {v:g} dB(A) acima do limite de {lm:g} dB(A) de {tr}. EPI eficaz não afasta o ruído."))
                        else:
                            itens.append(("desfavoravel", f"Ruído de {v:g} dB(A) dentro do limite de {lm:g} dB(A) de {tr}."))
                tec = _n(a.get("tecnica"))
                norma = any(k in tec for k in ("nho", "nr-15", "nr 15", "nr15"))
                if fim and fim >= date(2003, 11, 19) and not norma and any(k in tec for k in ("dose", "dosimetr", "nen")):
                    assuntos.add("ruido_tecnica")  # TNU, Tema 317: dose/dosimetria sem a norma expressa não basta
                    itens.append(("alerta", "A partir de 19/11/2003 o PPP cita só dose ou dosimetria, sem dizer que a medição seguiu a NHO-01 ou a NR-15. Isso não basta: peça o PPP corrigido ou o LTCAT com a norma usada."))
                elif fim and fim >= date(2003, 11, 19) and not norma:
                    itens.append(("alerta", "A partir de 19/11/2003 o PPP deve informar a técnica de medição pela NHO-01 ou pela NR-15. Sem ela, peça o LTCAT."))
            elif tp:
                especial_agente = especial_agente or tp in ("quimico", "poeira", "biologico", "eletricidade", "radiacao")
                if tp == "eletricidade":
                    assuntos.add("eletricidade")
                if tp == "biologico":
                    assuntos.add("biologico")
                    if _saude_hospital(p):
                        assuntos.add("saude")
                        if _n(a.get("epi_eficaz")).startswith("s"):
                            itens.append(("favoravel" if _saude_critica(p) else "alerta",
                                          f"{nome}: profissional de saúde em hospital. " + ("A função envolve procedimento com aerossol, setor crítico ou ala de doença infectocontagiosa: "
                                          "o EPI eficaz do PPP não afasta o tempo especial." if _saude_critica(p) else
                                          "Fora de UTI, pronto-socorro, centro cirúrgico, ala de isolamento ou procedimento com aerossol, o EPI eficaz só é afastado contestando o equipamento (CA, troca, treinamento). "
                                          "Se a função envolve algum desses setores ou procedimentos, peça que o PPP descreva isso.")))
                itens.append(("info", f"{nome}: {a.get('intensidade') or 'sem intensidade'} ({'avaliação qualitativa' if not a.get('intensidade') or 'qualit' in _n(str(a.get('intensidade')) + str(a.get('tecnica'))) else 'quantitativa'})."))
            eficaz = _n(a.get("epi_eficaz"))
            if eficaz.startswith("s"):
                assuntos.add("epi")
                if tp != "ruido":
                    assuntos.add("epi_nao_ruido")  # TNU, Tema 213: não vale para ruído
                if tp != "ruido" and ini and fim <= date(1998, 12, 2):
                    itens.append(("favoravel", f"{nome}: período anterior a 03/12/1998, quando a eficácia do EPI não afasta o tempo especial."))
                elif tp != "ruido" and not (tp == "biologico" and _saude_hospital(p) and _saude_critica(p)):  # TNU, Tema 383, item I
                    itens.append(("alerta", f"{nome}: o PPP declara EPI eficaz. Isso pode afastar o tempo especial, mas a eficácia pode ser contestada (CA, troca, treinamento, fiscalização do uso)."))
            nums = [re.sub(r"\D", "", str(c)) for c in a.get("ca") or [] if re.sub(r"\D", "", str(c))]
            if eficaz.startswith("s") and not nums:
                itens.append(("favoravel", f"{nome}: EPI declarado eficaz sem o número do CA. Sem CA não há prova de que o EPI era certificado: ponto a favor de contestar a eficácia."))
            for c in nums:
                r = _ca.avaliar(cas.get(c), c, ini, fim)
                itens.append(("favoravel" if r["situacao"] != "valido" else "info", r["texto"]))
                if r["situacao"] != "nao_encontrado" and tp in EPI_DO_AGENTE:
                    esperado, chaves = EPI_DO_AGENTE[tp]
                    if not any(k in _n(r.get("equipamento")) for k in chaves):
                        itens.append(("favoravel", f"O CA {c} é de “{r.get('equipamento')}”, que não protege contra {nome}: o esperado seria {esperado}."))
                assuntos.add("epi")
        if gfip in ("", "00", "01", "05") and especial_agente:
            itens.append(("alerta", f"Código GFIP {gfip or 'em branco'} (sem exposição) com agente nocivo acima do limite: incoerência do PPP. A falta do código não impede o reconhecimento, mas o INSS costuma apontar; peça a retificação à empresa."))
        elif gfip in GFIP_ESPECIAL:
            itens.append(("favoravel", f"Código GFIP {gfip}: a empresa declarou exposição para aposentadoria com {GFIP_ESPECIAL[gfip]} anos e recolheu o adicional."))
        periodos.append({"periodo": rot, "itens": [{"tipo": t, "texto": x} for t, x in itens]})
    ass = ppp.get("assinatura") if isinstance(ppp.get("assinatura"), dict) else {}
    if not str(ass.get("representante") or "").strip():
        achados.append("O PPP não identifica o representante legal da empresa que assinou (nome e NIT/CPF). Peça o PPP assinado e carimbado.")
    for r in resp:
        cons = _n(r.get("conselho"))
        if not any(k in cons for k in ("crea", "crm", "cft", "confea")):
            achados.append(f"Responsável pelos registros ambientais {r.get('nome') or 'sem nome'} sem registro em conselho (CREA ou CRM): o PPP deve indicar engenheiro de segurança ou médico do trabalho.")
    prec = [x for x in PRECEDENTES if x["assunto"] in assuntos]
    return {"periodos": periodos, "gerais": achados, "precedentes": prec}


PROMPT_EXTRACAO = (
    "Você lê um PPP (Perfil Profissiográfico Previdenciário). Responda SOMENTE JSON, sem comentários, copiando o que está no documento:\n"
    '{"empresa":"","cnpj":"","emissao":"dd/mm/aaaa","assinatura":{"representante":"","nit_cpf":"","data":""},'
    '"responsaveis_registros":[{"nome":"","nit":"","conselho":"CREA/CRM e número","inicio":"dd/mm/aaaa","fim":"dd/mm/aaaa ou vazio"}],'
    '"periodos":[{"inicio":"dd/mm/aaaa","fim":"dd/mm/aaaa ou vazio","funcao":"","cbo":"","setor":"","gfip":"código de ocorrência GFIP do campo 13.7",'
    '"descricao_atividades":"texto do campo 14.4","agentes":[{"agente":"","intensidade":"valor e unidade","tecnica":"","epc_eficaz":"S|N|","epi_eficaz":"S|N|","ca":["número do CA"]}]}]}. '
    "Campo ausente ou ilegível fica vazio. Não invente.")


def texto(r: dict) -> str:
    """Bloco de texto para o rascunho do parecer (revisado pela equipe antes de liberar)."""
    lin = ["CONFERÊNCIA TÉCNICA AUTOMÁTICA (GFIP, EPI, CA, responsável técnico e descrição das atividades):"]
    for p in r["periodos"]:
        lin.append(f"• Período {p['periodo']}:")
        lin += [f"   - [{x['tipo']}] {x['texto']}" for x in p["itens"]] or ["   - sem observações"]
    lin += [f"• {x}" for x in r["gerais"]]
    if r["precedentes"]:
        lin.append("PRECEDENTES SOBRE TEMPO ESPECIAL LIGADOS AOS PONTOS ACIMA:")
        lin += [f"• {x['nome']}: {x['texto']}" + ("" if x["conferido"] else " [A CONFERIR PELA CURADORIA — não citar ao cliente antes]") for x in r["precedentes"]]
    return "\n".join(lin)


def carta(conf: dict, trabalhador: str, empresa: str, hoje: date) -> list:
    """Carta à empresa pedindo o PPP corrigido, com os pontos que a conferência encontrou (sem os favoráveis ao segurado)."""
    pontos = [x["texto"] for p in conf.get("periodos") or [] for x in p["itens"] if x["tipo"] == "alerta"] + list(conf.get("gerais") or [])
    # só pede o que, corrigido, favorece o segurado: o que já está a favor dele não é questionado
    vistos, lista = set(), []
    for t in pontos:
        if t not in vistos:
            vistos.add(t); lista.append(t)
    return ([f"À {empresa or 'empresa'}", "A/C Departamento Pessoal / Segurança do Trabalho", "",
             f"Eu, {trabalhador or '____________________'}, ex-empregado(a) / empregado(a) desta empresa, peço a emissão do Perfil Profissiográfico Previdenciário (PPP) "
             "corrigido, conforme a Lei nº 8.213/1991 (art. 58, § 4º), que obriga a empresa a elaborar e manter o PPP atualizado e a entregá-lo ao trabalhador.", "",
             "Na conferência do PPP recebido, encontrei omissões e inconsistências que deixam de registrar a exposição real do meu trabalho. "
             "Peço que sejam corrigidas ou completadas, com base no LTCAT e nas medições do período, os pontos abaixo:", ""]
            + [f"{i}. {t}" for i, t in enumerate(lista, 1)] +
            ["", "Peço também a cópia do LTCAT (ou PGR/PCMSO) que serviu de base ao PPP e as fichas de entrega de EPI com o número do CA de cada equipamento.", "",
             "Peço a entrega em até 30 dias.", "", f"Data: {hoje.strftime('%d/%m/%Y')}", "", "Assinatura: ______________________________", "",
             "Recebido pela empresa em ____/____/______ – Nome e assinatura de quem recebeu: ______________________________"])
