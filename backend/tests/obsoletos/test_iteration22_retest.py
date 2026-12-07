# Iteration 22 retest: /triage/latest 'eligible' flag + regression on auth/admin/user endpoints
import os, json, requests, pytest
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
S = json.load(open("/tmp/iter22_user.json"))
H = {"Authorization": f"Bearer {S['token']}"}


@pytest.fixture(scope="module")
def admin_h():
    r = requests.post(f"{API}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def client_h():
    r = requests.post(f"{API}/auth/login", json={"email": "teste@inssfacil.com", "password": "teste123"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


# non-eligible triage -> eligible False
def test_latest_not_eligible():
    r = requests.get(f"{API}/triage/latest", headers=H)
    assert r.status_code == 200
    d = r.json()
    assert d["triage_id"] == S["tid"]
    assert d["eligible"] is False and isinstance(d["eligible"], bool)
    assert d["benefit_name"] == "Aposentadoria por Idade"
    assert d["recommended_benefit"] is None
    assert "_id" not in d


# eligible client -> eligible True
def test_latest_eligible_client(client_h):
    r = requests.get(f"{API}/triage/latest", headers=client_h)
    assert r.status_code == 200
    d = r.json()
    print(d)
    assert d is not None
    assert d["eligible"] is True
    assert d["recommended_benefit"]
    assert d["benefit_name"]


def test_latest_unauth():
    assert requests.get(f"{API}/triage/latest").status_code == 401


def test_auth_me_invalid_token():
    r = requests.get(f"{API}/auth/me", headers={"Authorization": "Bearer bogus"})
    assert r.status_code == 401
    assert "invalid_token" in r.text


def test_client_login_me(client_h):
    r = requests.get(f"{API}/auth/me", headers=client_h)
    assert r.status_code == 200 and r.json()["email"] == "teste@inssfacil.com"


@pytest.mark.parametrize("path", ["/admin/requests", "/admin/clients", "/admin/lawyers", "/admin/finance"])
def test_admin_lists(admin_h, path):
    assert requests.get(f"{API}{path}", headers=admin_h).status_code == 200


@pytest.mark.parametrize("path", ["/triage/history", "/billing", "/plan-options", "/adhesion"])
def test_client_endpoints(client_h, path):
    r = requests.get(f"{API}{path}", headers=client_h)
    print(path, r.status_code, r.text[:150])
    assert r.status_code == 200
