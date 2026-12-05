# G6 (base_curada.varrer): citações válidas da base passam; ato fora da base continua bloqueado
import sys
sys.path.insert(0, "/app/backend")
import base_curada as bc  # noqa: E402

BASE = bc.carregar()
CIT = bc.atos_citaveis(BASE)


def _motivos(t):
    return [a["motivo"] for a in bc.varrer(t, CIT)]


def test_citaveis_present():
    assert len(CIT) > 0
    print([(a.get("tipo"), a.get("numero")) for a in CIT])


def test_in_crps_nao_bloqueia():
    m = _motivos("Conforme a Instrução Normativa nº 1, de 28/12/2022, do CRPS, o recurso é tempestivo.")
    assert "ato citado fora da base" not in m, m


def test_resolucao_13_2025_nao_bloqueia():
    m = _motivos("Nos termos da Resolução nº 13/2025, o pedido deve ser revisto.")
    assert "ato citado fora da base" not in m, m


def test_lei_9999_bloqueada():
    m = _motivos("Conforme a Lei nº 9.999/2020, o benefício é devido.")
    assert "ato citado fora da base" in m, m


def test_lei_8213_ok():
    m = _motivos("Conforme a Lei nº 8.213, de 24/07/1991, art. 42.")
    assert "ato citado fora da base" not in m, m


def test_in_fora_bloqueada():
    m = _motivos("Conforme a Instrução Normativa nº 777/2019.")
    assert "ato citado fora da base" in m, m
