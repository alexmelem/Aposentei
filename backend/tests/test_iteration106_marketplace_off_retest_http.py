"""Iteration 106: retest of iter105 leaks — marketplace routes 410, auth/profiles without doctor/lawyer, new scope still 200."""
import os

import pytest
import requests

_fe = dict(l.strip().split("=", 1) for l in open("/app/frontend/.env") if "=" in l and not l.startswith("#"))
BASE = (os.environ.get("EXPO_BACKEND_URL") or _fe["EXPO_PUBLIC_BACKEND_URL"]).strip('"').rstrip("/") + "/api"
S = {}


def _login(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    S["cliente"] = _login("teste@inssfacil.com", "teste123")
    S["admin"] = _login("equipe@inssfacil.com", "EquipeINSS2026")
    S["desat"] = _login("test_owner_desat@exemplo.com", "Teste123!")
    S["lawyer"] = _login("advogado@aposentei.com", "Advogado2026")
    S["doctor"] = _login("medico@aposentei.com", "Medico2026")
    yield


# --- Marketplace: every leak from iter105 must answer 410 marketplace_encerrado (no write side effects)
LEAKS = [
    ("POST", "/legal-meetings", "cliente", {"lawyer_id": "lw_carlos_mendes"}),
    ("GET", "/legal-meetings/options", "cliente", None),
    ("POST", "/legal-meetings/x/choose", "cliente", {}),
    ("POST", "/legal-meetings/x/cancel", "cliente", {}),
    ("GET", "/meeting-eligibility", "cliente", None),
    ("GET", "/admin/laudo-orders", "admin", None),
    ("POST", "/admin/laudo-orders/x/pay-doctor", "admin", {}),
    ("POST", "/admin/laudo-orders/x/fee", "admin", {}),
    ("POST", "/admin/laudo-orders/x/reassign", "admin", {}),
    ("POST", "/admin/laudo-orders/x/cancel", "admin", {}),
    ("GET", "/admin/legal-chats", "admin", None),
    ("GET", "/admin/med-chats", "admin", None),
    ("POST", "/admin/appointments/x/assign", "admin", {}),
    ("POST", "/admin/appointments/x/status", "admin", {}),
    ("POST", "/admin/appointments/x/meet-link", "admin", {}),
    ("GET", "/me/pros-status", "cliente", None),
    ("GET", "/chat/lw_carlos_mendes", "cliente", None),
    ("GET", "/chat/lw_carlos_mendes/status", "cliente", None),
    ("POST", "/chat/lw_carlos_mendes/report", "cliente", {}),
    ("POST", "/chat/lw_carlos_mendes/block", "cliente", {}),
    ("GET", "/mural", "cliente", None),
    ("GET", "/lawyers", "cliente", None),
    ("GET", "/appointments", "cliente", None),
    ("GET", "/admin/lawyers", "admin", None),
    ("GET", "/admin/doctors", "admin", None),
    ("GET", "/laudo/orders", "cliente", None),
]


@pytest.mark.parametrize("method,path,who,body", LEAKS)
def test_marketplace_410(method, path, who, body):
    r = requests.request(method, f"{BASE}{path}", headers=S[who], json=body)
    assert r.status_code == 410 and r.json().get("detail") == "marketplace_encerrado", (path, r.status_code, r.text[:200])


# --- Leftover iter105 leaks NOT under a prefix (report only; these show current status)
@pytest.mark.parametrize("method,path,who,body", [
    ("GET", "/admin/finance/split-report", "admin", None),
    ("POST", "/chat", "cliente", {"lawyer_id": "lw_carlos_mendes", "text": "TEST"}),
    ("GET", "/chat", "cliente", None),
    ("POST", "/admin/clients/user_nope/legal-docs", "admin", {}),
    ("POST", "/admin/clients/user_nope/legal-lawyer", "admin", {"lawyer_id": "lw_carlos_mendes"}),
])
def test_leftover_leaks_closed(method, path, who, body):
    r = requests.request(method, f"{BASE}{path}", headers=S[who], json=body)
    assert r.status_code == 410, (path, r.status_code, r.text[:200])


# --- auth/profiles: admin only "Equipe" + "Usuário"; lawyer/doctor have none
def test_profiles_admin():
    r = requests.get(f"{BASE}/auth/profiles", headers=S["admin"])
    assert r.status_code == 200
    kinds = [p["kind"] for p in r.json()["profiles"]]
    assert kinds == ["admin", "user"], r.json()


@pytest.mark.parametrize("who", ["lawyer", "doctor"])
def test_profiles_pro_empty(who):
    r = requests.get(f"{BASE}/auth/profiles", headers=S[who])
    assert r.status_code == 200
    assert r.json()["profiles"] == [], r.json()
    assert all(p["kind"] not in ("doctor", "lawyer") for p in r.json()["profiles"])


# --- New scope stays alive
@pytest.mark.parametrize("path,who", [
    ("/office/billing", "desat"), ("/office/cases", "desat"), ("/office/members", "desat"), ("/catalogo", "desat"),
    ("/credits", "cliente"), ("/cnis/support", "cliente"), ("/ppp", "cliente"),
    ("/admin/normas/quarentena", "admin"), ("/admin/normas/vigentes", "admin"), ("/admin/integrity/alerts", "admin"),
])
def test_new_scope_200(path, who):
    r = requests.get(f"{BASE}{path}", headers=S[who])
    assert r.status_code == 200, (path, r.status_code, r.text[:200])
