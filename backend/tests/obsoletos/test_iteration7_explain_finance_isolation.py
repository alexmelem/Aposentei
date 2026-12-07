# Iteration 7: /ai/explain, /admin/finance, per-user isolation, admin-only routes
import os
import uuid
import pytest
import requests
from pathlib import Path


def _base():
    url = os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL")
    if not url:
        for line in Path("/app/frontend/.env").read_text().splitlines():
            if line.startswith("EXPO_PUBLIC_BACKEND_URL=") or line.startswith("EXPO_BACKEND_URL="):
                url = line.split("=", 1)[1].strip().strip('"')
                break
    return url.rstrip("/")


BASE = _base()
CLIENT = {"email": "teste@inssfacil.com", "password": "teste123"}
ADMIN = {"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}


def _login(creds):
    r = requests.post(f"{BASE}/api/auth/login", json=creds, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {creds['email']}: {r.status_code}")
    return r.json()


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def client_a():
    d = _login(CLIENT)
    return {"token": d["session_token"], "user": d["user"]}


@pytest.fixture(scope="module")
def admin():
    d = _login(ADMIN)
    return {"token": d["session_token"], "user": d["user"]}


@pytest.fixture(scope="module")
def client_b():
    email = f"test_iter7_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_Iter7 B"}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    info = {"token": d["session_token"], "user": d["user"], "email": email}
    yield info
    # Cleanup: remove TEST user by user_id (no delete API)
    try:
        from pymongo import MongoClient
        from dotenv import dotenv_values
        env = dotenv_values("/app/backend/.env")
        m = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
        uid = info["user"]["user_id"]
        for col in ("users", "user_sessions", "sessions", "documents", "billings", "quizzes", "notifications"):
            m[col].delete_many({"user_id": uid})
    except Exception as e:
        print("cleanup failed", e)


# ---------- /ai/explain
class TestExplain:
    def test_explain_simples(self, client_a):
        r = requests.post(f"{BASE}/api/ai/explain", headers=_h(client_a["token"]),
                          json={"text": "Você já trabalhou com carteira assinada por mais de 15 anos?", "mode": "simples"}, timeout=90)
        assert r.status_code == 200, r.text
        t = r.json().get("texto")
        assert isinstance(t, str) and len(t) > 10
        assert "**" not in t
        print("simples:", t)

    def test_explain_exemplo(self, client_a):
        r = requests.post(f"{BASE}/api/ai/explain", headers=_h(client_a["token"]),
                          json={"text": "Você tem alguma doença que impede de trabalhar?", "mode": "exemplo"}, timeout=90)
        assert r.status_code == 200, r.text
        t = r.json().get("texto")
        assert isinstance(t, str) and len(t) > 10
        print("exemplo:", t)

    def test_explain_no_token(self):
        r = requests.post(f"{BASE}/api/ai/explain", json={"text": "Pergunta teste", "mode": "simples"}, timeout=30)
        assert r.status_code == 401

    def test_explain_short_text(self, client_a):
        r = requests.post(f"{BASE}/api/ai/explain", headers=_h(client_a["token"]), json={"text": "a", "mode": "simples"}, timeout=30)
        assert r.status_code == 422


# ---------- /admin/finance
class TestAdminFinance:
    def test_finance_structure(self, admin, client_a):
        r = requests.get(f"{BASE}/api/admin/finance", headers=_h(admin["token"]), timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        for k in ("total", "paid", "open", "overdue"):
            assert isinstance(d["totals"][k], (int, float))
        assert isinstance(d["clients"], list) and isinstance(d["alerts"], list)
        assert d["delinquent_count"] >= 1
        for c in d["clients"]:
            assert c["status"] in ("inadimplente", "em_dia", "quitado")
        # sums of totals equal sum of clients
        assert abs(sum(c["total"] for c in d["clients"]) - d["totals"]["total"]) < 0.05
        assert d["delinquent_count"] == sum(1 for c in d["clients"] if c["status"] == "inadimplente")
        maria = [c for c in d["clients"] if c["user_id"] == client_a["user"]["user_id"]]
        assert maria and maria[0]["status"] == "inadimplente"
        al = [a for a in d["alerts"] if a["user_id"] == client_a["user"]["user_id"]]
        assert al and any(a["due_date"] == "2026-10-01" for a in al)
        for a in al:
            assert isinstance(a["days_late"], int) and a["days_late"] > 0
        # alerts sorted desc by days_late
        dl = [a["days_late"] or 0 for a in d["alerts"]]
        assert dl == sorted(dl, reverse=True)

    def test_finance_forbidden_for_client(self, client_a):
        r = requests.get(f"{BASE}/api/admin/finance", headers=_h(client_a["token"]), timeout=30)
        assert r.status_code == 403

    def test_finance_no_token(self):
        assert requests.get(f"{BASE}/api/admin/finance", timeout=30).status_code == 401


# ---------- Isolation between clients
class TestIsolation:
    def test_b_cannot_get_a_file(self, client_a, client_b):
        docs = requests.get(f"{BASE}/api/documents", headers=_h(client_a["token"]), timeout=30).json()
        if not docs:
            pytest.skip("client A has no documents")
        doc_id = docs[0]["doc_id"]
        r = requests.get(f"{BASE}/api/files/{doc_id}", headers=_h(client_b["token"]), timeout=30)
        assert r.status_code == 404
        r = requests.post(f"{BASE}/api/documents/{doc_id}/analyze", headers=_h(client_b["token"]), timeout=30)
        assert r.status_code == 404

    def test_b_documents_only_own(self, client_a, client_b):
        a_ids = {d["doc_id"] for d in requests.get(f"{BASE}/api/documents", headers=_h(client_a["token"]), timeout=30).json()}
        b = requests.get(f"{BASE}/api/documents", headers=_h(client_b["token"]), timeout=30)
        assert b.status_code == 200
        assert not ({d["doc_id"] for d in b.json()} & a_ids)

    def test_b_cannot_get_a_pix(self, client_a, client_b):
        bill = requests.get(f"{BASE}/api/billing", headers=_h(client_a["token"]), timeout=30).json()
        if not bill:
            pytest.skip("client A has no billing")
        pid = bill["payments"][0]["asaas_payment_id"]
        ok = requests.get(f"{BASE}/api/billing/{pid}/pix", headers=_h(client_a["token"]), timeout=30)
        assert ok.status_code == 200
        r = requests.get(f"{BASE}/api/billing/{pid}/pix", headers=_h(client_b["token"]), timeout=30)
        assert r.status_code == 404

    def test_b_own_scoped_endpoints_empty(self, client_b):
        h = _h(client_b["token"])
        assert requests.get(f"{BASE}/api/billing", headers=h, timeout=30).json() is None
        assert requests.get(f"{BASE}/api/case", headers=h, timeout=30).json() is None
        assert requests.get(f"{BASE}/api/chat", headers=h, timeout=30).json() == []
        sc = requests.get(f"{BASE}/api/support/chat", headers=h, timeout=30)
        assert sc.status_code == 200
        body = sc.json()
        msgs = body if isinstance(body, list) else body.get("messages", [])
        assert all(m.get("user_id", client_b["user"]["user_id"]) == client_b["user"]["user_id"] for m in msgs if isinstance(m, dict))
        db_ = requests.get(f"{BASE}/api/debit-authorization", headers=h, timeout=30)
        assert db_.status_code == 200
        dj = db_.json()
        assert dj is None or dj.get("user_id", client_b["user"]["user_id"]) == client_b["user"]["user_id"]

    def test_b_cannot_answer_a_quiz(self, client_b):
        r = requests.post(f"{BASE}/api/ai/quiz/qz_doesnotexist/answer", headers=_h(client_b["token"]), json={"answer": "sim"}, timeout=30)
        assert r.status_code == 404

    @pytest.mark.parametrize("path", [
        "/api/admin/requests", "/api/admin/clients", "/api/admin/lawyers", "/api/admin/config",
        "/api/admin/leads", "/api/admin/marketing", "/api/admin/finance",
    ])
    def test_client_403_on_admin(self, client_a, path):
        r = requests.get(f"{BASE}{path}", headers=_h(client_a["token"]), timeout=30)
        assert r.status_code == 403, f"{path} -> {r.status_code}"

    def test_client_403_on_admin_client_detail(self, client_a, client_b):
        uid = client_b["user"]["user_id"]
        for p in (f"/api/admin/clients/{uid}", f"/api/admin/clients/{uid}/case", f"/api/admin/clients/{uid}/gov-credentials"):
            r = requests.get(f"{BASE}{p}", headers=_h(client_a["token"]), timeout=30)
            assert r.status_code == 403, f"{p} -> {r.status_code}"

    def test_login_roles(self, client_a, admin):
        assert admin["user"]["role"] == "admin"
        assert client_a["user"].get("role") != "admin"
