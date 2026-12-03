"""Etapas 11 (RQ-065, RQ-066) e 12 (RQ-067 a RQ-070): indicadores do CNIS e pagamento não recebido."""
import sys
from datetime import date

sys.path.insert(0, "/app/backend")
import indicadores as ind  # noqa: E402
import pagamento as pg  # noqa: E402
from normas import Calendario  # noqa: E402

DIC = ind.SEED
PRM = {"recurso_pagamento": {"dias": 30, "contagem": "corridos", "norma": "parâmetro de teste"}}


# ---------------------------------------------------------------- Etapa 11
def test_sigla_longa_e_curta():
    assert ind.extrair("Indicadores: PREC-MENOR-MIN, PEXT") == ["PREC-MENOR-MIN", "PEXT"]


def test_sigla_quebrada_por_linha_e_acento():
    assert ind.extrair("PREC-\nMENOR-MIN") == ["PREC-MENOR-MIN"]
    assert ind.extrair("pext") == ind.extrair("PÉXT") == ["PEXT"]


def test_sigla_desconhecida_em_lista_propria():
    c = ind.classificar("PEXT XYZW-ABC", "2020-01", DIC)
    assert [i["sigla"] for i in c["indicadores"]] == ["PEXT"] and c["desconhecidas"] == ["XYZW-ABC"]
    assert c["indicadores"][0]["origem_consequencia"] in ind.ORIGENS and c["indicadores"][0]["guia"] and c["indicadores"][0]["responsavel"]


def test_agrupamento_bloqueado_cita_sigla_e_tempo_continua():
    r = ind.agrupar_por_ano([{"competencia": "2020-01", "remuneracao": "1000", "indicadores": ""},
                             {"competencia": "2020-02", "remuneracao": "1000", "indicadores": "PEXT"},
                             {"competencia": "2021-01", "remuneracao": "1500", "indicadores": "IREC-LC123"}], DIC)
    a20, a21 = r["anos"]
    assert a20["total"] is None and a20["bloqueado_por"] == ["PEXT"] and a20["meses"] == 2
    assert a21["total"] == "1500" and a21["bloqueado_por"] == []


def test_ausencia_de_remuneracao_nao_e_zero():
    r = ind.agrupar_por_ano([{"competencia": "2022-01", "remuneracao": None, "indicadores": ""}], DIC)
    assert r["anos"][0]["total"] is None and r["anos"][0]["sem_valor"] == ["2022-01"]


# ---------------------------------------------------------------- Etapa 12
def test_credito_ausente_e_ausencia():
    r = pg.apurar({"2024-01": "1500"}, {})
    assert r["linhas"][0]["situacao"] == "dados_insuficientes" and r["linhas"][0]["creditado"] is None


def test_desconto_declarado_nao_gera_diferenca():
    r = pg.apurar({"2024-01": "1500"}, {"2024-01": "1350"}, {"2024-01": "150"})
    assert r["linhas"][0]["situacao"] == "regular" and r["linhas"][0]["diferenca"] == "0"


def test_valor_menor_e_valor_maior_com_precedencia():
    r = pg.apurar({"2024-01": "1500", "2024-02": "1500"}, {"2024-01": "1000", "2024-02": "1600"})
    assert [x["situacao"] for x in r["linhas"]] == ["valor_menor", "valor_maior"] and r["situacao"] == "valor_menor"
    r2 = pg.apurar({"2024-01": "1500", "2024-02": "1500"}, {"2024-01": "1000"})  # fonte incompleta: dados insuficientes vem à frente
    assert r2["situacao"] == "dados_insuficientes"
    r3 = pg.apurar({"2024-01": "1500", "2024-03": "1500"}, {"2024-01": "1500", "2024-03": "1500"}, cessacao="2024-02")
    assert r3["situacao"] == "pagamento_apos_cessacao"


def test_nunca_pago():
    r = pg.apurar({"2024-01": "1500", "2024-02": "1500"}, {}, fonte_completa=True)
    assert all(x["situacao"] == "nunca_pago" for x in r["linhas"]) and r["situacao"] == "nunca_pago"


def test_retroativo_ausente_com_mensais_em_dia():
    r = pg.apurar({"2024-05": "1500"}, {"2024-05": "1500"}, retroativo={"devido": "6000", "creditado": None, "periodo": "2024-01 a 2024-04"})
    assert r["situacao"] == "retroativo_ausente" and r["linhas"][0]["situacao"] == "regular"


def test_apuracao_vazia_e_entrega():
    r = pg.apurar({}, {})
    assert r["situacao"] == "sem_competencias" and r["entrega"] is True


def test_prazo_com_memoria_prorrogacao_e_vencido_sem_bloqueio():
    cal = Calendario()
    m = pg.prazo_recurso(PRM, "ciencia_da_decisao", date(2025, 1, 2), date(2025, 1, 10), cal)
    assert m["vencimento"] == "2025-02-03" and m["prorrogacoes"] and m["norma"] and m["termo_inicial"] == "ciencia_da_decisao"
    v = pg.prazo_recurso(PRM, "publicacao", date(2025, 1, 2), date(2025, 6, 1), cal)
    assert v["vencido"] and v["bloqueia"] is False and "sem garantia" in v["aviso"]
