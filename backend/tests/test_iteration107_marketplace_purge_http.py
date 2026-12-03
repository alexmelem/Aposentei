"""Iteration 107: marketplace purge retest — all marketplace routes 410 (incl. /chat, signup-pro, split-report, legal-docs),
admin profiles only Equipe+Usuário, pro accounts gone, new scope still 200. No write side effects (410 middleware short-circuits)."""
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
    S["anon"] = {}
    yield


# --- Marketplace routes: 410 marketplace_encerrado
LEAKS = [
    ("POST", "/chat", "cliente", {"lawyer_id": "lw_carlos_mendes", "text": "TEST_x"}),
    ("GET", "/chat", "cliente", None),
    ("GET", "/chat/lw_carlos_mendes", "cliente", None),
    ("POST", "/chat/lw_carlos_mendes", "cliente", {"text": "TEST_x"}),
    ("GET", "/chat/lw_carlos_mendes/status", "cliente", None),
    ("POST", "/auth/signup-pro", "anon", {"email": "TEST_pro@x.com", "password": "Teste123!", "name": "TEST_pro"}),
    ("GET", "/admin/finance/split-report", "admin", None),
    ("POST", "/admin/clients/user_nope/legal-docs", "admin", {}),
    ("GET", "/admin/clients/user_8d064c01ccbb/legal-docs", "admin", None),
    ("POST", "/legal-meetings", "cliente", {"lawyer_id": "lw_carlos_mendes"}),
    ("GET", "/meeting-eligibility", "cliente", None),
    ("GET", "/admin/laudo-orders", "admin", None),
    ("GET", "/admin/legal-chats", "admin", None),
    ("GET", "/admin/med-chats", "admin", None),
    ("GET", "/me/pros-status", "cliente", None),
    ("GET", "/mural", "cliente", None),
    ("GET", "/lawyers", "cliente", None),
    ("GET", "/lawyers/lw_carlos_mendes", "cliente", None),
    ("GET", "/appointments", "cliente", None),
    ("GET", "/admin/lawyers", "admin", None),
    ("GET", "/admin/doctors", "admin", None),
    ("GET", "/admin/leads", "admin", None),
    ("GET", "/laudo/orders", "cliente", None),
    ("GET", "/path-choice", "cliente", None),
    ("GET", "/procuracoes", "cliente", None),
    ("GET", "/pro/me", "cliente", None),
]


@pytest.mark.parametrize("method,path,who,body", LEAKS)
def test_marketplace_410(method, path, who, body):
    r = requests.request(method, f"{BASE}{path}", headers=S[who], json=body)
    assert r.status_code == 410 and r.json().get("detail") == "marketplace_encerrado", (path, r.status_code, r.text[:200])


# --- admin profiles only Equipe + Usuário
def test_profiles_admin():
    r = requests.get(f"{BASE}/auth/profiles", headers=S["admin"])
    assert r.status_code == 200
    profs = r.json()["profiles"]
    assert [p["kind"] for p in profs] == ["admin", "user"], profs
    print("labels:", [p.get("label") for p in profs])


# --- pro accounts deleted: login must fail
@pytest.mark.parametrize("email,pw", [("advogado@aposentei.com", "Advogado2026"), ("medico@aposentei.com", "Medico2026")])
def test_pro_accounts_gone(email, pw):
    r = requests.post(f"{BASE}/auth/login", json={"email": email, "password": pw})
    assert r.status_code in (400, 401, 404), (r.status_code, r.text[:200])


# --- client has no marketplace notification
def test_client_no_encerrado_notification():
    r = requests.get(f"{BASE}/notifications", headers=S["cliente"])
    assert r.status_code == 200, r.text[:200]
    body = r.json()
    items = body if isinstance(body, list) else body.get("items") or body.get("notifications") or []
    titles = [n.get("title", "") for n in items]
    assert not any("profissional encerrado" in t or "contratação direta" in t for t in titles), titles


# --- New scope stays alive
@pytest.mark.parametrize("path,who", [
    ("/office/billing", "desat"), ("/office/cases", "desat"), ("/office/members", "desat"), ("/catalogo", "desat"),
    ("/credits", "cliente"), ("/cnis/support", "cliente"), ("/ppp", "cliente"),
    ("/admin/normas/quarentena", "admin"), ("/admin/normas/vigentes", "admin"), ("/admin/integrity/alerts", "admin"),
    ("/auth/me", "cliente"), ("/config", "anon"),
])
def test_new_scope_200(path, who):
    r = requests.get(f"{BASE}{path}", headers=S[who])
    assert r.status_code == 200, (path, r.status_code, r.text[:200])


# --- public config/help copy should not advertise the directory/mural
def test_config_copy_no_marketplace():
    r = requests.get(f"{BASE}/config")
    assert r.status_code == 200
    txt = r.text.lower()
    hits = [w for w in ("advogados cadastrados", "profissionais cadastrados", "mural", "aba consulta") if w in txt]
    assert not hits, hits
