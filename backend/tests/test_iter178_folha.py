"""Iter 178: mês de férias/rescisão sem contar duas vezes, conferência do INSS com o eSocial, envio do informe e retorno do afastado."""
import sys
from datetime import date, timedelta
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


H = lambda: S["c"]["h"]
T = lambda: {"token": S["c"]["tok"]}


def test_ferias_e_rescisao_no_mes():
    eid = requests.post(f"{BASE}/folha/empresas", json={"razao": "TEST_ Ótica", "regime": "geral", "rat_pct": 2}, headers=H(), timeout=30).json()["empresa_id"]
    S["eid"] = eid
    fid = requests.post(f"{BASE}/folha/empresas/{eid}/funcionarios", json={"nome": "TEST_ Ana", "admissao": "2024-01-02", "salario": 3000, "cpf": "52998224725"}, headers=H(), timeout=30).json()["func_id"]
    fid2 = requests.post(f"{BASE}/folha/empresas/{eid}/funcionarios", json={"nome": "TEST_ Beto", "admissao": "2024-01-02", "salario": 2000, "cpf": "11144477735"}, headers=H(), timeout=30).json()["func_id"]
    S["fid"], S["fid2"] = fid, fid2
    u = f"{BASE}/folha/empresas/{eid}/funcionarios/{fid}/ferias"
    assert requests.get(u, params={"inicio": "2026-03-11", "dias": 20, "pdf": "true", **T()}, timeout=30).status_code == 200
    c = requests.get(f"{BASE}/folha/empresas/{eid}/competencias/2026-03", headers=H(), timeout=30).json()
    l = [x for x in c["calculo"]["linhas"] if x["func_id"] == fid][0]
    assert l["dias_ferias"] == 20 and abs(l["bruto"] - (1000 + 2666.67)) < 0.02, l  # férias + 1/3 na base do mês
    assert "Férias no mês" in c["calculo"]["nota"]
    r = requests.get(f"{BASE}/folha/empresas/{eid}/funcionarios/{fid2}/rescisao", params={"data": "2026-04-15", "motivo": "pedido", "pdf": "true", **T()}, timeout=30)
    assert r.status_code == 200
    c = requests.get(f"{BASE}/folha/empresas/{eid}/competencias/2026-04", headers=H(), timeout=30).json()
    l2 = [x for x in c["calculo"]["linhas"] if x["func_id"] == fid2][0]
    assert l2["bruto"] == 0 and l2["rescisao_no_mes"], l2


def test_esocial_xml():
    eid = S["eid"]
    xml = ("<eSocial><evtBasesTrab Id='1'><ideTrabalhador><cpfTrab>52998224725</cpfTrab></ideTrabalhador><infoCp><ideEstabLot><infoCategIncid><infoCpCalc><tpCR>108201</tpCR>"
           "<vrCpSeg>81.08</vrCpSeg><vrDescSeg>81.08</vrDescSeg></infoCpCalc></infoCategIncid></ideEstabLot></infoCp></evtBasesTrab></eSocial>"
           "<eSocial><evtBasesTrab Id='2'><ideTrabalhador><cpfTrab>99999999999</cpfTrab></ideTrabalhador><infoCpCalc><vrDescSeg>10,00</vrDescSeg></infoCpCalc></evtBasesTrab></eSocial>")
    r = requests.post(f"{BASE}/folha/empresas/{eid}/competencias/2026-03/esocial", files={"file": ("s5001.xml", xml.encode(), "text/xml")}, headers=H(), timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    ana = [x for x in d["linhas"] if x["func_id"] == S["fid"]][0]
    assert ana["esocial"] == 81.08 and ana["app"] != 81.08 and not ana["ok"]
    assert d["fora_da_folha"] == [{"cpf": "99999999999", "esocial": 10.0}]
    assert requests.get(f"{BASE}/folha/empresas/{eid}/competencias/2026-03/esocial", headers=H(), timeout=30).json()["diferencas"] >= 2
    r = requests.post(f"{BASE}/folha/empresas/{eid}/competencias/2026-03/esocial", files={"file": ("x.csv", b"cpf;inss\n529.982.247-25;75,00\n", "text/csv")}, headers=H(), timeout=30)
    assert [x for x in r.json()["linhas"] if x["func_id"] == S["fid"]][0]["esocial"] == 75.0
    r = requests.post(f"{BASE}/folha/empresas/{eid}/competencias/2026-03/esocial", files={"file": ("x.txt", b"nada aqui", "text/plain")}, headers=H(), timeout=30)
    assert r.status_code == 422


def test_informe_envio_sem_email():
    r = requests.post(f"{BASE}/folha/empresas/{S['eid']}/informes/2026/enviar", json={}, headers=H(), timeout=30)
    assert r.status_code == 200 and r.json()["enviados"] == 0 and "TEST_ Ana" in r.json()["sem_email"], r.text


def test_informe_link_publico():
    seed.db.folha_links.insert_one({"token": "TEST_inf178", "office_id": S["c"]["oid"], "empresa_id": S["eid"], "competencia": "informe-2026", "tipo": "informe", "func_id": S["fid"],
                                    "destino": "ana@example.com", "expira": __import__("datetime").datetime(2099, 1, 1), "criado_em": __import__("datetime").datetime(2027, 2, 1)})
    assert requests.get(f"{BASE}/folha/doc/TEST_inf178", timeout=30).content[:4] == b"%PDF"
    d = requests.get(f"{BASE}/folha/empresas/{S['eid']}/competencias/informe-2026/envio", headers=H(), timeout=30).json()["destinos"]
    assert d[0]["docs"][0]["aberto_em"]


def test_retorno_no_painel():
    hoje = date.today()
    requests.post(f"{BASE}/folha/empresas/{S['eid']}/funcionarios/{S['fid']}/afastamentos",
                  json={"tipo": "incapacidade", "inicio": (hoje - timedelta(days=40)).isoformat(), "fim": (hoje + timedelta(days=3)).isoformat()}, headers=H(), timeout=30)
    a = [x for x in requests.get(f"{BASE}/folha/painel", headers=H(), timeout=30).json()["afastados"] if x["func_id"] == S["fid"]][0]
    assert a["dias_para_retorno"] == 4, a


def test_rescisao_nas_guias_do_mes():
    """iter182: as verbas do termo emitido entram no INSS, IRRF e FGTS do mês; multa na guia rescisória."""
    eid, fid2 = S["eid"], S["fid2"]
    c = requests.get(f"{BASE}/folha/empresas/{eid}/competencias/2026-04", headers=H(), timeout=30).json()["calculo"]
    t = c["totais"]
    assert t["rescisao_base"] > 0 and t["fgts"] >= round(t["rescisao_base"] * .08, 2) - 0.02, t
    assert "verbas do termo somadas" in c["nota"]
