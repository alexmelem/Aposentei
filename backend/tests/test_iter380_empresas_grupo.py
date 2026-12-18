# Iter380: Perfil Empresa - grupo econômico (GET/POST/DELETE /api/office/empresas, PUT /ativa, GET /resumo) + gate por perfil.
# Requer: python tests/ui_setup_iter375.py setup (tokens em /tmp/iter375.json). Limpa só o que cria (office_empresas/office_prefs por eid/office).
import json
import os
import uuid

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


def _st():
    try:
        return json.load(open("/tmp/iter375.json"))
    except Exception:
        pytest.skip("rode ui_setup_iter375.py setup")


def H(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


@pytest.fixture(scope="module")
def emp():
    d = _st()["empresa"]
    yield d
    db.office_empresas.delete_many({"office_id": d["office_id"]})
    db.office_prefs.delete_many({"office_id": d["office_id"], "user_id": d["user_id"]})


@pytest.fixture(scope="module")
def adv_tok():
    r = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if r.status_code != 200:
        pytest.skip("login advocacia falhou")
    return r.json()["session_token"]


# gate: só perfil empresa
class TestGate:
    def test_sem_auth_401(self):
        assert requests.get(f"{API}/office/empresas", timeout=30).status_code == 401

    def test_contabil_403(self):
        t = _st()["contabil"]["token"]
        for m, p, b in (("GET", "/office/empresas", None), ("POST", "/office/empresas", {"nome": "TEST_x"}), ("PUT", "/office/empresas/ativa", {"eid": "principal"}), ("GET", "/office/empresas/resumo", None), ("DELETE", "/office/empresas/em_x", None)):
            r = requests.request(m, f"{API}{p}", headers=H(t), json=b, timeout=30)
            assert r.status_code == 403, (m, p, r.status_code)
            assert r.json()["detail"]["codigo"] == "EG-01"

    def test_advocacia_403(self, adv_tok):
        r = requests.get(f"{API}/office/empresas", headers=H(adv_tok), timeout=30)
        assert r.status_code == 403 and r.json()["detail"]["codigo"] == "EG-01"


# CRUD + troca + resumo
class TestEmpresas:
    def test_lista_inicial_principal(self, emp):
        r = requests.get(f"{API}/office/empresas", headers=H(emp["token"]), timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["ativa"] == "principal"
        assert d["empresas"][0]["eid"] == "principal" and d["empresas"][0]["principal"] is True and d["empresas"][0]["tipo"] == "matriz"
        assert "_id" not in d["empresas"][0]

    def test_validacoes(self, emp):
        t = emp["token"]
        r = requests.post(f"{API}/office/empresas", headers=H(t), json={"nome": "TEST_bad", "cnpj": "123", "tipo": "filial"}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "EG-03"
        r = requests.post(f"{API}/office/empresas", headers=H(t), json={"nome": "T", "tipo": "filial"}, timeout=30)
        assert r.status_code == 422
        r = requests.post(f"{API}/office/empresas", headers=H(t), json={"nome": "TEST_tipo", "tipo": "xx"}, timeout=30)
        assert r.status_code == 422

    def test_fluxo_completo(self, emp):
        t = emp["token"]
        cnpj = "11222333000181"
        r = requests.post(f"{API}/office/empresas", headers=H(t), json={"nome": "TEST_Filial SP", "cnpj": "11.222.333/0001-81", "tipo": "filial"}, timeout=30)
        assert r.status_code == 200, r.text
        lst = r.json()["empresas"]
        f = [e for e in lst if e["nome"] == "TEST_Filial SP"][0]
        assert f["cnpj"] == cnpj and f["tipo"] == "filial" and f["eid"].startswith("em_") and "office_id" not in f
        # duplicado
        r = requests.post(f"{API}/office/empresas", headers=H(t), json={"nome": "TEST_dup", "cnpj": cnpj, "tipo": "grupo"}, timeout=30)
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "EG-05"
        # grupo sem cnpj
        r = requests.post(f"{API}/office/empresas", headers=H(t), json={"nome": "TEST_Grupo", "tipo": "grupo"}, timeout=30)
        assert r.status_code == 200
        g = [e for e in r.json()["empresas"] if e["nome"] == "TEST_Grupo"][0]
        # ativa
        r = requests.put(f"{API}/office/empresas/ativa", headers=H(t), json={"eid": f["eid"]}, timeout=30)
        assert r.status_code == 200 and r.json()["ativa"] == f["eid"]
        assert requests.get(f"{API}/office/empresas", headers=H(t), timeout=30).json()["ativa"] == f["eid"]
        r = requests.put(f"{API}/office/empresas/ativa", headers=H(t), json={"eid": "em_naoexiste"}, timeout=30)
        assert r.status_code == 404 and r.json()["detail"]["codigo"] == "EG-06"
        # resumo
        r = requests.get(f"{API}/office/empresas/resumo", headers=H(t), timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert len(d["itens"]) == 3 and d["total_notas"] == sum(i["notas"] for i in d["itens"])
        assert all(isinstance(i["faturado"], (int, float)) for i in d["itens"]) and "/" in d["mes"]
        # remover a ativa -> volta para principal
        r = requests.delete(f"{API}/office/empresas/{f['eid']}", headers=H(t), timeout=30)
        assert r.status_code == 200 and r.json()["ativa"] == "principal"
        assert f["eid"] not in [e["eid"] for e in r.json()["empresas"]]
        r = requests.delete(f"{API}/office/empresas/{f['eid']}", headers=H(t), timeout=30)
        assert r.status_code == 404
        r = requests.delete(f"{API}/office/empresas/principal", headers=H(t), timeout=30)
        assert r.status_code == 404
        # re-incluir o mesmo cnpj depois de removido é permitido
        r = requests.post(f"{API}/office/empresas", headers=H(t), json={"nome": "TEST_Filial SP2", "cnpj": cnpj, "tipo": "filial"}, timeout=30)
        assert r.status_code == 200
        requests.delete(f"{API}/office/empresas/{g['eid']}", headers=H(t), timeout=30)

    def test_resumo_soma_notas(self, emp):
        t = emp["token"]
        r = requests.post(f"{API}/office/empresas", headers=H(t), json={"nome": "TEST_Soma", "cnpj": "45997418000153", "tipo": "grupo"}, timeout=30)
        assert r.status_code == 200
        from datetime import datetime, timezone
        nid = f"nf_TEST_{uuid.uuid4().hex[:8]}"
        db.nfse_notas.insert_one({"nf_id": nid, "office_id": emp["office_id"], "cnpj": "45.997.418/0001-53", "valor": 150.5, "status": "autorizada", "criado_em": datetime.now(timezone.utc)})
        try:
            d = requests.get(f"{API}/office/empresas/resumo", headers=H(t), timeout=30).json()
            it = [i for i in d["itens"] if i["nome"] == "TEST_Soma"][0]
            assert it["notas"] == 1 and it["faturado"] == 150.5
            assert d["total_faturado"] >= 150.5
        finally:
            db.nfse_notas.delete_one({"nf_id": nid})

    def test_limite_30(self, emp):
        t = emp["token"]
        n = len(requests.get(f"{API}/office/empresas", headers=H(t), timeout=30).json()["empresas"])
        for i in range(30 - n):
            assert requests.post(f"{API}/office/empresas", headers=H(t), json={"nome": f"TEST_L{i}", "tipo": "filial"}, timeout=30).status_code == 200
        r = requests.post(f"{API}/office/empresas", headers=H(t), json={"nome": "TEST_L31", "tipo": "filial"}, timeout=30)
        assert r.status_code == 422 and r.json()["detail"]["codigo"] == "EG-04"
        db.office_empresas.delete_many({"office_id": emp["office_id"], "nome": {"$regex": "^TEST_L"}})
