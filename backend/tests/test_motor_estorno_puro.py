"""Testes de aceite do Motor de Conferência (TMC-01 a TMC-20), do Estorno (regras puras de TES) e do benefício anual (AR)."""
import copy
from decimal import Decimal

import pytest

import conferencia as mc
import estorno as es
import cobranca as cob

A = lambda p, t: {"pagina": p, "trecho": t}
BASE = "base-teste-1"


def entrada():
    comps = [{"comp": f"2019-{m:02d}", "remuneracao_centavos": 210000, "recolhido_centavos": 210000, "ancora": A(4, f"{m:02d}/2019 2.100,00"), "confianca": 0.95} for m in range(1, 13)]
    return {
        "data_referencia": "2020-06-01",
        "cnis": {"vinculos": [
            {"id": "1", "empregador": "Alfa Comércio LTDA", "inicio": "2010-01-01", "fim": "2015-12-31", "ancora": A(2, "Alfa Comércio 01/01/2010 31/12/2015"), "confianca": 0.95},
            {"id": "2", "empregador": "Beta Serviços", "inicio": "2015-07-01", "fim": "2019-12-31", "ancora": A(3, "Beta Serviços 01/07/2015 31/12/2019"), "confianca": 0.95}],
            "competencias": comps},
        "ppp": {"periodos": [{"inicio": "2016-01-01", "fim": "2019-12-31", "empregador": "Beta Serviços", "agente": "ruído", "intensidade": "92 dB", "tecnica": "NHO-01",
                              "epc": "não", "epi_eficaz": "não", "ancora": A(2, "Ruído 92 dB NHO-01"), "confianca": 0.9}],
                "remuneracoes": [{"comp": "2019-03", "valor_centavos": 245000, "ancora": A(2, "03/2019 2.450,00")}]},
        "concessao": {"der": "2020-01-10", "dib": "2020-01-10", "rmi_centavos": 300000, "carencia": 12,
                      "periodos": [{"inicio": "2010-01-01", "fim": "2015-12-31", "ancora": A(1, "período considerado 2010 a 2015")}],
                      "empregadores": ["Alfa Comércio"], "ancora": A(1, "Carta de concessão DIB 10/01/2020"), "confianca": 0.95},
        "pagamentos": {"competencias": [
            {"comp": "2020-01", "devido_centavos": 300000, "pagos": [{"valor_centavos": 300000, "data": "2020-02-05"}], "ancora": A(1, "01/2020 3.000,00")},
            {"comp": "2020-02", "devido_centavos": 300000, "pagos": [{"valor_centavos": 300000, "data": "2020-03-05"}, {"valor_centavos": 300000, "data": "2020-03-20"}], "ancora": A(1, "02/2020 duas vezes")},
            {"comp": "2020-03", "devido_centavos": 300000, "pagos": [], "ancora": A(1, "03/2020 sem crédito")}]},
    }


def por_id(saida):
    return {r["regra"]["id"]: r for r in saida["resultados"]}


def test_tmc01_sem_ancora_recusa():
    with pytest.raises(mc.SemAncora):
        mc.resultado("CF-04", "comprovado", [], [{"pagina": None, "trecho": ""}], "x", 1.0, BASE)


def test_tmc02_campo_ausente_vira_ausente():
    r = por_id(mc.executar({"data_referencia": "2020-01-01"}, BASE))
    assert r["CF-01"]["estado"] == "ausente" and r["CF-01"]["pendencia"]["tipo"] == "documento_faltante"
    assert r["CF-07"]["estado"] == "ausente"


def test_tmc03_confianca_baixa_abre_conferencia_humana():
    e = entrada()
    for v in e["cnis"]["vinculos"]:
        v["confianca"] = 0.6
    r = por_id(mc.executar(e, BASE))["CF-01"]
    assert r["estado"] != "comprovado" and r["pendencia"]["tipo"] == "conferencia_humana" and r["registro_interno"]["estado"] == "comprovado"


def test_tmc04_e_05_determinismo_e_versao():
    a, b = mc.executar(entrada(), BASE), mc.executar(entrada(), BASE)
    assert a == b
    c = mc.executar(entrada(), "base-teste-2")
    assert c["base"] == "base-teste-2" and all(r["regra"]["base"] == "base-teste-2" for r in c["resultados"])


def test_tmc06_concomitancia_descontada():
    r = por_id(mc.executar(entrada(), BASE))["CF-01"]
    assert r["valores"]["descontados"] == [{"de": "2015-07-01", "ate": "2015-12-31"}]
    assert "Descontado por concomitância" in r["memoria"]
    assert r["valores"]["anos"] == 10 and r["valores"]["meses"] == 0


def test_tmc07_competencia_sem_recolhimento():
    e = entrada()
    e["cnis"]["competencias"][4]["recolhido_centavos"] = 0
    e["cnis"]["competencias"][4]["remuneracao_centavos"] = 0
    r = por_id(mc.executar(e, BASE))["CF-02"]
    assert "2019-05" in r["valores"]["faltantes"]


def test_tmc08_qualidade_em_texto_sem_prognostico():
    r = por_id(mc.executar(entrada(), BASE))["CF-03"]
    assert "Data de referência usada: 01/06/2020" in r["memoria"] and "chance" not in r["memoria"].lower()


def test_tmc09_vinculo_aberto():
    e = entrada()
    e["cnis"]["vinculos"][1]["fim"] = None
    r = por_id(mc.executar(e, BASE))["CF-04"]
    assert r["estado"] == "divergente" and r["pendencia"]


def test_tmc10_ppp_incompleto():
    e = entrada()
    e["ppp"]["periodos"][0]["tecnica"] = None
    r = por_id(mc.executar(e, BASE))["CF-07"]
    assert r["estado"] != "comprovado" and "tecnica" in r["pendencia"]["acao"]


def test_tmc11_duas_origens():
    e = entrada()
    e["ppp"]["periodos"][0]["empregador"] = "Gama Indústria"
    r = por_id(mc.executar(e, BASE))["CF-08"]
    assert r["estado"] == "divergente" and len({(a["pagina"], a["trecho"]) for a in r["ancora"]}) >= 2


def test_cf09_literal_remuneracao():
    r = por_id(mc.executar(entrada(), BASE))["CF-09"]
    assert r["estado"] == "divergente" and "Remuneração de 03/2019: 2.100,00 contra 2.450,00" in r["itens"][0]["descricao"]


def test_tmc12_rv01_periodo_nao_computado():
    r = por_id(mc.executar(entrada(), BASE))["RV-01"]
    assert r["estado"] == "divergente" and {a["pagina"] for a in r["ancora"]} >= {3, 1}


def test_tmc13_rv08_por_competencia():
    r = por_id(mc.executar(entrada(), BASE, {"reajustes": ["2020-02"]}))["RV-08"]
    assert r["estado"] == "divergente" and r["itens"][0]["id"] == "2020-02" and "total" not in r["memoria"].lower().replace("sem total", "")


def test_tmc14_15_16_pagamento():
    e = entrada()
    r = por_id(mc.executar(e, BASE))
    sit = {x["comp"]: x["situacao"] for x in r["PG-03"]["valores"]["competencias"]}
    assert sit["2020-01"] == "pago" and sit["2020-02"] == "pago_em_duplicidade" and sit["2020-03"] == "nao_pago"
    assert sit["2020-04"] == "sem_informacao"  # devida e sem dado: nunca nao_pago
    assert "2020-04" in [i["id"] for i in r["PG-07"]["itens"]]
    assert "05/03/2020" in r["PG-04"]["itens"][0]["descricao"] and "20/03/2020" in r["PG-04"]["itens"][0]["descricao"]


def test_tmc17_sem_proibicoes():
    saida = mc.executar(entrada(), BASE)
    assert mc.varrer_proibicoes(saida["resultados"]) == []
    falso = copy.deepcopy(saida["resultados"][0])
    falso["memoria"] = "Você tem 80% de chance"
    assert mc.varrer_proibicoes([falso])


def test_tmc18_trecho_cortado():
    r = mc.resultado("CF-04", "comprovado", [], [{"pagina": 1, "trecho": "x" * 300}], "ok", 1.0, BASE)
    assert len(r["ancora"][0]["trecho"]) == 200


def test_tmc19_dispensa_exige_motivo():
    r = por_id(mc.executar(entrada(), BASE))["CF-09"]
    with pytest.raises(ValueError):
        mc.dispensar(r, "", "adm", "2026-12-04")
    d = mc.dispensar(r, "Holerite conferido pela equipe", "adm", "2026-12-04")
    assert d["pendencia"]["dispensada"] and d["dispensas"][0]["pendencia"]["tipo"] == "divergencia"


def test_tmc20_carimbo():
    rel = mc.relatorio(mc.executar(entrada(), BASE), "CNIS", "", "04/12/2026")
    assert rel["carimbo"].startswith(f"Motor de conferência {mc.MOTOR_VERSAO} · base {BASE}")
    assert len(mc.NUCLEO) == 12 and len(mc.EIXOS) == 13 and len(mc.SITUACOES) == 7


# ---------------------------------------------------------------- estorno (regras puras)
def test_tes04_05_proporcional_arredonda_para_cima():
    v = es.valor("consumo_parcial", 19700, 120, 90)
    assert v["devolver"] == 4925 and v["memoria"]["fracao_usada"] == "90 de 120 meses"
    assert es.valor("consumo_parcial", 1000, 3, 1)["devolver"] == 667  # 666,67 -> 667


def test_tes06_07_arrependimento():
    from datetime import datetime, timedelta, timezone
    t = datetime(2026, 12, 1, tzinfo=timezone.utc)
    assert es.arrependimento_ok(t, t + timedelta(days=7)) and not es.arrependimento_ok(t, t + timedelta(days=8))
    assert es.valor("arrependimento", 19700)["devolver"] == 19700


def test_transicoes_e_recusa_com_motivo():
    from datetime import datetime, timezone
    t = datetime.now(timezone.utc)
    with pytest.raises(es.TransicaoInvalida):
        es.transicionar({"estado": "solicitado"}, "concluido", "x", t)
    with pytest.raises(es.TransicaoInvalida):
        es.transicionar({"estado": "em_analise"}, "recusado", "x", t, "")
    assert es.transicionar({"estado": "falhou"}, "em_processamento", "x", t)["estado"] == "em_processamento"
    assert len(es.ESTADOS) == 7 and len(es.GATILHOS) == 5  # iter116: + cancelamento


def test_ar_anual_em_credito():
    # crédito dos planos +1/3 (dez/2026): 67, 134, 267; anual +15% arredondado para cima
    assert cob.creditos_ciclo("pro", "anual") == 155 and cob.creditos_ciclo("escritorio", "anual") == 78 and cob.creditos_ciclo("pro", "mensal") == 134
    e = cob.exibicao_plano("pro", "anual")
    assert e["casos_completos"] == 15 and e["credito_adicional"] == 5
    assert cob.exibicao_plano("multi", "anual")["casos_completos"] == 30
    assert cob.VENCE_MENSAL.days == 30 and cob.VENCE_ANUAL.days == 60
