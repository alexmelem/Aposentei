# Iteration 19: new analysis (quiz twice -> triage history keeps both) + general smoke (no 500s)
# NOTE: never calls /api/admin/clients/*/cobrar or /api/billing/card/* (Asaas PRODUCTION)
import os
import time
import uuid
import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
CLIENT = {"email": "teste@inssfacil.com", "password": "teste123"}
ADMIN = {"email": "alexmelem@hotmail.com", "password": "Melem2003!"}
CREATED = {}


def _login(creds):
    r = requests.post(f"{API}/auth/login", json=creds, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["session_token"] and d["user"]["email"] == creds["email"]
    return d["session_token"]


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def client_tok():
    return _login(CLIENT)


@pytest.fixture(scope="module")
def admin_tok():
    return _login(ADMIN)


@pytest.fixture(scope="module")
def test_user(admin_tok):
    email = f"test_iter19_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Teste123!", "name": "TEST_Iter19"}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED["user_id"] = d["user"]["user_id"]
    yield d["session_token"], d["user"]["user_id"]
    rr = requests.delete(f"{API}/admin/clients/{d['user']['user_id']}", headers=_h(admin_tok), timeout=30)
    print("cleanup", rr.status_code)


def _run_quiz(tok, max_steps=16):
    r = requests.post(f"{API}/ai/quiz/start", headers=_h(tok), timeout=120)
    assert r.status_code == 200, r.text
    qid, step = r.json()["quiz_id"], r.json()["step"]
    n = 0
    while step.get("tipo") != "resultado" and n < max_steps:
        ans = "pular_foto" if step.get("tipo") == "foto" else ("sim" if n % 2 == 0 else "nao")
        r = requests.post(f"{API}/ai/quiz/{qid}/answer", headers=_h(tok), json={"answer": ans}, timeout=120)
        assert r.status_code == 200, r.text
        step = r.json()["step"]
        n += 1
    assert step.get("tipo") == "resultado", step
    return qid, step


# Smoke: client endpoints must not 500
@pytest.mark.parametrize("path", ["/triage/latest", "/triage/history", "/plan-options", "/pending", "/benefit-docs",
                                  "/billing", "/appointments", "/documents", "/notifications", "/config", "/adhesion", "/auth/me"])
def test_client_smoke(client_tok, path):
    r = requests.get(f"{API}{path}", headers=_h(client_tok), timeout=30)
    print(path, r.status_code, r.text[:150])
    assert r.status_code < 500


def test_client_history_shape(client_tok):
    rows = requests.get(f"{API}/triage/history", headers=_h(client_tok), timeout=30).json()
    assert isinstance(rows, list)
    for r in rows:
        assert "_id" not in r and "triage_id" in r and "positive" in r and "created_at" in r


# Smoke: admin endpoints
@pytest.mark.parametrize("path", ["/admin/clients", "/admin/google/status", "/admin/leads", "/config"])
def test_admin_smoke(admin_tok, path):
    r = requests.get(f"{API}{path}", headers=_h(admin_tok), timeout=30)
    print(path, r.status_code, r.text[:150])
    assert r.status_code < 500


def test_admin_requires_auth():
    assert requests.get(f"{API}/admin/clients", timeout=30).status_code in (401, 403)
    assert requests.get(f"{API}/triage/history", timeout=30).status_code in (401, 403)


# New analysis: two quizzes -> history has 2, newest first; latest reflects newest
def test_new_analysis_keeps_history(test_user):
    tok, _ = test_user
    assert requests.get(f"{API}/triage/history", headers=_h(tok), timeout=30).json() == []
    q1, s1 = _run_quiz(tok)
    time.sleep(1)
    q2, s2 = _run_quiz(tok)
    rows = requests.get(f"{API}/triage/history", headers=_h(tok), timeout=30).json()
    print("history", [(r["triage_id"], r.get("benefit_name"), r["created_at"]) for r in rows])
    assert len(rows) == 2
    assert rows[0]["created_at"] >= rows[1]["created_at"]
    assert rows[0]["qa"] and rows[1]["qa"]
    latest = requests.get(f"{API}/triage/latest", headers=_h(tok), timeout=30).json()
    assert latest["triage_id"] == rows[0]["triage_id"]
    # answering a finished quiz again must not create a 3rd triage
    requests.post(f"{API}/ai/quiz/{q1}/answer", headers=_h(tok), json={"answer": "sim"}, timeout=60)
    assert len(requests.get(f"{API}/triage/history", headers=_h(tok), timeout=30).json()) == 2
