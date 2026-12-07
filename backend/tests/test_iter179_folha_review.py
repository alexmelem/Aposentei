"""Iter 179 (revisão T1): férias atravessando meses, mês fechado congelado, rescisão, informe sem dobra, eSocial (ZIP/vários XML/CSV/sem CPF), envio do informe."""
import io
import sys
import zipfile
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
    S["o2"] = _office("contabil")
    yield
    for k in ("c", "o2"):
        o = S[k]
        for col in ("folha_empresas", "folha_funcionarios", "folha_competencias", "folha_links", "folha_eventos", "subscriptions", "offices", "office_members", "credit_grants"):
            seed.db[col].delete_many({"office_id": o["oid"]})
        seed.db.users.delete_many({"user_id": o["uid"]})


H = lambda: S["c"]["h"]
T = lambda: {"token": S["c"]["tok"]}


def _linha(comp, fid):
    c = requests.get(f"{BASE}/folha/empresas/{S['eid']}/competencias/{comp}", headers=H(), timeout=30).json()
    ls = [x for x in c["calculo"]["linhas"] if x["func_id"] == fid]
    return (ls[0] if ls else None), c


def _status(comp, st):
    r = requests.post(f"{BASE}/folha/empresas/{S['eid']}/competencias/{comp}/status", params={"status": st}, headers=H(), timeout=30)
    assert r.status_code == 200, r.text


# Setup de empresa e funcionários
def test_setup_empresa():
    eid = requests.post(f"{BASE}/folha/empresas", json={"razao": "TEST_ Revisao 179", "regime": "geral", "rat_pct": 2}, headers=H(), timeout=30).json()["empresa_id"]
    S["eid"] = eid
    mk = lambda **kw: requests.post(f"{BASE}/folha/empresas/{eid}/funcionarios", json={"admissao": "2024-01-02", **kw}, headers=H(), timeout=30).json()["func_id"]
    S["ana"] = mk(nome="TEST_ Ana", salario=3000, cpf="529.982.247-25")
    S["beto"] = mk(nome="TEST_ Beto", salario=2000, cpf="11144477735")
    S["caio"] = mk(nome="TEST_ Caio", salario=1500)
    S["duda"] = mk(nome="TEST_ Duda", salario=1800, cpf="39053344705", email="test_duda179@example.com")
    assert all(S[k] for k in ("ana", "beto", "caio", "duda"))


# Férias atravessando dois meses: 20/07 + 30 dias = até 18/08
def test_ferias_dois_meses():
    r = requests.get(f"{BASE}/folha/empresas/{S['eid']}/funcionarios/{S['ana']}/ferias", params={"inicio": "2026-07-20", "dias": 30, "pdf": "true", **T()}, timeout=30)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    jul, c = _linha("2026-07", S["ana"])
    ago, _ = _linha("2026-08", S["ana"])
    print("jul", jul["dias_ferias"], jul["bruto"], "ago", ago["dias_ferias"], ago["bruto"])
    # iter180: dias corridos reais (20 a 31/07 = 12) e as férias + 1/3 entram na base do mês (INSS, FGTS, DCTFWeb)
    assert jul["dias_ferias"] == 12 and abs(jul["bruto"] - (1800 + 1600)) < 0.02, jul
    assert ago["dias_ferias"] == 18 and abs(ago["bruto"] - (1200 + 2400)) < 0.02, ago
    assert "Férias no mês" in c["calculo"]["nota"]
    # reemitir o mesmo início não duplica a redução
    requests.get(f"{BASE}/folha/empresas/{S['eid']}/funcionarios/{S['ana']}/ferias", params={"inicio": "2026-07-20", "dias": 30, "pdf": "true", **T()}, timeout=30)
    assert _linha("2026-07", S["ana"])[0]["dias_ferias"] == 12


# Fevereiro: 10/02 + 20 dias = até 01/03 (registro do comportamento no mês comercial)
def test_ferias_fevereiro():
    requests.get(f"{BASE}/folha/empresas/{S['eid']}/funcionarios/{S['duda']}/ferias", params={"inicio": "2026-02-10", "dias": 20, "pdf": "true", **T()}, timeout=30)
    fev, _ = _linha("2026-02", S["duda"])
    mar, _ = _linha("2026-03", S["duda"])
    print("fev", fev["dias_ferias"], fev["bruto"], "mar", mar["dias_ferias"], mar["bruto"])
    assert fev["dias_ferias"] + mar["dias_ferias"] >= 20


# Mês fechado fica congelado; reabrir recalcula com as férias
def test_mes_fechado_congelado():
    _status("2026-09", "fechada")
    requests.get(f"{BASE}/folha/empresas/{S['eid']}/funcionarios/{S['beto']}/ferias", params={"inicio": "2026-09-11", "dias": 10, "pdf": "true", **T()}, timeout=30)
    l, _ = _linha("2026-09", S["beto"])
    assert l["bruto"] == 2000.0 and not l.get("dias_ferias"), l
    _status("2026-09", "aberta")
    l, _ = _linha("2026-09", S["beto"])
    assert l["dias_ferias"] == 10 and abs(l["bruto"] - (1333.33 + 888.89)) < 0.02, l
    _status("2026-09", "fechada")


# Informe: mês de férias fechado depois da emissão não soma em dobro
def test_informe_sem_dobra():
    _status("2026-07", "fechada")
    _status("2026-08", "fechada")
    fer = requests.get(f"{BASE}/folha/empresas/{S['eid']}/funcionarios/{S['ana']}/ferias", params={"inicio": "2026-07-20", "dias": 30}, headers=H(), timeout=30).json()
    trib_fer = sum(v for k, v in fer["proventos"] if not k.startswith("Abono"))
    i = requests.get(f"{BASE}/folha/empresas/{S['eid']}/funcionarios/{S['ana']}/informe", params={"ano": 2026}, headers=H(), timeout=30).json()
    jul, _ = _linha("2026-07", S["ana"])
    set_, _ = _linha("2026-09", S["ana"])
    ago, _ = _linha("2026-08", S["ana"])
    esperado = jul["bruto"] + ago["bruto"] + set_["bruto"]  # iter180: jul/ago fechados depois da emissão já trazem as férias; o recibo não soma de novo
    print("informe", i["tributaveis"], "esperado", esperado, i["meses"])
    assert abs(i["tributaveis"] - esperado) < 0.05, (i, esperado)


# Rescisão: salário 0 no mês da saída e some dos meses seguintes
def test_rescisao():
    r = requests.get(f"{BASE}/folha/empresas/{S['eid']}/funcionarios/{S['caio']}/rescisao", params={"data": "2026-10-20", "motivo": "sem_justa_causa", "pdf": "true", **T()}, timeout=30)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    l, c = _linha("2026-10", S["caio"])
    assert l["bruto"] == 0 and l["rescisao_no_mes"] and l["inss"] == 0, l
    assert "Rescisão no mês" in c["calculo"]["nota"]
    assert _linha("2026-11", S["caio"])[0] is None


def _xml(cpf, desc=None, cp=None, ns=""):
    inner = (f"<vrCpSeg>{cp}</vrCpSeg>" if cp is not None else "") + (f"<vrDescSeg>{desc}</vrDescSeg>" if desc is not None else "")
    return (f"<?xml version='1.0'?><eSocial{ns}><evtBasesTrab Id='ID1'><ideTrabalhador><cpfTrab>{cpf}</cpfTrab></ideTrabalhador><infoCp><ideEstabLot><infoCategIncid>"
            f"<infoCpCalc><tpCR>108201</tpCR>{inner}</infoCpCalc></infoCategIncid></ideEstabLot></infoCp></evtBasesTrab></eSocial>")


# eSocial: ZIP com vários XML, vrCpSeg sozinho, funcionário sem CPF, GET persistido
def test_esocial_zip():
    a, _ = _linha("2026-07", S["ana"])
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("ana.xml", _xml("52998224725", desc=a["inss"], ns=" xmlns='http://www.esocial.gov.br/schema/evt/evtBasesTrab/v_S_01_02_00'"))
        z.writestr("beto.xml", _xml("11144477735", cp="999.99"))
        z.writestr("leia.txt", "ignorar")
    r = requests.post(f"{BASE}/folha/empresas/{S['eid']}/competencias/2026-07/esocial", files={"file": ("s5001.zip", buf.getvalue(), "application/zip")}, headers=H(), timeout=30)
    assert r.status_code == 200, r.text
    d = {x["func_id"]: x for x in r.json()["linhas"]}
    assert d[S["ana"]]["ok"] and d[S["ana"]]["diferenca"] == 0
    assert d[S["beto"]]["esocial"] == 999.99 and not d[S["beto"]]["ok"] and "maior" in d[S["beto"]]["motivo"]
    assert d[S["caio"]]["motivo"] == "sem CPF no cadastro"
    assert d[S["duda"]]["motivo"] == "não veio no arquivo do eSocial"
    g = requests.get(f"{BASE}/folha/empresas/{S['eid']}/competencias/2026-07/esocial", headers=H(), timeout=30).json()
    assert g["em"] and g["diferencas"] == r.json()["diferencas"] >= 3


# eSocial: quando vrCpSeg (calculado pelo eSocial) difere de vrDescSeg (descontado), qual vale? registra o comportamento
def test_esocial_cp_vs_desc():
    r = requests.post(f"{BASE}/folha/empresas/{S['eid']}/competencias/2026-08/esocial", files={"file": ("a.xml", _xml("52998224725", desc="100.00", cp="150.00").encode(), "text/xml")}, headers=H(), timeout=30)
    ana = [x for x in r.json()["linhas"] if x["func_id"] == S["ana"]][0]
    print("esocial usado:", ana["esocial"])
    S["cp_vs_desc"] = ana["esocial"]
    assert ana["esocial"] in (100.0, 150.0)


# eSocial: CSV com vírgula, CSV vazio e sem auth
def test_esocial_csv_e_erros():
    u = f"{BASE}/folha/empresas/{S['eid']}/competencias/2026-07/esocial"
    r = requests.post(u, files={"file": ("x.csv", "cpf,inss\n111.444.777-35,\"1.234,56\"\n".encode(), "text/csv")}, headers=H(), timeout=30)
    print("csv virgula", r.status_code, r.text[:300])
    assert requests.post(u, files={"file": ("x.csv", b"cpf;inss\n", "text/csv")}, headers=H(), timeout=30).status_code == 422
    assert requests.post(u, files={"file": ("x.zip", b"PK\x03\x04lixo", "application/zip")}, headers=H(), timeout=30).status_code == 422
    assert requests.post(u, files={"file": ("x.csv", b"cpf;inss\n52998224725;10\n", "text/csv")}, timeout=30).status_code in (401, 403)
    assert requests.get(u, headers=S["o2"]["h"], timeout=30).status_code in (403, 404)


# Envio do informe: só funcionários escolhidos; link público abre o PDF e registra abertura
def test_informe_envio():
    u = f"{BASE}/folha/empresas/{S['eid']}/informes/2026/enviar"
    assert requests.post(u.replace("2026", "1999"), json={}, headers=H(), timeout=30).status_code == 400
    r = requests.post(u, json={"funcionarios": [S["duda"]]}, headers=H(), timeout=60)
    assert r.status_code == 200, r.text
    d = r.json()
    print("envio", d)
    assert d["enviados"] + d["falhas"] == 1 and d["sem_email"] == []
    lk = seed.db.folha_links.find_one({"office_id": S["c"]["oid"], "func_id": S["duda"], "tipo": "informe"})
    assert lk and lk["competencia"] == "informe-2026"
    rec = requests.get(f"{BASE}/folha/empresas/{S['eid']}/competencias/informe-2026/envio", headers=H(), timeout=30).json()["destinos"]
    assert rec[0]["docs"][0]["aberto_em"] is None
    p = requests.get(f"{BASE}/folha/doc/{lk['token']}", timeout=30)
    assert p.status_code == 200 and p.content[:4] == b"%PDF"
    rec = requests.get(f"{BASE}/folha/empresas/{S['eid']}/competencias/informe-2026/envio", headers=H(), timeout=30).json()["destinos"]
    assert rec[0]["docs"][0]["aberto_em"] and rec[0]["docs"][0]["aberturas"] == 1
    assert requests.get(f"{BASE}/folha/doc/TEST_inexistente179", timeout=30).status_code == 404
