"""Rotina do escritório contábil: obrigações do mês de cada cliente pelo regime e porte, com vencimento,
e o relatório de acompanhamento (atos realizados e pendências). Prazos gerais: o contador confere o calendário oficial."""
from datetime import date, timedelta

import holidays as _hol

REGIMES = ["MEI", "Simples Nacional", "Lucro Presumido", "Lucro Real", "Pessoa física (IRPF)"]
PORTES = ["MEI", "ME", "EPP", "Demais"]

# chave: (nome, regimes, só com funcionários, dia, ajuste: "antes" = antecipa / "depois" = prorroga, periodicidade, serviço do Integra Contador para conferir)
OBRIGACOES = {
    "das": ("DAS do Simples Nacional", ["Simples Nacional"], False, 20, "depois", "mensal", "pgdasd_consultar"),
    "pgdasd": ("Apuração no PGDAS-D", ["Simples Nacional"], False, 20, "depois", "mensal", "pgdasd_ultima"),
    "das_mei": ("DAS do MEI", ["MEI"], False, 20, "depois", "mensal", "pgmei_divida"),
    "esocial": ("Folha e eventos periódicos do eSocial", ["MEI", "Simples Nacional", "Lucro Presumido", "Lucro Real"], True, 15, "antes", "mensal", None),
    "dctfweb": ("DCTFWeb (declaração)", ["Simples Nacional", "Lucro Presumido", "Lucro Real"], True, 15, "antes", "mensal", "dctfweb_recibo"),
    "darf_prev": ("DARF previdenciário da DCTFWeb", ["Simples Nacional", "Lucro Presumido", "Lucro Real"], True, 20, "antes", "mensal", "dctfweb_guia"),
    "fgts": ("FGTS Digital", ["MEI", "Simples Nacional", "Lucro Presumido", "Lucro Real"], True, 20, "antes", "mensal", None),
    "reinf": ("EFD-Reinf", ["Lucro Presumido", "Lucro Real"], False, 15, "antes", "mensal", None),
    "pis_cofins": ("PIS e Cofins", ["Lucro Presumido", "Lucro Real"], False, 25, "antes", "mensal", "pagamentos"),
    "irpj_csll": ("IRPJ e CSLL do trimestre", ["Lucro Presumido", "Lucro Real"], False, 31, "antes", "trimestral", "pagamentos"),
    "carne_leao": ("Carnê-leão", ["Pessoa física (IRPF)"], False, 31, "antes", "mensal", "pagamentos"),
    "defis": ("DEFIS (anual do Simples)", ["Simples Nacional"], False, 31, "antes", "anual:3", None),
    "dasn_simei": ("DASN-SIMEI (anual do MEI)", ["MEI"], False, 31, "antes", "anual:5", None),
    "irpf": ("Declaração do IRPF", ["Pessoa física (IRPF)"], False, 31, "antes", "anual:5", None),
    "caixa_postal": ("Conferir a Caixa Postal do e-CAC", REGIMES, False, 10, "antes", "mensal", "caixa_postal"),
    # reforma tributária (EC 132/2023; LC 214/2025): o regime anterior convive com CBS e IBS até 2032
    "cbs_ibs_teste": ("Destaque de CBS (0,9%) e IBS (0,1%) nas notas — ano de teste", ["Lucro Presumido", "Lucro Real"], False, 25, "antes", "mensal", None),
    "cbs": ("CBS (no lugar de PIS e Cofins)", ["Lucro Presumido", "Lucro Real"], False, 25, "antes", "mensal", None),
    "ibs": ("IBS", ["Lucro Presumido", "Lucro Real"], False, 25, "antes", "mensal", None),
    "icms": ("ICMS (regime anterior)", ["Lucro Presumido", "Lucro Real"], False, 20, "antes", "mensal", None),
    "iss": ("ISS (regime anterior)", ["Lucro Presumido", "Lucro Real"], False, 10, "antes", "mensal", None),
    "opcao_ibs_cbs": ("Decidir: CBS e IBS dentro ou fora do DAS", ["Simples Nacional"], False, 31, "antes", "semestral:9,3", None),
}
# competências (ano) em que cada obrigação existe: (desde, até)
VIGENCIA = {"pis_cofins": (None, 2026), "cbs_ibs_teste": (2026, 2026), "cbs": (2027, None), "ibs": (2027, None), "icms": (None, 2032), "iss": (None, 2032), "opcao_ibs_cbs": (2026, None)}
# parcela do ICMS/ISS que ainda vale na transição (o resto já virou IBS)
ICMS_ISS_RESTANTE = {2029: 90, 2030: 80, 2031: 70, 2032: 60}
DICAS = {
    "cbs_ibs_teste": "Em 2026 a nota destaca CBS 0,9% e IBS 0,1%; quem entrega as obrigações acessórias fica dispensado de recolher, e o valor pode abater PIS/Cofins (LC 214/2025). PIS, Cofins, ICMS e ISS seguem normais.",
    "cbs": "PIS e Cofins acabam em 2027 e a CBS entra no lugar (LC 214/2025). Prazo provisório: confira o regulamento e o split payment.",
    "icms": "Prazo e regras do estado do cliente. Se a empresa não tem ICMS, marque “Não se aplica” uma vez: os próximos meses seguem a sua escolha.",
    "iss": "Prazo e regras do município do cliente. Se a empresa não presta serviço, marque “Não se aplica” uma vez: os próximos meses seguem a sua escolha.",
    "pis_cofins": "Último ano de PIS e Cofins: a competência 12/2026 é a última (LC 214/2025).",
    "opcao_ibs_cbs": "Opção semestral e irretratável no Portal do Simples: em setembro vale para janeiro a junho; em março, para julho a dezembro (LC 214/2025, com a LC 227/2026). Por fora do DAS o cliente empresa aproveita crédito integral; dentro, o custo costuma ser menor para quem vende a consumidor final. Use o Enquadramento tributário para comparar.",
    "das": "No Simples, a CBS e o IBS entram dentro do DAS a partir de 2027, salvo a opção de pagá-los por fora (LC 214/2025).",
}


def _nome_ano(k: str, nome: str, ano: int) -> str:
    if k == "ibs":
        if ano <= 2028:
            return "IBS de 0,1% (transição 2027–2028)"
        return f"IBS (transição: {100 - ICMS_ISS_RESTANTE[ano]}% do ICMS/ISS já no IBS)" if ano in ICMS_ISS_RESTANTE else "IBS (pleno)"
    if k in ("icms", "iss") and ano in ICMS_ISS_RESTANTE:
        return f"{nome} — {ICMS_ISS_RESTANTE[ano]}% da alíquota na transição"
    return nome


def _util(d: date) -> bool:
    return d.weekday() < 5 and d not in _hol.Brazil(years=d.year)


def _ajustar(d: date, modo: str) -> date:
    passo = timedelta(days=-1 if modo == "antes" else 1)
    while not _util(d):
        d += passo
    return d


def _venc(ano: int, mes: int, dia: int, modo: str) -> date:
    """Vencimento no mês seguinte à competência (dia 31 = último dia útil)."""
    a, m = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
    ultimo = (date(a + (m == 12), 1 if m == 12 else m + 1, 1) - timedelta(days=1)).day
    return _ajustar(date(a, m, min(dia, ultimo)), "antes" if dia >= 31 else modo)


DIA_EDITAVEL = ("icms", "iss", "cbs", "ibs")  # prazos que dependem do estado, do município ou de regulamento: o contador grava o dia do cliente


def do_mes(regime: str, tem_funcionarios: bool, ano: int, mes: int, prazos: dict | None = None) -> list:
    """Obrigações da competência (MM/AAAA) para o cliente. A anual aparece na competência anterior ao mês de entrega.
    prazos: dia de vencimento próprio do cliente (ICMS do estado, ISS do município...)."""
    out = []
    entrega = mes + 1 if mes < 12 else 1
    for k, (nome, regs, func, dia, modo, per, ic) in OBRIGACOES.items():
        if regime not in regs or (func and not tem_funcionarios):
            continue
        de, ate = VIGENCIA.get(k, (None, None))
        if (de and ano < de) or (ate and ano > ate):
            continue
        if per == "trimestral" and mes % 3:
            continue
        if per.startswith("anual:") and entrega != int(per[6:]):
            continue
        if per.startswith("semestral:") and entrega not in [int(x) for x in per[10:].split(",")]:
            continue
        dia = int((prazos or {}).get(k) or dia) if k in DIA_EDITAVEL else dia
        v = _venc(ano, mes, dia, modo)
        if k == "opcao_ibs_cbs":
            sem = f"1º semestre de {ano + 1}" if entrega == 9 else f"2º semestre de {ano}"
            if ano == 2026 and entrega == 9:
                v = date(2026, 10, 30)  # prazo estendido pelo CGSN para o 1º semestre de 2027
            out.append({"chave": k, "nome": f"{nome} — {sem}", "vencimento": v.isoformat(), "integra": ic})
            continue
        out.append({"chave": k, "nome": _nome_ano(k, nome, ano) + (f" — ano-base {ano - 1}" if per.startswith("anual") else ""),
                    "vencimento": v.isoformat(), "integra": ic})
    return out


def comp_txt(ano: int, mes: int) -> str:
    return f"{mes:02d}/{ano}"


def status_ob(o: dict, hoje: date) -> str:
    if o.get("status") in ("feito", "dispensado"):
        return o["status"]
    return "atrasada" if date.fromisoformat(o["vencimento"]) < hoje else "pendente"


def paragrafos(r: dict, versao: str) -> list:
    """Texto do PDF: a versão do cliente mostra o que foi feito e o que depende dele; a do escritório traz responsáveis e notas internas."""
    p = [f"Cliente: {r['cliente']['nome']}" + (f" · {r['cliente']['regime']}" if r['cliente'].get('regime') else "") + (f" · {r['cliente']['documento']}" if r['cliente'].get('documento') else ""),
         f"Período: {r['periodo']['de']} a {r['periodo']['ate']}", "",
         f"Resumo: {r['resumo']['feitos']} ato(s) realizado(s) · {r['resumo']['pendentes']} pendência(s)" + (f" · {r['resumo']['atrasadas']} em atraso" if r['resumo']['atrasadas'] else ""), "",
         "Obrigações do período:"]
    for o in r["obrigacoes"]:
        st = {"feito": "Entregue/pago", "dispensado": "Dispensada", "atrasada": "EM ATRASO", "pendente": "Pendente"}[o["status"]]
        p.append(f"• {o['nome']} — competência {o['competencia']} — vence {o['vencimento_br']} — {st}"
                 + (f" em {o['feito_em_br']}" if o.get("feito_em_br") else "") + (f" · {o['responsavel_nome']}" if versao == "escritorio" and o.get("responsavel_nome") else "")
                 + (f" · obs.: {o['nota']}" if versao == "escritorio" and o.get("nota") else ""))
    p += ["", "Atos realizados:"] + ([f"• {a['data_br']} — {a['tipo']}: {a['titulo']}" + (f" ({a['por']})" if versao == "escritorio" and a.get("por") else "") for a in r["atos"]] or ["• Nenhum no período."])
    pend = [x for x in r["pendencias"] if versao == "escritorio" or x.get("cliente")]
    p += ["", "Pendências" + (" que dependem de você:" if versao == "cliente" else ":")] + ([f"• {x['texto']}" for x in pend] or ["• Nenhuma."])
    if versao == "cliente":
        p += ["", "Prazos conforme o calendário oficial da Receita Federal e do eSocial. Em caso de dúvida, fale com o escritório."]
    return p


# ---- conferência no Serpro (Integra Contador): só o DAS (apuração e pagamento) e a DCTFWeb
CONFERE_SERPRO = {"pgdasd": "pgdasd_ultima", "das": "pagamentos", "dctfweb": "dctfweb_recibo"}


def pedido_serpro(chave: str, ano: int, mes: int, hoje: date):
    """Dados do pedido ao Serpro para conferir a obrigação da competência (None = ainda não dá para conferir)."""
    if chave == "pgdasd":
        return {"periodoApuracao": f"{ano}{mes:02d}"}
    if chave == "dctfweb":
        return {"categoria": "GERAL_MENSAL", "anoPA": str(ano), "mesPA": f"{mes:02d}"}
    a, m = (ano + 1, 1) if mes == 12 else (ano, mes + 1)
    ini = date(a, m, 1)
    return {"dataInicial": ini.isoformat(), "dataFinal": hoje.isoformat()} if ini <= hoje else None  # pagamentos depois do fim da competência


def _lista(dados):
    import json
    if isinstance(dados, str):
        try:
            dados = json.loads(dados)
        except ValueError:
            return []
    if isinstance(dados, dict):
        for k in ("pagamentos", "itens", "lista", "declaracoes", "conteudo"):
            if isinstance(dados.get(k), list):
                return dados[k]
        return [dados]
    return dados if isinstance(dados, list) else []


def _periodo_item(x: dict):
    """Competência do item, só pelos campos de período (nunca por datas de vencimento ou de envio)."""
    import re
    if x.get("anoPA") and x.get("mesPA"):
        try:
            return int(x["anoPA"]), int(x["mesPA"])
        except (TypeError, ValueError):
            return None
    for k in ("periodoApuracao", "periodo_apuracao", "competencia", "periodoApuracaoInicial"):
        v = str(x.get(k) or "").strip()
        m = re.fullmatch(r"(\d{4})-?(\d{2})(?:-\d{2})?(?:T.*)?", v) or None
        if m:
            return int(m[1]), int(m[2])
        m = re.fullmatch(r"(\d{2})/(\d{4})", v) or re.fullmatch(r"\d{2}/(\d{2})/(\d{4})", v)
        if m:
            return int(m[2]), int(m[1])
    return None


def confirmado_serpro(chave: str, resposta: dict, ano: int, mes: int) -> str:
    """Prova da entrega/pagamento na resposta do Serpro (texto curto) ou "" se não deu para confirmar. Na dúvida, não confirma:
    o período tem de vir num campo de período e o documento tem de ser do tipo certo."""
    if not isinstance(resposta, dict):
        return ""
    for x in _lista(resposta.get("dados")):
        if not isinstance(x, dict) or _periodo_item(x) != (ano, mes):
            continue
        if chave == "pgdasd" and x.get("numeroDeclaracao"):
            return f"declaração PGDAS-D transmitida nº {x['numeroDeclaracao']}"
        if chave == "dctfweb" and (x.get("numeroRecibo") or x.get("recibo")):
            return f"recibo de transmissão da DCTFWeb nº {x.get('numeroRecibo') or x.get('recibo')}"
        tipo = str(x.get("tipoDocumento") or x.get("tipo") or x.get("documento") or "").upper()
        if chave == "das" and (tipo == "DAS" or tipo.startswith("DAS ") or "SIMPLES NACIONAL" in tipo):
            return "pagamento do DAS encontrado no PagtoWeb"
    return ""


def pdf_da_resposta(resposta: dict):
    """Acha o PDF (base64) da guia na resposta do Serpro, onde quer que venha; só aceita se for mesmo um PDF."""
    import base64
    import json
    pilha = [resposta.get("dados") if isinstance(resposta, dict) else None]
    while pilha:
        x = pilha.pop()
        if isinstance(x, str):
            t = x.strip()
            if t[:1] in "[{":
                try:
                    pilha.append(json.loads(t))
                except ValueError:
                    pass
            elif t.startswith("JVBER"):
                try:
                    b = base64.b64decode(t)
                    if b[:4] == b"%PDF":
                        return b
                except ValueError:
                    pass
        elif isinstance(x, dict):
            pilha.extend(x.values())
        elif isinstance(x, list):
            pilha.extend(x)
    return None
