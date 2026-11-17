# Iteration 25: rescisão pelo app (quote 0/30/50%, confirm, idempotência, cpf_obrigatorio, multa demo in-process)
# + vencimento antecipado (_accelerate_once in-process, Asaas desligado) + CASE_STATUS 'judicial'
import os, sys, json, uuid, subprocess, requests, pytest
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
TODAY = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
CREATED = []


def _login(email, pw):
    return {"Authorization": f"Bearer {requests.post(f'{API}/auth/login', json={'email': email, 'password': pw}).json()['session_token']}"}


def _mk(tag, days_ago=None, price=1621.0, case_status=None):
    email = f"test_iter25_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Teste123!", "name": f"TEST_Iter25 {tag}"}).json()
    uid = d["user"]["user_id"]
    CREATED.append(uid)
    if days_ago is not None:
        DB.adhesions.insert_one({"adhesion_id": f"TEST_adh_{uuid.uuid4().hex[:8]}", "user_id": uid, "with_lawyer": False, "plan": "app",
                                 "price": price, "accepted": True, "accepted_at": datetime.now(timezone.utc) - timedelta(days=days_ago)})
    if case_status:
        DB.cases.insert_one({"user_id": uid, "status": case_status, "history": [], "updated_at": datetime.now(timezone.utc)})
    return {"uid": uid, "email": email, "h": {"Authorization": f"Bearer {d['session_token']}"}}


def _inproc(*args):
    out = subprocess.run([sys.executable, "/app/backend/tests/iter25_inproc.py", *args], capture_output=True, text=True, timeout=90)
    line = [l for l in out.stdout.splitlines() if l.startswith("RESULT")]
    assert line, out.stdout + out.stderr
    return json.loads(line[-1][6:])


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    if os.environ.get("KEEP_ITER25"):
        print("kept", CREATED); return
    at = _login("alexmelem@hotmail.com", "Melem2003!")
    for uid in CREATED:
        for col in ("rescissions", "billings", "notifications", "adhesions", "cases", "triages"):
            DB[col].delete_many({"user_id": uid})
        requests.delete(f"{API}/admin/clients/{uid}", headers=at)


@pytest.fixture(scope="module")
def admin_h():
    return _login("equipe@inssfacil.com", "EquipeINSS2026")


class TestQuote:
    def test_no_contract(self):
        u = _mk("none")
        r = requests.get(f"{API}/rescission", headers=u["h"])
        assert r.status_code == 400 and r.json()["detail"] == "sem_contrato", r.text

    def test_within_7_days(self):
        u = _mk("recent", days_ago=1)
        q = requests.get(f"{API}/rescission", headers=u["h"]).json()["quote"]
        assert q["pct"] == 0 and q["fine"] == 0 and q["within_7_days"] is True and q["base"] == 1621.0, q

    def test_30_pct(self):
        u = _mk("thirty", days_ago=10)
        q = requests.get(f"{API}/rescission", headers=u["h"]).json()["quote"]
        assert q["pct"] == 30 and q["fine"] == 486.3 and q["within_7_days"] is False, q

    def test_50_pct_judicial_via_admin(self, admin_h):
        u = _mk("judicial", days_ago=10)
        st = requests.get(f"{API}/admin/clients/{u['uid']}/case", headers=admin_h).json()["statuses"]
        assert st.get("judicial") == "Processo na Justiça", st
        r = requests.post(f"{API}/admin/clients/{u['uid']}/case-update", headers=admin_h, json={"status": "judicial", "text": "TEST"})
        assert r.status_code == 200, r.text
        q = requests.get(f"{API}/rescission", headers=u["h"]).json()["quote"]
        assert q["pct"] == 50 and q["fine"] == 810.5 and q["case_status"] == "judicial", q

    def test_deferido_zero(self):
        u = _mk("deferido", days_ago=40, case_status="deferido")
        q = requests.get(f"{API}/rescission", headers=u["h"]).json()["quote"]
        assert q["pct"] == 0 and q["fine"] == 0 and "parcelas" in q["reason"], q

    def test_7_days_beats_judicial(self):
        u = _mk("recentjud", days_ago=2, case_status="judicial")
        q = requests.get(f"{API}/rescission", headers=u["h"]).json()["quote"]
        assert q["pct"] == 0, q


class TestRescind:
    def test_confirm_false(self):
        u = _mk("cf", days_ago=1)
        r = requests.post(f"{API}/rescission", headers=u["h"], json={"confirm": False})
        assert r.status_code == 400 and r.json()["detail"] == "confirmacao_obrigatoria"
        assert DB.rescissions.count_documents({"user_id": u["uid"]}) == 0

    def test_cpf_obrigatorio_no_side_effects(self):
        u = _mk("nocpf", days_ago=10)
        r = requests.post(f"{API}/rescission", headers=u["h"], json={"confirm": True})
        assert r.status_code == 400 and r.json()["detail"] == "cpf_obrigatorio", r.text
        assert DB.rescissions.count_documents({"user_id": u["uid"]}) == 0
        assert DB.billings.count_documents({"user_id": u["uid"]}) == 0

    def test_zero_fine_flow(self, admin_h):
        u = _mk("zero", days_ago=1)
        r = requests.post(f"{API}/rescission", headers=u["h"], json={"confirm": True, "motivo": "TEST_motivo"})
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["fine"] == 0 and d["payment_id"] is None and d["rescission_id"].startswith("res_") and d["motivo"] == "TEST_motivo"
        d2 = requests.post(f"{API}/rescission", headers=u["h"], json={"confirm": True}).json()
        assert d2["rescission_id"] == d["rescission_id"]
        assert DB.rescissions.count_documents({"user_id": u["uid"]}) == 1
        g = requests.get(f"{API}/rescission", headers=u["h"]).json()
        assert g["done"]["rescission_id"] == d["rescission_id"]
        assert DB.billings.count_documents({"user_id": u["uid"]}) == 0
        assert DB.adhesions.find_one({"user_id": u["uid"]}).get("rescinded_at")
        assert DB.notifications.find_one({"user_id": u["uid"], "title": "Rescisão registrada"})
        det = requests.get(f"{API}/admin/clients/{u['uid']}", headers=admin_h).json()
        assert det.get("rescission", {}).get("rescission_id") == d["rescission_id"], det.keys()

    def test_fine_charge_inprocess_demo(self):
        u = _mk("multa", days_ago=10)
        d = _inproc("multa", u["uid"])
        assert d["pct"] == 30 and d["fine"] == 486.3 and str(d["payment_id"]).startswith("demo_"), d
        b = DB.billings.find_one({"user_id": u["uid"]})
        rows = [p for p in b["payments"] if p["kind"] == "multa"]
        assert len(rows) == 1 and rows[0]["value"] == 486.3 and rows[0]["status"] == "PENDING"
        assert rows[0]["asaas_payment_id"] == d["payment_id"]
        assert DB.rescissions.find_one({"user_id": u["uid"]})["payment_id"] == d["payment_id"]
        n = DB.notifications.find_one({"user_id": u["uid"], "title": "Rescisão registrada"})
        assert n and "486,30" in n["body"], n
        bl = requests.get(f"{API}/billing", headers=u["h"]).json()
        assert any(p.get("kind") == "multa" and p["value"] == 486.3 for p in bl["payments"]), bl
        with open("/tmp/iter25_multa.json", "w") as fh:
            json.dump({"email": u["email"], "password": "Teste123!", "uid": u["uid"]}, fh)


class TestAccelerate:
    def test_accelerate(self):
        u = _mk("acc", days_ago=200)
        v = _mk("acc_recent", days_ago=200)
        d = lambda n: (TODAY + timedelta(days=n)).isoformat()
        p = lambda i, st, due, kind="parcela": {"asaas_payment_id": f"demo_TEST{uuid.uuid4().hex[:8]}", "value": 400.0, "status": st,
                                                 "due_date": due, "kind": kind, "installment_number": i, "description": "TEST"}
        DB.billings.insert_one({"user_id": u["uid"], "mode": "demo", "TEST": True, "payments": [
            p(1, "RECEIVED", d(-95)), p(2, "OVERDUE", d(-65)), p(3, "OVERDUE", d(-35)), p(4, "PENDING", d(-5 + 30)), p(1, "PENDING", d(10), "multa")]})
        DB.billings.insert_one({"user_id": v["uid"], "mode": "demo", "TEST": True, "payments": [p(1, "OVERDUE", d(-29)), p(2, "PENDING", d(1))]})
        _inproc("accelerate")
        b = DB.billings.find_one({"user_id": u["uid"]})
        st = [(x["kind"], x["status"]) for x in b["payments"]]
        assert b.get("accelerated_at")
        assert st[:5] == [("parcela", "RECEIVED"), ("parcela", "ANTECIPADA"), ("parcela", "ANTECIPADA"), ("parcela", "ANTECIPADA"), ("multa", "PENDING")], st
        ant = [x for x in b["payments"] if x["kind"] == "antecipada"]
        # 1200 open + 400*(0.02+0.02) [65d → 2 meses] + 400*(0.02+0.01) [35d → 1 mês] = 1228
        assert len(ant) == 1 and ant[0]["value"] == 1228.0 and ant[0]["status"] == "PENDING" and ant[0]["due_date"] == d(5), ant
        assert DB.notifications.count_documents({"user_id": u["uid"], "title": "⚠️ Parcelas vencidas antecipadamente"}) == 1
        bv = DB.billings.find_one({"user_id": v["uid"]})
        assert not bv.get("accelerated_at") and all(x["status"] != "ANTECIPADA" for x in bv["payments"])
        # run again: no duplicates
        _inproc("accelerate")
        b2 = DB.billings.find_one({"user_id": u["uid"]})
        assert len([x for x in b2["payments"] if x["kind"] == "antecipada"]) == 1
        with open("/tmp/iter25_acc.json", "w") as fh:
            json.dump({"email": u["email"], "password": "Teste123!", "uid": u["uid"]}, fh)
