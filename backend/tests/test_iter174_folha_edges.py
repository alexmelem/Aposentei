"""Iter174: retest das correções da folha (lançamentos inválidos, ordem de status, conferida, abono, rescisão 15 dias) + bordas (NaN, Infinity)."""
import os
import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import iter169_seed as seed  # noqa: E402
from test_iter173_folha import _office  # noqa: E402

BASE = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ["EXPO_BACKEND_URL"]).rstrip("/") + "/api"
COMP = "2026-10"
S = {}


@pytest.fixture(scope="module", autouse=True)
def setup():
    o = _office("contabil")
    S.update(o)
    h = o["h"]
    e = requests.post(f"{BASE}/folha/empresas", json={"razao": "TEST_ Empresa 174", "regime": "geral"}, headers=h, timeout=30).json()
    S["eid"] = (e.get("empresa") or e)["empresa_id"]
    f = requests.post(f"{BASE}/folha/empresas/{S['eid']}/funcionarios", json={"nome": "TEST_ Func 174", "admissao": "2024-03-10", "salario": 3000}, headers=h, timeout=30).json()
    S["fid"] = (f.get("funcionario") or f)["func_id"]
    yield
    for col in ("folha_empresas", "folha_funcionarios", "folha_competencias"):
        seed.db[col].delete_many({"office_id": o["oid"]})
    seed.apagar(o["uid"], [o["oid"]])


def U(p=""):
    return f"{BASE}/folha/empresas/{S['eid']}{p}"


def put(v):
    return requests.put(U(f"/competencias/{COMP}"), json={"lancamentos": {S["fid"]: v}}, headers=S["h"], timeout=30)


# Lançamentos: vírgula decimal gravada como float
def test_he50_virgula():
    r = put({"he50": "1,5"})
    assert r.status_code == 200, r.text
    g = requests.get(U(f"/competencias/{COMP}"), headers=S["h"], timeout=30).json()
    assert g["lancamentos"][S["fid"]]["he50"] == 1.5


# Lançamentos inválidos: 400 e nada gravado
@pytest.mark.parametrize("val", ["abc", "-1", -2, "nan", "NaN", "inf", "Infinity", "1e400"])
def test_lanc_invalido(val):
    r = put({"he50": val})
    print(val, r.status_code, r.text[:200])
    assert r.status_code == 400, f"{val}: {r.status_code} {r.text[:200]}"
    assert r.json()["detail"] == "lancamento_invalido"
    g = requests.get(U(f"/competencias/{COMP}"), headers=S["h"], timeout=30)
    assert g.status_code == 200, g.text[:200]
    assert g.json()["lancamentos"][S["fid"]]["he50"] == 1.5


# Ordem de status e competência conferida
def test_status_regras():
    st = lambda x: requests.post(U(f"/competencias/{COMP}/status"), params={"status": x}, headers=S["h"], timeout=30)
    assert st("guias_pagas").status_code == 409 and st("guias_pagas").json()["detail"] == "ordem_de_status"
    assert st("conferida").status_code == 200
    assert st("conferida").status_code == 409  # conferida só de aberta
    assert st("guias_pagas").status_code == 409
    r = put({"he50": "2"})
    assert r.status_code == 409 and r.json()["detail"] == "competencia_conferida"
    assert st("aberta").status_code == 200


# Férias: abono só com 30 dias
def test_abono_30():
    r = requests.get(U(f"/funcionarios/{S['fid']}/ferias"), params={"inicio": "2026-12-01", "dias": 20, "abono": True}, headers=S["h"], timeout=30)
    assert r.status_code == 400 and r.json()["detail"] == "abono_so_com_30_dias"
    r = requests.get(U(f"/funcionarios/{S['fid']}/ferias"), params={"inicio": "2026-12-01", "dias": 30, "abono": True}, headers=S["h"], timeout=30)
    assert r.status_code == 200 and r.json()["gozo"] == 20


# Rescisão: férias proporcionais 10/12, INSS/IRRF separados, FGTS inclui 13º
def test_rescisao_regra_15():
    r = requests.get(U(f"/funcionarios/{S['fid']}/rescisao"), params={"data": "2026-12-15", "motivo": "sem_justa_causa", "aviso_indenizado": True}, headers=S["h"], timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    nomes = [p[0] for p in d["proventos"]]
    print(d)
    assert any("Aviso prévio indenizado (36 dias)" in n for n in nomes)
    assert any("Férias proporcionais (10/12)" in n for n in nomes)
    assert any("13º proporcional 2027 (1/12)" in n for n in nomes)
    desc = [x[0] for x in d["descontos"]]
    assert "INSS sobre saldo" in desc and "INSS sobre 13º" in desc
    d13 = sum(v for k, v in d["proventos"] if k.startswith("13º"))
    assert abs(d["fgts_mes"] - round((1500 + 3600 + d13) * .08, 2)) < 0.02
