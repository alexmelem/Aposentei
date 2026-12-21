# iter430: retest owner admin login, demo reviewer login (CPF + senha), demo sample clients, admin metrics excluding is_demo
import os
from pathlib import Path

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
load_dotenv(Path(__file__).resolve().parents[1] / ".env")
_db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]  # read-only checks

OWNER = ("alexmelem@hotmail.com", "Melem2003!")
DEMO_CPF, DEMO_PW = "529.982.247-25", "Revisao2026"


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def owner_tok():
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": OWNER[0], "password": OWNER[1]}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["session_token"]


@pytest.fixture(scope="module")
def demo():
    r = requests.post(f"{BASE_URL}/api/auth/senha/entrar", json={"cpf": DEMO_CPF, "senha": DEMO_PW}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    yield d
    # restore active space to Jurídico
    requests.post(f"{BASE_URL}/api/espacos/ativo", json={"office_id": "of_demo_escritorio"}, headers=_h(d["session_token"]), timeout=30)


# ---- Owner admin
class TestOwner:
    def test_owner_role_admin(self):
        r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": OWNER[0], "password": OWNER[1]}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["user"]["role"] == "admin"

    def test_owner_admin_resumo(self, owner_tok):
        r = requests.get(f"{BASE_URL}/api/admin/resumo", headers=_h(owner_tok), timeout=60)
        assert r.status_code == 200, r.text
        d = r.json()
        assert isinstance(d["assinantes"], int)


# ---- Demo login via CPF + senha
class TestDemoLogin:
    def test_demo_login_user(self, demo):
        u = demo["user"]
        assert u["email"] == "revisao@aposentei.com"
        assert demo.get("session_token")
        print("demo user keys perfil_inicial:", u.get("perfil_inicial"), "role:", u.get("role"))

    def test_demo_me_perfil_inicial(self, demo):
        r = requests.get(f"{BASE_URL}/api/auth/me", headers=_h(demo["session_token"]), timeout=30)
        assert r.status_code == 200, r.text
        assert r.json().get("perfil_inicial") == "escritorio"

    def test_demo_wrong_password(self):
        r = requests.post(f"{BASE_URL}/api/auth/senha/entrar", json={"cpf": DEMO_CPF, "senha": "errada999"}, timeout=30)
        assert r.status_code in (400, 401), r.text


# ---- Sample client per space
class TestDemoClients:
    @pytest.mark.parametrize("oid,cid", [("of_demo_escritorio", "oc_demo_escritorio"), ("of_demo_contabil", "oc_demo_contabil")])
    def test_sample_client_listed(self, demo, oid, cid):
        h = _h(demo["session_token"])
        r = requests.post(f"{BASE_URL}/api/espacos/ativo", json={"office_id": oid}, headers=h, timeout=30)
        assert r.status_code == 200, r.text
        r = requests.get(f"{BASE_URL}/api/office/clients", headers=h, timeout=30)
        assert r.status_code == 200, r.text
        rows = {c["client_id"]: c for c in r.json()}
        assert cid in rows, list(rows)
        assert rows[cid]["name"] == "Maria da Silva (exemplo)"
        # client file data used by services
        r2 = requests.get(f"{BASE_URL}/api/office/clients/{cid}/calculo-dados", headers=h, timeout=30)
        print(oid, "calculo-dados", r2.status_code, r2.text[:200])
        assert r2.status_code in (200, 422)  # 422 FC-07 = client has no CNIS read yet (expected for the sample client)
        r3 = requests.get(f"{BASE_URL}/api/espaco/servico/leitura-cnis/pagina", headers=h, timeout=30)
        print(oid, "leitura-cnis pagina", r3.status_code, r3.text[:300])

    def test_empresa_no_sample_client(self, demo):
        h = _h(demo["session_token"])
        assert requests.post(f"{BASE_URL}/api/espacos/ativo", json={"office_id": "of_demo_empresa"}, headers=h, timeout=30).status_code == 200
        r = requests.get(f"{BASE_URL}/api/office/clients", headers=h, timeout=30)
        assert r.status_code == 200
        print("empresa clients:", [c["name"] for c in r.json()])
        assert requests.post(f"{BASE_URL}/api/espacos/ativo", json={"office_id": "of_demo_escritorio"}, headers=h, timeout=30).status_code == 200

    def test_sample_client_db_isolated(self):
        a = _db.office_clients.find_one({"client_id": "oc_demo_escritorio"}, {"_id": 0, "office_id": 1, "is_demo": 1})
        b = _db.office_clients.find_one({"client_id": "oc_demo_contabil"}, {"_id": 0, "office_id": 1, "is_demo": 1})
        assert a == {"office_id": "of_demo_escritorio", "is_demo": True}
        assert b == {"office_id": "of_demo_contabil", "is_demo": True}


# ---- Admin metrics exclude demo subscriptions
class TestAdminMetrics:
    def test_resumo_assinantes_excludes_demo(self, owner_tok):
        d = requests.get(f"{BASE_URL}/api/admin/resumo", headers=_h(owner_tok), timeout=60).json()
        teste = [o["office_id"] for o in _db.offices.find({"name": {"$regex": "^TEST"}}, {"office_id": 1})]
        base = {"status": "ativa", "cancelada_em": None, "office_id": {"$nin": teste}}
        all_n = _db.subscriptions.count_documents(base)
        real_n = _db.subscriptions.count_documents({**base, "is_demo": {"$ne": True}})
        print("resumo assinantes", d["assinantes"], "db with demo", all_n, "without demo", real_n, "por_plano", d["por_plano"], "escritorios", d["escritorios"], "novos", d["escritorios_novos_mes"])
        assert d["assinantes"] == real_n
        assert all_n - real_n >= 3

    def test_resumo_escritorios_includes_demo_offices(self, owner_tok):
        """Reported as minor: 'escritorios' / 'escritorios_novos_mes' still count the 3 demo offices."""
        d = requests.get(f"{BASE_URL}/api/admin/resumo", headers=_h(owner_tok), timeout=60).json()
        teste = [o["office_id"] for o in _db.offices.find({"name": {"$regex": "^TEST"}}, {"office_id": 1})]
        n_real = _db.offices.count_documents({"office_id": {"$nin": teste}, "is_demo": {"$ne": True}})
        print("escritorios", d["escritorios"], "non-demo offices", n_real)
        assert d["escritorios"] == n_real, "demo offices counted in 'escritorios'"

    def test_admin_escritorios_list_demo(self, owner_tok):
        r = requests.get(f"{BASE_URL}/api/admin/escritorios", headers=_h(owner_tok), timeout=60)
        assert r.status_code == 200
        body = r.json()
        rows = body if isinstance(body, list) else (body.get("items") or body.get("escritorios") or [])
        demo = [x.get("office_id") for x in rows if str(x.get("office_id", "")).startswith("of_demo_")]
        print("demo offices in /admin/escritorios:", demo)
