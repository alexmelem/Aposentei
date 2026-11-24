# BPC family group (Lei 8.742 art.20 §1º/§14) - /api/bpc-family + admin client detail
import os
import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/")
CLIENT = ("teste@inssfacil.com", "teste123")
ADMIN = ("equipe@inssfacil.com", "EquipeINSS2026")
CLIENT_ID = "user_8d064c01ccbb"


def _login(email, pw):
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw}, timeout=20)
    if r.status_code != 200:
        pytest.skip(f"login failed {email}: {r.status_code}")
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {r.json()['session_token']}", "Content-Type": "application/json"})
    return s


@pytest.fixture(scope="module")
def client():
    s = _login(*CLIENT)
    orig = s.get(f"{BASE_URL}/api/bpc-family", timeout=20).json().get("family")
    yield s
    # restore the test user's original family
    if orig:
        s.put(f"{BASE_URL}/api/bpc-family", json={"own_income": orig["own_income"], "members": [
            {"name": m["name"], "relation": m["relation"], "income": m["income"], "min_benefit": m.get("min_benefit", False)} for m in orig["members"]]}, timeout=20)


@pytest.fixture(scope="module")
def admin():
    return _login(*ADMIN)


def _put(s, payload):
    return s.put(f"{BASE_URL}/api/bpc-family", json=payload, timeout=20)


# Auth guard
def test_requires_auth():
    assert requests.get(f"{BASE_URL}/api/bpc-family", timeout=20).status_code == 401


# GET relations
def test_get_relations(client):
    d = client.get(f"{BASE_URL}/api/bpc-family", timeout=20).json()
    assert len(d["relations"]) == 15
    keys = {r["key"] for r in d["relations"]}
    assert {"conjuge", "filho", "genro_nora", "outro", "neto"} <= keys
    assert next(r for r in d["relations"] if r["key"] == "conjuge")["in_group"] is True
    assert next(r for r in d["relations"] if r["key"] == "genro_nora")["in_group"] is False


# Exclusion case -> needs_legal exclusao, persisted
def test_exclusao(client):
    r = _put(client, {"own_income": 0, "members": [
        {"name": "TEST_Ana", "relation": "filho", "civil": "solteiro", "income": 0},
        {"name": "TEST_Joao", "relation": "genro_nora", "civil": "casado", "income": 2000}]})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["limit"] == 405.25 and d["salario_minimo"] == 1621
    assert d["per_capita"] == 0 and d["counted_n"] == 2
    assert d["per_capita_all"] == round(2000 / 3, 2) and d["all_n"] == 3
    assert d["within_limit"] is True and d["needs_legal"] is True and d["legal_reason"] == "exclusao"
    assert d["members"][1]["counted"] is False and "Genro" in d["members"][1]["reason"]
    assert d["excluded_count"] == 1
    g = client.get(f"{BASE_URL}/api/bpc-family", timeout=20).json()["family"]
    assert [m["name"] for m in g["members"]] == ["TEST_Ana", "TEST_Joao"] and g["legal_reason"] == "exclusao"


# §14: spouse with min benefit stays out
def test_conjuge_min_benefit(client):
    d = _put(client, {"own_income": 0, "members": [{"name": "TEST_Rosa", "relation": "conjuge", "civil": "casado", "income": 1621, "min_benefit": True}]}).json()
    m = d["members"][0]
    assert m["counted"] is False and "§14" in m["reason"]
    assert d["per_capita"] == 0 and d["counted_n"] == 1
    # without min_benefit she counts
    d2 = _put(client, {"own_income": 0, "members": [{"name": "TEST_Rosa", "relation": "conjuge", "civil": "casado", "income": 1621, "min_benefit": False}]}).json()
    assert d2["members"][0]["counted"] is True and d2["per_capita"] == 810.5
    # 810.50 == 1/2 SM exactly -> flexibilizacao boundary (<=)
    assert d2["within_limit"] is False and d2["legal_reason"] == "flexibilizacao"
    d3 = _put(client, {"own_income": 100, "members": [{"name": "TEST_Rosa", "relation": "conjuge", "civil": "casado", "income": 1621}]}).json()
    assert d3["per_capita"] == 860.5 and d3["legal_reason"] is None and d3["needs_legal"] is False


# Flexibilization: between 1/4 and 1/2 SM
def test_flexibilizacao(client):
    d = _put(client, {"own_income": 0, "members": [{"name": "TEST_Pai", "relation": "pai_mae", "civil": "casado", "income": 1200}]}).json()
    assert d["per_capita"] == 600 and d["within_limit"] is False
    assert d["needs_legal"] is True and d["legal_reason"] == "flexibilizacao"


# Within limit, nobody excluded -> no legal
def test_within_no_legal(client):
    d = _put(client, {"own_income": 300, "members": [{"name": "TEST_Filho", "relation": "filho", "civil": "solteiro", "income": 400.5}]}).json()
    assert d["per_capita"] == 350.25 and d["within_limit"] is True and d["needs_legal"] is False and d["legal_reason"] is None


# Validation
@pytest.mark.parametrize("member", [
    {"name": "TEST_X", "relation": "invalida", "income": 0},
    {"name": "   ", "relation": "conjuge", "civil": "casado", "income": 0},
    {"name": "", "relation": "conjuge", "civil": "casado", "income": 0},
])
def test_invalid(client, member):
    r = _put(client, {"own_income": 0, "members": [member]})
    assert r.status_code == 400 and r.json().get("detail") == "dados_invalidos"


def test_negative_income_clamped(client):
    d = _put(client, {"own_income": -50, "members": [{"name": "TEST_N", "relation": "pai_mae", "civil": "casado", "income": -10}]}).json()
    assert d["own_income"] == 0 and d["members"][0]["income"] == 0


def test_too_many(client):
    r = _put(client, {"own_income": 0, "members": [{"name": f"TEST_{i}", "relation": "outro", "civil": "solteiro", "income": 0} for i in range(31)]})
    assert r.status_code == 400


# Admin view of client family
def test_admin_detail(client, admin):
    _put(client, {"own_income": 0, "members": [
        {"name": "TEST_Ana", "relation": "filho", "civil": "solteiro", "income": 0},
        {"name": "TEST_Joao", "relation": "genro_nora", "civil": "casado", "income": 2000}]})
    d = admin.get(f"{BASE_URL}/api/admin/clients/{CLIENT_ID}", timeout=30).json()
    f = d["bpc_family"]
    assert f and f["legal_reason"] == "exclusao" and f["members"][1]["counted"] is False


def test_client_cannot_access_admin(client):
    assert client.get(f"{BASE_URL}/api/admin/clients/{CLIENT_ID}", timeout=20).status_code in (401, 403)
