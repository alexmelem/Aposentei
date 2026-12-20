# Iter414: Minha empresa (renomear via /office/marca) e Portal do Funcionário com várias empresas pelo CPF
# Requer: python tests/ui_setup_iter414_empresa_portal.py setup  (dados em /tmp/iter414.json)
import json, os
import pytest, requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
if not os.path.exists('/tmp/iter414.json'):
    pytest.skip("rode ui_setup_iter414_empresa_portal.py setup", allow_module_level=True)
C = json.load(open('/tmp/iter414.json'))


def H(t):
    return {"Authorization": f"Bearer {t}", "Content-Type": "application/json"}


HO, HF2, HF1 = H(C["owner"]["token"]), H(C["func2"]["token"]), H(C["func1"]["token"])


# ---- renomear empresa (Minha empresa)
class TestMarcaNome:
    def test_get_marca_nome(self):
        r = requests.get(f"{BASE_URL}/api/office/marca", headers=HO)
        assert r.status_code == 200, r.text
        assert r.json()["nome"].startswith("TEST_")

    def test_rename_persists(self):
        r = requests.post(f"{BASE_URL}/api/office/marca", headers=HO, json={"nome": "  TEST_Empresa   Renomeada 414 "})
        assert r.status_code == 200 and r.json()["ok"] is True
        assert requests.get(f"{BASE_URL}/api/office/marca", headers=HO).json()["nome"] == "TEST_Empresa Renomeada 414"
        mine = requests.get(f"{BASE_URL}/api/offices/mine", headers=HO).json()
        assert any(m.get("name") == "TEST_Empresa Renomeada 414" for m in mine)

    def test_rename_short_rejected(self):
        r = requests.post(f"{BASE_URL}/api/office/marca", headers=HO, json={"nome": "A1"})
        assert r.status_code == 422
        assert requests.get(f"{BASE_URL}/api/office/marca", headers=HO).json()["nome"] == "TEST_Empresa Renomeada 414"

    def test_rename_too_long(self):
        assert requests.post(f"{BASE_URL}/api/office/marca", headers=HO, json={"nome": "X" * 121}).status_code == 422

    def test_rename_no_auth(self):
        assert requests.post(f"{BASE_URL}/api/office/marca", json={"nome": "TEST_Hack"}).status_code in (401, 403)

    def test_rename_by_non_member(self):
        r = requests.post(f"{BASE_URL}/api/office/marca", headers=HF2, json={"nome": "TEST_Hack"})
        assert r.status_code in (403, 404), r.text
        assert requests.get(f"{BASE_URL}/api/office/marca", headers=HO).json()["nome"] == "TEST_Empresa Renomeada 414"


# ---- portal do funcionário: CPF em várias empresas
class TestPortalVinculos:
    def test_two_companies(self):
        r = requests.get(f"{BASE_URL}/api/portal-funcionario", headers=HF2)
        assert r.status_code == 200, r.text
        d = r.json()
        ids = sorted(v["func_id"] for v in d["vinculos"])
        assert ids == sorted(C["funcs"][:2]), d
        assert {v["empresa"] for v in d["vinculos"]} == {"TEST_Alfa Comercio 414", "TEST_Beta Servicos 414"}
        assert d["aguardando"] == 0
        for v in d["vinculos"]:
            assert v["ativo"] is True and isinstance(v["contracheques"], list)

    def test_one_company(self):
        d = requests.get(f"{BASE_URL}/api/portal-funcionario", headers=HF1).json()
        assert [v["func_id"] for v in d["vinculos"]] == [C["funcs"][2]]

    def test_owner_without_cpf_link(self):
        d = requests.get(f"{BASE_URL}/api/portal-funcionario", headers=HO).json()
        assert d["vinculos"] == []

    def test_unauth(self):
        assert requests.get(f"{BASE_URL}/api/portal-funcionario").status_code == 401

    def test_cross_access_blocked(self):
        r = requests.get(f"{BASE_URL}/api/portal-funcionario/{C['funcs'][0]}/contracheque/2026-11", headers=HF1)
        assert r.status_code == 404
