# Iter338: painel de clientes - editar, duplicar (com docs da ficha), apagar -> lixeira 30 dias, restaurar, purga; papel apoio
# Pré-requisito: python /app/backend/tests/ui_setup_iter336_apoio.py setup  (gera /tmp/iter336.json)
import json
import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = json.load(open("/tmp/iter336.json"))
OID = ST["owner"]["office_id"]


def H(k):
    return {"Authorization": f"Bearer {ST[k]['token']}"}


S = {}


def _doc(cid, kind, deleted=None):
    d = {"office_id": OID, "doc_id": f"ocd_TEST_{uuid.uuid4().hex[:8]}", "client_id": cid, "kind": kind, "filename": f"TEST_{kind}.pdf",
         "storage_path": "aposentei/TEST/none.pdf", "content_type": "application/pdf", "size": 10, "created_by": ST["owner"]["user_id"],
         "created_at": datetime.now(timezone.utc), "deleted_at": deleted}
    db.office_client_docs.insert_one(dict(d))
    return d["doc_id"]


@pytest.fixture(scope="module", autouse=True)
def setup_data():
    r = requests.post(f"{BASE}/office/clients", headers=H("owner"), json={"name": "TEST_Cli A", "contact": "11999990000", "situation": "novo", "analysis": "TEST_analise"}, timeout=30)
    assert r.status_code == 200, r.text
    S["a"] = r.json()["client_id"]
    r = requests.post(f"{BASE}/office/cases", headers=H("owner"), json={"client_id": S["a"], "title": "TEST_Caso A"}, timeout=30)
    assert r.status_code == 200, r.text
    S["case"] = r.json()["case_id"]
    _doc(S["a"], "rg"); _doc(S["a"], "fiscal"); _doc(S["a"], "cnis", deleted=datetime.now(timezone.utc))
    yield
    db.office_clients_lixeira.delete_many({"office_id": OID})
    db.pasta_links.delete_many({"office_id": OID})


class TestClientesCRUD:
    def test_01_edit_persists(self):
        r = requests.put(f"{BASE}/office/clients/{S['a']}", headers=H("owner"), json={"name": "TEST_Cli A Editado", "contact": "a@x.com", "situation": "em_analise"}, timeout=30)
        assert r.status_code == 200 and r.json()["ok"] is True
        g = requests.get(f"{BASE}/office/clients/{S['a']}", headers=H("owner"), timeout=30).json()
        assert (g["name"], g["contact"], g["situation"]) == ("TEST_Cli A Editado", "a@x.com", "em_analise")

    def test_02_edit_validation_and_other_office(self):
        assert requests.put(f"{BASE}/office/clients/{S['a']}", headers=H("owner"), json={"name": "A"}, timeout=30).status_code == 422
        r = requests.put(f"{BASE}/office/clients/{ST['outro']['client_id']}", headers=H("owner"), json={"name": "TEST_hack"}, timeout=30)
        assert r.status_code == 404
        assert db.office_clients.find_one({"client_id": ST["outro"]["client_id"]})["name"] == "TEST_Cliente Outro"

    def test_03_apoio_can_edit(self):
        r = requests.put(f"{BASE}/office/clients/{S['a']}", headers=H("apoio"), json={"name": "TEST_Cli A Editado", "contact": "a@x.com", "situation": "em_analise"}, timeout=30)
        print("apoio edit", r.status_code)
        assert r.status_code == 200

    def test_04_duplicate_owner(self):
        r = requests.post(f"{BASE}/office/clients/{S['a']}/duplicar", headers=H("owner"), timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["documentos"] == 2 and j["client_id"] != S["a"]
        S["dup"] = j["client_id"]
        g = requests.get(f"{BASE}/office/clients/{S['dup']}", headers=H("owner"), timeout=30).json()
        assert g["name"] == "TEST_Cli A Editado (cópia)" and g["contact"] == "a@x.com"
        assert g.get("analysis") == "TEST_analise"
        cases = requests.get(f"{BASE}/office/cases", headers=H("owner"), timeout=30).json()
        assert not [c for c in cases if c.get("client_id") == S["dup"]]
        f = requests.get(f"{BASE}/office/clients/{S['dup']}/ficha", headers=H("owner"), timeout=30)
        assert f.status_code == 200
        assert db.office_client_docs.count_documents({"office_id": OID, "client_id": S["dup"], "deleted_at": None}) == 2
        lst = [c["client_id"] for c in requests.get(f"{BASE}/office/clients", headers=H("owner"), timeout=30).json()]
        assert S["dup"] in lst

    def test_05_duplicate_apoio_no_analysis(self):
        r = requests.post(f"{BASE}/office/clients/{S['a']}/duplicar", headers=H("apoio"), timeout=30)
        assert r.status_code == 200, r.text
        S["dup2"] = r.json()["client_id"]
        assert r.json()["documentos"] == 2
        g = requests.get(f"{BASE}/office/clients/{S['dup2']}", headers=H("owner"), timeout=30).json()
        assert g.get("analysis") == ""

    def test_06_duplicate_other_office_404(self):
        assert requests.post(f"{BASE}/office/clients/{ST['outro']['client_id']}/duplicar", headers=H("owner"), timeout=30).status_code == 404

    def test_07_apoio_forbidden_delete_lixeira_restore(self):
        assert requests.delete(f"{BASE}/office/clients/{S['dup2']}", headers=H("apoio"), timeout=30).status_code == 403
        assert requests.get(f"{BASE}/office/clients/lixeira", headers=H("apoio"), timeout=30).status_code == 403
        assert requests.post(f"{BASE}/office/clients/{S['dup2']}/restaurar", headers=H("apoio"), timeout=30).status_code == 403
        assert db.office_clients.find_one({"client_id": S["dup2"]}) is not None

    def test_08_delete_moves_to_lixeira(self):
        pl = requests.post(f"{BASE}/office/clients/{S['a']}/pasta/links", headers=H("owner"), json={"dias": 5, "so_fiscal": False}, timeout=30)
        S["pasta"] = pl.json().get("token") if pl.status_code == 200 else None
        r = requests.delete(f"{BASE}/office/clients/{S['a']}", headers=H("owner"), timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["casos"] == 1 and r.json()["dias"] == 30
        assert S["a"] not in [c["client_id"] for c in requests.get(f"{BASE}/office/clients", headers=H("owner"), timeout=30).json()]
        assert S["case"] not in [c["case_id"] for c in requests.get(f"{BASE}/office/cases", headers=H("owner"), timeout=30).json()]
        p = requests.get(f"{BASE}/office/painel-clientes", headers=H("owner"), timeout=60)
        assert p.status_code == 200
        assert S["a"] not in json.dumps(p.json())
        assert requests.get(f"{BASE}/office/clients/{S['a']}", headers=H("owner"), timeout=30).status_code == 404

    def test_09_lixeira_lists(self):
        r = requests.get(f"{BASE}/office/clients/lixeira", headers=H("owner"), timeout=30)
        assert r.status_code == 200
        it = [x for x in r.json() if x["client_id"] == S["a"]]
        assert len(it) == 1 and it[0]["casos"] == 1 and it[0]["name"] == "TEST_Cli A Editado"
        a = datetime.fromisoformat(it[0]["apagado_em"]); b = datetime.fromisoformat(it[0]["apaga_de_vez_em"])
        assert b - a == timedelta(days=30)

    def test_10_pasta_link_after_delete(self):
        if not S.get("pasta"):
            pytest.skip("pasta link não criado")
        r = requests.get(f"{BASE}/pasta/p/{S['pasta']}", timeout=30)
        print("pasta link after delete:", r.status_code, "TEST_rg.pdf" in r.text)
        assert r.status_code == 404 or "TEST_rg.pdf" not in r.text, "link público ainda mostra documentos do cliente na lixeira"

    def test_11_other_office_cannot_restore(self):
        assert requests.post(f"{BASE}/office/clients/{S['a']}/restaurar", headers=H("outro"), timeout=30).status_code == 404
        assert S["a"] not in json.dumps(requests.get(f"{BASE}/office/clients/lixeira", headers=H("outro"), timeout=30).json())

    def test_12_restore(self):
        r = requests.post(f"{BASE}/office/clients/{S['a']}/restaurar", headers=H("owner"), timeout=30)
        assert r.status_code == 200 and r.json()["casos"] == 1
        g = requests.get(f"{BASE}/office/clients/{S['a']}", headers=H("owner"), timeout=30)
        assert g.status_code == 200 and g.json()["name"] == "TEST_Cli A Editado" and g.json().get("analysis") == "TEST_analise"
        assert S["case"] in [c["case_id"] for c in requests.get(f"{BASE}/office/cases", headers=H("owner"), timeout=30).json()]
        assert db.office_client_docs.count_documents({"office_id": OID, "client_id": S["a"], "deleted_at": None}) == 2
        assert S["a"] not in json.dumps(requests.get(f"{BASE}/office/clients/lixeira", headers=H("owner"), timeout=30).json())
        assert requests.post(f"{BASE}/office/clients/{S['a']}/restaurar", headers=H("owner"), timeout=30).status_code == 404

    def test_13_purge_after_30_days(self):
        cid = f"oc_TEST_{uuid.uuid4().hex[:8]}"
        old = datetime.now(timezone.utc) - timedelta(days=31)
        db.office_clients_lixeira.insert_one({"office_id": OID, "client_id": cid, "name": "TEST_velho", "contact": "", "casos": [], "deleted_at": old, "created_at": old})
        _doc(cid, "rg")
        r = requests.get(f"{BASE}/office/clients/lixeira", headers=H("owner"), timeout=30)
        assert r.status_code == 200 and cid not in json.dumps(r.json())
        assert db.office_clients_lixeira.find_one({"client_id": cid}) is None
        assert db.office_client_docs.count_documents({"client_id": cid}) == 0

    def test_14_delete_missing_404(self):
        assert requests.delete(f"{BASE}/office/clients/oc_TEST_naoexiste", headers=H("owner"), timeout=30).status_code == 404
        assert requests.delete(f"{BASE}/office/clients/{ST['outro']['client_id']}", headers=H("owner"), timeout=30).status_code == 404

    def test_15_unauth(self):
        assert requests.get(f"{BASE}/office/clients/lixeira", timeout=30).status_code in (401, 403)
        assert requests.delete(f"{BASE}/office/clients/{S['a']}", timeout=30).status_code in (401, 403)
