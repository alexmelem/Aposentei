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
