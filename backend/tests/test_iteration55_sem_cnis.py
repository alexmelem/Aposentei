# Iteration 55: quiz answer 'sem_cnis' (Não sei emitir o CNIS) + CNIS support config/status
import uuid
from datetime import datetime, timezone

import pytest
import requests

from test_iteration48_laudo_cancel_refund_fee_reminder import BASE, DB, _h

TAG = uuid.uuid4().hex[:6]
NOW = datetime.now(timezone.utc)


@pytest.fixture(scope="module")
def client():
    em = f"test_it55_{TAG}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "TEST_IT55"}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    uid = d["user"]["user_id"]
    yield d.get("token") or d.get("session_token"), uid
    DB.quizzes.delete_many({"user_id": uid})
    DB.triages.delete_many({"user_id": uid})
    DB.users.delete_one({"user_id": uid})
    DB.user_sessions.delete_many({"user_id": uid})


# Quiz: sem_cnis label persisted in history
class TestQuizSemCnis:
    def test_sem_cnis_accepted_with_label(self, client):
        tok, uid = client
        qid = f"qz_TEST55_{TAG}"
        DB.quizzes.insert_one({"quiz_id": qid, "user_id": uid, "created_at": NOW,
                               "history": [{"q": "Você já trabalhou com carteira assinada?", "a": "Sim"}],
                               "current": {"tipo": "foto", "texto": "Tire uma foto do seu CNIS", "documento": "cnis"}})
        r = requests.post(f"{BASE}/api/ai/quiz/{qid}/answer", json={"answer": "sem_cnis"}, headers=_h(tok), timeout=120)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["count"] == 2
        assert d["step"]["tipo"] in ("pergunta", "foto", "resultado")
        last = DB.quizzes.find_one({"quiz_id": qid}, {"_id": 0})["history"][-1]
        assert last["q"] == "Tire uma foto do seu CNIS"
        assert last["a"].startswith("Não sei emitir o CNIS"), last["a"]
        assert "apoio da equipe" in last["a"]

    def test_sem_cnis_unknown_quiz_404(self, client):
        tok, _ = client
        r = requests.post(f"{BASE}/api/ai/quiz/qz_nope_{TAG}/answer", json={"answer": "sem_cnis"}, headers=_h(tok), timeout=30)
        assert r.status_code == 404

    def test_sem_cnis_requires_auth(self):
        r = requests.post(f"{BASE}/api/ai/quiz/qz_x/answer", json={"answer": "sem_cnis"}, timeout=30)
        assert r.status_code == 401


# Config price + CNIS support status for a fresh user (no order, no gov creds)
class TestCnisSupportStatus:
    def test_config_has_cnis_price(self):
        r = requests.get(f"{BASE}/api/config", timeout=30)
        assert r.status_code == 200
        assert float(r.json().get("price_cnis_support")) >= 5

    def test_support_status_fresh_user(self, client):
        tok, _ = client
        r = requests.get(f"{BASE}/api/cnis/support", headers=_h(tok), timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["support"] is None
        assert d["gov_saved"] is False
