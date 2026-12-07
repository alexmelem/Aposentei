"""Iter 177: informe de rendimentos, planilha modelo, plano de contas, recibo de envio e afastamento pelo INSS."""
import sys
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_iter173_folha import BASE, _office, seed  # noqa: E402

S = {}


@pytest.fixture(scope="module", autouse=True)
def setup():
    S["c"] = _office("contabil")
    yield
    o = S["c"]
    for col in ("folha_empresas", "folha_funcionarios", "folha_competencias", "folha_links", "folha_eventos", "subscriptions", "offices", "office_members", "credit_grants"):
        seed.db[col].delete_many({"office_id": o["oid"]})
    seed.db.users.delete_many({"user_id": o["uid"]})


def H():
    return S["c"]["h"]


def T():
    return {"token": S["c"]["tok"]}


def test_fluxo():
    eid = requests.post(f"{BASE}/folha/empresas", json={"razao": "TEST_ Loja", "regime": "geral", "rat_pct": 2}, headers=H(), timeout=30).json()["empresa_id"]
    S["eid"] = eid
    fid = requests.post(f"{BASE}/folha/empresas/{eid}/funcionarios", json={"nome": "TEST_ Ana", "admissao": "2024-01-02", "salario": 3000, "cpf": "52998224725"}, headers=H(), timeout=30).json()["func_id"]
    S["fid"] = fid
    for m in ("01", "02"):
        u = f"{BASE}/folha/empresas/{eid}/competencias/2026-{m}"
        requests.put(u, json={"lancamentos": {}}, headers=H(), timeout=30)
        assert requests.post(f"{u}/status", params={"status": "fechada"}, headers=H(), timeout=30).status_code == 200
    # 13º 2ª parcela emitida entra no informe
    assert requests.get(f"{BASE}/folha/empresas/{eid}/funcionarios/{fid}/decimo", params={"ano": 2026, "parcela": 2, "pdf": "true", **T()}, timeout=30).status_code == 200
    i = requests.get(f"{BASE}/folha/empresas/{eid}/funcionarios/{fid}/informe", params={"ano": 2026}, headers=H(), timeout=30).json()
    assert i["tributaveis"] == 6000 and i["decimo_bruto"] == 3000 and len(i["meses_sem_folha"]) == 10, i
    for path in (f"/folha/empresas/{eid}/funcionarios/{fid}/informe?ano=2026&pdf=true", f"/folha/empresas/{eid}/informes/2026"):
        r = requests.get(f"{BASE}{path}", params=T(), timeout=30)
        assert r.status_code == 200 and r.content[:4] == b"%PDF", path


def test_modelo():
    r = requests.get(f"{BASE}/folha/modelo-planilha", params=T(), timeout=30)
    assert r.status_code == 200 and r.content[:2] == b"PK"


def test_plano_contas():
    eid = S["eid"]
    r = requests.put(f"{BASE}/folha/empresas/{eid}/plano-contas", json={"contas": {"salarios_pagar": "2.1.01.003 Ordenados a pagar", "xx": "y"}}, headers=H(), timeout=30)
    assert r.json()["salvas"] == 1
    csv = requests.get(f"{BASE}/folha/empresas/{eid}/competencias/2026-01/pdf/contabil_csv", params=T(), timeout=30).text
    assert "2.1.01.003 Ordenados a pagar" in csv and "2.1.3.01 Salários a pagar" not in csv


def test_afastamento():
    eid, fid = S["eid"], S["fid"]
    a = requests.post(f"{BASE}/folha/empresas/{eid}/funcionarios/{fid}/afastamentos", json={"tipo": "incapacidade", "inicio": "2026-03-01"}, headers=H(), timeout=30).json()
    c = requests.get(f"{BASE}/folha/empresas/{eid}/competencias/2026-03", headers=H(), timeout=30).json()
    l = c["calculo"]["linhas"][0]
    assert l["afastado"] and l["bruto"] == 1500, l
    assert requests.get(f"{BASE}/folha/empresas/{eid}/competencias/2026-04", headers=H(), timeout=30).json()["calculo"]["linhas"][0]["bruto"] == 0
    assert requests.put(f"{BASE}/folha/empresas/{eid}/funcionarios/{fid}/afastamentos/{a['afast_id']}", params={"fim": "2026-02-01"}, headers=H(), timeout=30).status_code == 400
    assert requests.put(f"{BASE}/folha/empresas/{eid}/funcionarios/{fid}/afastamentos/{a['afast_id']}", params={"fim": "2026-03-31"}, headers=H(), timeout=30).status_code == 200
    assert requests.get(f"{BASE}/folha/empresas/{eid}/competencias/2026-04", headers=H(), timeout=30).json()["calculo"]["linhas"][0]["bruto"] == 3000
    assert requests.delete(f"{BASE}/folha/empresas/{eid}/funcionarios/{fid}/afastamentos/{a['afast_id']}", headers=H(), timeout=30).json()["ok"]


def test_recibo_envio():
    eid = S["eid"]
    seed.db.folha_links.insert_one({"token": "TEST_tok177", "office_id": S["c"]["oid"], "empresa_id": eid, "competencia": "2026-01", "tipo": "resumo", "destino": "x@example.com",
                                    "expira": __import__("datetime").datetime(2099, 1, 1), "criado_em": __import__("datetime").datetime(2026, 2, 1)})
    assert requests.get(f"{BASE}/folha/doc/TEST_tok177", timeout=30).content[:4] == b"%PDF"
    d = requests.get(f"{BASE}/folha/empresas/{eid}/competencias/2026-01/envio", headers=H(), timeout=30).json()["destinos"]
    doc = d[0]["docs"][0]
    assert d[0]["destino"] == "x@example.com" and doc["aberto_em"] and doc["aberturas"] == 1
