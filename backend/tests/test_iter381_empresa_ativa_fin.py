# Iter381: empresa ativa escopa o Financeiro (gestao_lanc.eid; /gestao/visao e /gestao/financeiro filtram pela ativa) + CNPJ com dígito verificador.
# Requer: python tests/ui_setup_iter375.py setup (tokens em /tmp/iter375.json). Limpa só o que cria (lanc_ids e eids devolvidos).
import json
import os
from datetime import date

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def H(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def emp():
    try:
        d = json.load(open("/tmp/iter375.json"))["empresa"]
    except Exception:
        pytest.skip("rode ui_setup_iter375.py setup")
    st = {"lancs": [], "eids": []}
    yield d, st
    if st["lancs"]:
        db.gestao_lanc.delete_many({"office_id": d["office_id"], "lanc_id": {"$in": st["lancs"]}})
    if st["eids"]:
        db.office_empresas.delete_many({"office_id": d["office_id"], "eid": {"$in": st["eids"]}})
    db.office_prefs.delete_many({"office_id": d["office_id"], "user_id": d["user_id"]})


def _lanc(t, desc, valor, pago=True):
    r = requests.post(f"{API}/office/gestao/lancamentos", headers=H(t), json={"tipo": "receber", "descricao": desc, "valor": valor, "vencimento": date.today().isoformat(), "pago": pago}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["lanc_id"]


def _ativa(t, eid):
    r = requests.put(f"{API}/office/empresas/ativa", headers=H(t), json={"eid": eid}, timeout=30)
    assert r.status_code == 200 and r.json()["ativa"] == eid, r.text


def _ids_visao(t):
    r = requests.get(f"{API}/office/gestao/visao", headers=H(t), timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def _ids_fin(t):
    r = requests.get(f"{API}/office/gestao/financeiro", headers=H(t), timeout=30)
    assert r.status_code == 200, r.text
    return {x["lanc_id"] for x in r.json()["lancamentos"]}


# CNPJ: dígitos verificadores
class TestCnpj:
    def test_cnpj_dv_invalido(self, emp):
        d, _ = emp
        r = requests.post(f"{API}/office/empresas", headers=H(d["token"]), json={"nome": "TEST_dv", "cnpj": "11222333000182", "tipo": "filial"}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "EG-03"

    def test_cnpj_repetido_invalido(self, emp):
        d, _ = emp
        r = requests.post(f"{API}/office/empresas", headers=H(d["token"]), json={"nome": "TEST_rep", "cnpj": "11111111111111", "tipo": "filial"}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "EG-03"


# Escopo do financeiro pela empresa ativa
class TestEscopo:
    def test_lancamento_por_empresa(self, emp):
        d, st = emp
        t = d["token"]
        r = requests.post(f"{API}/office/empresas", headers=H(t), json={"nome": "TEST_Filial381", "cnpj": "11.222.333/0001-81", "tipo": "filial"}, timeout=30)
        assert r.status_code == 200, r.text
        fil = [e for e in r.json()["empresas"] if e["nome"] == "TEST_Filial381"][0]["eid"]
        st["eids"].append(fil)
        _ativa(t, "principal")
        a = _lanc(t, "TEST_sede381", 100.0)
        st["lancs"].append(a)
        assert db.gestao_lanc.find_one({"lanc_id": a})["eid"] == "principal"
        v = _ids_visao(t)
        assert a in {x["lanc_id"] for x in v["ultimas"]}
        saldo_sede = v["saldo"]
        # filial: não vê o da sede
        _ativa(t, fil)
        v = _ids_visao(t)
        assert a not in {x["lanc_id"] for x in v["ultimas"]} and v["saldo"] == 0
        assert a not in _ids_fin(t)
        b = _lanc(t, "TEST_fil381", 40.0)
        st["lancs"].append(b)
        assert db.gestao_lanc.find_one({"lanc_id": b})["eid"] == fil
        v = _ids_visao(t)
        assert {x["lanc_id"] for x in v["ultimas"]} == {b} and v["saldo"] == 40.0
        assert _ids_fin(t) == {b}
        # volta para a sede: só o da sede
        _ativa(t, "principal")
        v = _ids_visao(t)
        ids = {x["lanc_id"] for x in v["ultimas"]}
        assert a in ids and b not in ids and v["saldo"] == saldo_sede
        f = _ids_fin(t)
        assert a in f and b not in f

    def test_principal_inclui_legado_sem_eid(self, emp):
        d, st = emp
        t = d["token"]
        _ativa(t, "principal")
        lid = "lc_TEST381legado"
        db.gestao_lanc.insert_one({"lanc_id": lid, "office_id": d["office_id"], "tipo": "receber", "descricao": "TEST_legado", "valor": 5.0, "vencimento": date.today().isoformat(),
                                   "pago_em": date.today().isoformat(), "origem": "manual", "criado_em": __import__("datetime").datetime.utcnow(), "removido_em": None, "avisos": []})
        st["lancs"].append(lid)
        assert lid in _ids_fin(t)
        assert lid in {x["lanc_id"] for x in _ids_visao(t)["ultimas"]}

    def test_remover_filial_volta_principal(self, emp):
        d, st = emp
        t = d["token"]
        fil = st["eids"][0]
        _ativa(t, fil)
        r = requests.delete(f"{API}/office/empresas/{fil}", headers=H(t), timeout=30)
        assert r.status_code == 200 and r.json()["ativa"] == "principal"
        assert "TEST_fil381" not in {x["descricao"] for x in _ids_visao(t)["ultimas"]}
