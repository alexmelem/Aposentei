"""Etapas 4 e 5: base normativa (RQ-024 a RQ-030) e motor de cálculo (RQ-031 a RQ-037)."""
import ast
import sys
from datetime import date
from decimal import Decimal

import pytest

sys.path.insert(0, "/app/backend")
import calculo_motor as motor  # noqa: E402
from normas import Base, Calendario, Item, Lacuna, pascoa, prazo  # noqa: E402

N = "Portaria de teste"
MOVEIS = [{"pascoa_mais": -48, "nome": "Carnaval", "tipo": "ponto_facultativo"}, {"pascoa_mais": -47, "nome": "Carnaval", "tipo": "ponto_facultativo"},
          {"pascoa_mais": -2, "nome": "Sexta-feira da Paixão", "tipo": "feriado"}]


def _base(versao="b1", extra=()):
    itens = [Item("teto_contribuicao", "2024-01", "2024-12", "7786.02", "Portaria Interministerial MPS/MF 2/2024", "b1"),
             Item("teto_contribuicao", "2025-01", None, "8157.41", "Portaria Interministerial MPS/MF 6/2025", "b1"),
             Item("juros_mora", "2020-01", "2021-11", "0.005", N, "b1"),
             Item("juros_mora", "2021-12", None, "0.01", N, "b1"),
             *[Item("reajuste", f"{y}-01", f"{y}-12", "0.05", N, "b1") for y in range(2010, 2040)], *extra]
    return Base(list(itens), versao)


# ---------------------------------------------------------------- Etapa 4
def test_consulta_por_competencia_com_norma_e_versao():
    r = _base().valor("teto_contribuicao", "2024-06")
    assert r["valor"] == Decimal("7786.02") and "2/2024" in r["norma"] and r["versao"] == "b1"


def test_lacuna_recusa_com_lista():
    with pytest.raises(Lacuna) as e:
        _base().valores("teto_contribuicao", ["2023-11", "2023-12", "2024-01"])
    assert e.value.faltam == ["2023-11", "2023-12"]


def test_quarentena_nao_altera_resultado():
    q = Item("teto_contribuicao", "2025-01", None, "9999.99", N, "b2", status="quarentena")
    assert _base(extra=[q]).valor("teto_contribuicao", "2025-03")["valor"] == Decimal("8157.41")


def test_faixa_sobreposta_vale_vigencia_mais_recente():
    novo = Item("teto_contribuicao", "2025-06", None, "8200.00", N, "b2")
    b = _base(extra=[novo])
    assert b.valor("teto_contribuicao", "2025-05")["valor"] == Decimal("8157.41") and b.valor("teto_contribuicao", "2025-07")["valor"] == Decimal("8200.00")


def test_item_sem_norma_recusado():
    with pytest.raises(ValueError):
        Item("teto_contribuicao", "2025-01", None, "1", "", "b1")


def test_pascoa_em_anos_conhecidos():
    assert pascoa(2024) == date(2024, 3, 31) and pascoa(2025) == date(2025, 4, 20) and pascoa(2026) == date(2026, 4, 5)


def test_ponto_facultativo_nao_prorroga_e_feriado_local_prorroga():
    cal = Calendario([{"data": "07-09", "uf": "SP", "municipio": None, "nome": "Revolução Constitucionalista"},
                      {"data": "01-25", "uf": "SP", "municipio": "São Paulo", "nome": "Aniversário de São Paulo"}], MOVEIS)
    assert cal.dia(date(2025, 3, 4), "SP")["tipo"] == "ponto_facultativo"  # Carnaval 2025
    params = {"recurso": {"dias": 1, "contagem": "corridos", "norma": N}}
    assert prazo(params, "recurso", date(2025, 3, 3), cal, "SP")["vencimento"] == "2025-03-04"  # cai no ponto facultativo: não prorroga
    assert prazo(params, "recurso", date(2025, 7, 8), cal, "SP")["vencimento"] == "2025-07-10"  # 09/07 feriado estadual em SP
    assert prazo(params, "recurso", date(2025, 7, 8), cal, "RJ")["vencimento"] == "2025-07-09"
    assert prazo(params, "recurso", date(2027, 1, 24), cal, "SP", "São Paulo")["vencimento"] == "2027-01-26"  # municipal


def test_prazo_carregado_por_especie_e_lacuna_sem_parametro():
    cal = Calendario()
    params = {"cumprimento_exigencia": {"dias": 30, "contagem": "corridos", "norma": N}}
    assert prazo(params, "cumprimento_exigencia", date(2025, 1, 2), cal)["vencimento"] == "2025-02-03"  # 01/02 sábado -> segunda
    with pytest.raises(Lacuna):
        prazo(params, "especie_sem_parametro", date(2025, 1, 2), cal)


def test_versao_registrada_no_calculo():
    m = motor.media_com_teto([{"competencia": "2025-01", "valor": "1000.00"}], _base(versao="b7"))
    assert m["versao_base"] == "b7"


# ---------------------------------------------------------------- Etapa 5: juros
def test_juros_faixa_unica():
    r = motor.juros("1000.00", "2022-01", "2022-03", _base())
    assert r["juros"] == "30.00" and r["resultado"] == "1030.00"


def test_juros_periodo_que_cruza_duas_faixas():
    r = motor.juros("1000.00", "2021-10", "2021-12", _base())
    assert [x["taxa"] for x in r["linhas"]] == ["0.005", "0.005", "0.01"] and r["juros"] == "20.00"


def test_juros_recusa_periodo_sem_faixa():
    with pytest.raises(Lacuna) as e:
        motor.juros("1000.00", "2019-11", "2020-01", _base())
    assert e.value.faltam == ["2019-11", "2019-12"]


def test_juros_muda_ao_trocar_versao_da_base():
    b2 = _base("b2", extra=[Item("juros_mora", "2022-01", None, "0.02", N, "b2")])
    assert motor.juros("1000.00", "2022-01", "2022-01", _base())["juros"] != motor.juros("1000.00", "2022-01", "2022-01", b2)["juros"]


def test_modulo_de_juros_sem_literal_de_ponto_flutuante_nem_constante_de_taxa():
    tree = ast.parse(open("/app/backend/calculo_motor.py").read())
    floats = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, float)]
    assert floats == []
    imported = [a.name for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) for a in n.names]
    assert not [x for x in imported if any(k in x.lower() for k in ("taxa", "juros", "selic", "teto", "aliquota", "indice"))]


# ---------------------------------------------------------------- Etapa 5: reajuste no aniversário
def test_serie_identica_para_inicio_em_dias_diferentes():
    b = _base()
    series = [motor.reajustar("1000.00", date(2015, 1, d), date(2018, 6, 1), b)["serie"] for d in (1, 15, 29, 30, 31)]
    assert all(s == series[0] for s in series)


def test_sem_reajuste_antes_do_aniversario_e_doze_em_doze_anos():
    b = _base()
    r = motor.reajustar("1000.00", date(2012, 8, 20), date(2013, 7, 31), b)
    assert r["reajustes"] == [] and r["resultado"] == "1000.00"
    r12 = motor.reajustar("1000.00", date(2012, 8, 20), date(2024, 8, 1), b)
    assert len(r12["reajustes"]) == 12 and all(x["competencia"].endswith("-08") for x in r12["reajustes"])


# ---------------------------------------------------------------- Etapa 5: teto por competência
def test_teto_por_competencia_com_excedente_e_diferenca_para_media_final():
    sal = [{"competencia": "2024-12", "valor": "9000.00"}, {"competencia": "2025-01", "valor": "5000.00"}]
    m = motor.media_com_teto(sal, _base())
    assert m["linhas"][0]["considerado"] == "7786.02" and m["linhas"][0]["excedente"] == "1213.98"
    assert m["resultado"] == "6393.01"
    sobre_media = min(Decimal("7000.00"), Decimal("8157.41"))  # teto aplicado só sobre a média final
    assert Decimal(m["resultado"]) != sobre_media


def test_ausencia_nao_e_zero_e_recalculo_reproduz_valor():
    with pytest.raises(Lacuna):
        motor.media_com_teto([{"competencia": "2025-01", "valor": None}], _base())
    m = motor.media_com_teto([{"competencia": "2025-01", "valor": "1518.00"}, {"competencia": "2025-02", "valor": "9000.00"}], _base())
    assert motor.recalcular(m, _base())["resultado"] == m["resultado"]
    j = motor.juros("1000.00", "2021-10", "2021-12", _base())
    assert motor.recalcular(j, _base()) == j


def test_comparacao_destaca_a_mais_vantajosa():
    c = motor.comparar({"idade": {"resultado": "1518.00"}, "pontos": {"resultado": "2100.50"}, "pedagio": {"resultado": None}})
    assert c["mais_vantajosa"] == "pontos" and [r["mais_vantajosa"] for r in c["regras"]] == [False, True, False]


def test_calendario_sem_carga_do_ano_e_lacuna():
    with pytest.raises(Lacuna) as e:
        Calendario([], [], anos=[2025]).dia(date(2026, 3, 2))
    assert e.value.faltam == ["2026"]


def test_sexta_da_paixao_derivada_da_pascoa():
    assert Calendario([], MOVEIS).dia(date(2025, 4, 18))["tipo"] == "feriado"


def test_inspecao_estatica_sem_constante_normativa():
    import re
    for f in ("normas.py", "calculo_motor.py", "pagamento.py", "indicadores.py"):
        src = open(f"/app/backend/{f}").read()
        assert not re.search(r"\(\s*\d{1,2}\s*,\s*\d{1,2}\s*\)\s*:", src), f  # data de feriado fixo
        for proibido in ("1412", "1518", "7786", "8157", "Lei 662"):
            assert proibido not in src, (f, proibido)
