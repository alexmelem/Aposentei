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
}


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


def do_mes(regime: str, tem_funcionarios: bool, ano: int, mes: int) -> list:
    """Obrigações da competência (MM/AAAA) para o cliente. A anual aparece na competência anterior ao mês de entrega."""
    out = []
    for k, (nome, regs, func, dia, modo, per, ic) in OBRIGACOES.items():
        if regime not in regs or (func and not tem_funcionarios):
            continue
        if per == "trimestral" and mes % 3:
            continue
        if per.startswith("anual:") and (mes + 1 if mes < 12 else 1) != int(per[6:]):
            continue
        v = _venc(ano, mes, dia, modo)
        out.append({"chave": k, "nome": nome + (f" — ano-base {ano - 1}" if per.startswith("anual") else ""),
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
