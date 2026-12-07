# Iteration 21 retest: /triage/latest benefit_name from ai_result + /admin/clients benefit_name fallback + auth/me errors
import os, json, requests, pytest
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
S = json.load(open("/tmp/iter20_user.json"))
H = {"Authorization": f"Bearer {S['token']}"}


@pytest.fixture(scope="module")
def admin_h():
    r = requests.post(f"{API}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


# /triage/latest: non-eligible quiz triage -> benefit_name from ai_result
def test_latest_uses_ai_benefit_name():
    r = requests.get(f"{API}/triage/latest", headers=H)
    assert r.status_code == 200
    d = r.json()
    assert d["triage_id"] == S["new"]
    assert d["benefit_name"] == "Aposentadoria por Idade"
    assert d["recommended_benefit"] is None
    assert "_id" not in d


# /admin/clients: client w/o recommended_benefit shows AI benefit name
def test_admin_clients_ai_benefit(admin_h):
    rows = requests.get(f"{API}/admin/clients", headers=admin_h).json()
    me = [c for c in rows if c["user_id"] == S["user_id"]]
    assert len(me) == 1
    assert me[0]["benefit_name"] == "Aposentadoria por Idade"
    assert "_id" not in me[0] and "password_hash" not in me[0]


# auth/me with invalid token -> 401 with invalid_token detail (frontend relies on it)
def test_auth_me_invalid_token():
    r = requests.get(f"{API}/auth/me", headers={"Authorization": "Bearer bogus"})
    assert r.status_code == 401
    print(r.text)


def test_auth_me_valid():
    r = requests.get(f"{API}/auth/me", headers=H)
    assert r.status_code == 200
    assert r.json()["email"] == S["email"]


@pytest.mark.parametrize("path", ["/admin/requests", "/admin/clients", "/admin/lawyers", "/admin/finance"])
def test_admin_lists(admin_h, path):
    assert requests.get(f"{API}{path}", headers=admin_h).status_code == 200


@pytest.mark.parametrize("path", ["/triage/history", "/billing/me", "/plans"])
def test_user_endpoints(path):
    r = requests.get(f"{API}{path}", headers=H)
    print(path, r.status_code, r.text[:150])
    assert r.status_code in (200, 404)
