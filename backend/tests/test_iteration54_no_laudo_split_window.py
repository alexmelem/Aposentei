# Iteration 54: quiz answer 'sem_laudo' (Não tenho laudo médico) + split-report exact N-month window
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests

from test_iteration48_laudo_cancel_refund_fee_reminder import BASE, DB, ADMIN, BRT, _h, _login

TAG = uuid.uuid4().hex[:6]
NOW = datetime.now(timezone.utc)


def _month_start(n_back):
    n = NOW.astimezone(BRT)
    idx = n.year * 12 + n.month - 1 - n_back
    return datetime(idx // 12, idx % 12 + 1, 1, tzinfo=BRT)


# ---- Quiz: sem_laudo answer
@pytest.fixture(scope="module")
def client():
    em = f"test_it54_{TAG}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "TEST_IT54", "phone": "11987654321"}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    yield d["token"] if "token" in d else d.get("session_token"), d["user"]["user_id"]
    uid = d["user"]["user_id"]
    DB.quizzes.delete_many({"user_id": uid})
    DB.triages.delete_many({"user_id": uid})
    DB.users.delete_one({"user_id": uid})
    DB.user_sessions.delete_many({"user_id": uid})


class TestQuizSemLaudo:
    def test_sem_laudo_accepted_with_label(self, client):
        tok, uid = client
        qid = f"qz_TEST_{TAG}"
        DB.quizzes.insert_one({"quiz_id": qid, "user_id": uid, "created_at": NOW,
                               "history": [{"q": "Você tem alguma doença que te impede de trabalhar?", "a": "Sim"}],
                               "current": {"tipo": "foto", "texto": "Tire uma foto do seu laudo médico", "documento": "laudo"}})
        r = requests.post(f"{BASE}/api/ai/quiz/{qid}/answer", json={"answer": "sem_laudo"}, headers=_h(tok), timeout=120)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["count"] == 2
        assert d["step"]["tipo"] in ("pergunta", "foto", "resultado")
        q = DB.quizzes.find_one({"quiz_id": qid}, {"_id": 0})
        last = q["history"][-1]
        assert last["q"] == "Tire uma foto do seu laudo médico"
        assert last["a"].startswith("Não tenho laudo médico"), last["a"]
        assert "INSS exige laudo" in last["a"]

    def test_sem_laudo_other_user_404(self, client):
        tok, _ = client
        r = requests.post(f"{BASE}/api/ai/quiz/qz_doesnotexist_{TAG}/answer", json={"answer": "sem_laudo"}, headers=_h(tok), timeout=30)
        assert r.status_code == 404

    def test_sem_laudo_requires_auth(self):
        r = requests.post(f"{BASE}/api/ai/quiz/qz_x/answer", json={"answer": "sem_laudo"}, timeout=30)
        assert r.status_code == 401


# ---- Split report exact window
ORDERS = []


@pytest.fixture(scope="module")
def window():
    tok = _login(ADMIN)
    inside = _month_start(11) + timedelta(minutes=30)        # 00:30 BRT 1st day, 11 months back -> included
    outside = _month_start(11) - timedelta(minutes=30)       # 23:30 BRT last day, 12 months back -> excluded
    m3 = _month_start(2) + timedelta(hours=1)                # months=3 inside
    m3_out = _month_start(3) + timedelta(days=10)            # months=3 outside
    for i, (t, p) in enumerate([(inside, 17.0), (outside, 19.0), (m3, 23.0), (m3_out, 29.0)]):
        oid = f"TEST_lo54_{TAG}_{i}"
        DB.laudo_orders.insert_one({"order_id": oid, "user_id": "TEST_user", "status": "pago", "price": p, "doctor_fee": 0.0,
                                    "paid_at": t.astimezone(timezone.utc), "created_at": NOW})
        ORDERS.append(oid)
    try:
        yield tok, inside, outside, m3, m3_out
    finally:
        DB.laudo_orders.delete_many({"order_id": {"$in": ORDERS}})


def _rep(tok, months):
    r = requests.get(f"{BASE}/api/admin/finance/split-report", params={"months": months}, headers=_h(tok), timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def _rev(rep, k):
    return next((m["revenue"] for m in rep["months"] if m["month"] == k), 0.0)


class TestSplitWindow:
    def test_12_months_oldest_month_and_boundaries(self, window):
        tok, inside, outside, *_ = window
        rep = _rep(tok, 12)
        ks = [m["month"] for m in rep["months"]]
        oldest = inside.strftime("%Y-%m")
        assert all(k >= oldest for k in ks), ks
        assert outside.strftime("%Y-%m") not in ks
        assert _rev(rep, oldest) >= 17.0

    def test_12_months_totals_include_inside_exclude_outside(self, window):
        tok, *_ = window
        rep = _rep(tok, 12)
        assert abs(rep["totals"]["revenue"] - sum(m["revenue"] for m in rep["months"])) < 0.01

    def test_3_months_window(self, window):
        tok, _, _, m3, m3_out = window
        rep = _rep(tok, 3)
        ks = [m["month"] for m in rep["months"]]
        assert all(k >= m3.strftime("%Y-%m") for k in ks), ks
        assert _rev(rep, m3.strftime("%Y-%m")) >= 23.0
        assert m3_out.strftime("%Y-%m") not in ks
