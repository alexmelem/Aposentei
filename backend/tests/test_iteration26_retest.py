# Iteration 26 retest: webhook x ANTECIPADA, _accelerate_once failure-safe, rescission unique/502, rescinded_at gating
import os, sys, json, uuid, subprocess, requests, pytest
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
WH_TOKEN = os.environ.get("ASAAS_WEBHOOK_TOKEN")
TODAY = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
CREATED, EVENTS = [], []


def _login(email, pw):
    return {"Authorization": f"Bearer {requests.post(f'{API}/auth/login', json={'email': email, 'password': pw}).json()['session_token']}"}


def _mk(tag, days_ago=None, price=1621.0, case_status=None):
    email = f"test_iter26_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    d = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Teste123!", "name": f"TEST_Iter26 {tag}"}).json()
    uid = d["user"]["user_id"]
    CREATED.append(uid)
    if days_ago is not None:
        DB.adhesions.insert_one({"adhesion_id": f"TEST_adh_{uuid.uuid4().hex[:8]}", "user_id": uid, "with_lawyer": False, "plan": "guiado",
                                 "price": price, "installments": 12, "accepted": True, "accepted_at": datetime.now(timezone.utc) - timedelta(days=days_ago)})
    if case_status:
        DB.cases.insert_one({"user_id": uid, "status": case_status, "history": [], "updated_at": datetime.now(timezone.utc)})
    return {"uid": uid, "email": email, "h": {"Authorization": f"Bearer {d['session_token']}"}}


def _inproc(*args):
    out = subprocess.run([sys.executable, "/app/backend/tests/iter26_inproc.py", *args], capture_output=True, text=True, timeout=90)
    line = [l for l in out.stdout.splitlines() if l.startswith("RESULT")]
    assert line, out.stdout + out.stderr
    return json.loads(line[-1][6:])


def _row(i, st, due, kind="parcela"):
    return {"asaas_payment_id": f"demo_TEST{uuid.uuid4().hex[:8]}", "value": 400.0, "status": st, "due_date": due,
            "kind": kind, "installment_number": i, "description": "TEST"}


def _d(n):
    return (TODAY + timedelta(days=n)).isoformat()


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    lim = _d(-30)
    real = DB.billings.count_documents({"accelerated_at": None, "payments": {"$elemMatch": {"kind": "parcela", "status": "OVERDUE", "due_date": {"$lte": lim}}}})
    assert real == 0, "real billings would be accelerated — abort"
    yield
    if os.environ.get("KEEP_ITER26"):
        print("kept", CREATED); return
    at = _login("alexmelem@hotmail.com", "Melem2003!")
    for uid in CREATED:
        for col in ("rescissions", "billings", "notifications", "adhesions", "cases", "triages"):
            DB[col].delete_many({"user_id": uid})
        DB.billing_locks.delete_many({"_id": {"$in": [f"{uid}:plano", f"{uid}:multa"]}})
        requests.delete(f"{API}/admin/clients/{uid}", headers=at)
    for e in EVENTS:
        DB.asaas_events.delete_one({"event_id": e})


@pytest.fixture(scope="module")
def admin_h():
    return _login("equipe@inssfacil.com", "EquipeINSS2026")


def _hook(event, pid, status):
    eid = f"evt_TEST_{uuid.uuid4().hex[:10]}"
    EVENTS.append(eid)
    return requests.post(f"{API}/webhooks/asaas", headers={"asaas-access-token": WH_TOKEN},
                         json={"id": eid, "event": event, "payment": {"id": pid, "status": status, "deleted": event == "PAYMENT_DELETED"}})


class TestWebhook:
    def test_deleted_does_not_overwrite_antecipada_but_updates_others(self):
        assert WH_TOKEN
        u = _mk("wh", days_ago=100)
        ant, other = _row(1, "ANTECIPADA", _d(-40)), _row(2, "PENDING", _d(10))
        DB.billings.insert_one({"user_id": u["uid"], "mode": "demo", "TEST": True, "payments": [ant, other]})
        r = _hook("PAYMENT_DELETED", ant["asaas_payment_id"], "OVERDUE")
        assert r.status_code == 200, r.text
        r = _hook("PAYMENT_OVERDUE", other["asaas_payment_id"], "OVERDUE")
        assert r.status_code == 200, r.text
        ps = {p["asaas_payment_id"]: p["status"] for p in DB.billings.find_one({"user_id": u["uid"]})["payments"]}
        assert ps[ant["asaas_payment_id"]] == "ANTECIPADA", ps
        assert ps[other["asaas_payment_id"]] == "OVERDUE", ps  # regression: normal rows still update
        bl = requests.get(f"{API}/billing", headers=u["h"]).json()
        assert not any(p["asaas_payment_id"] == ant["asaas_payment_id"] and p.get("status") != "ANTECIPADA" for p in bl.get("payments", []))

    def test_bad_token(self):
        r = requests.post(f"{API}/webhooks/asaas", headers={"asaas-access-token": "wrong"}, json={"id": "x"})
        assert r.status_code == 401


class TestAccelerateFailureSafe:
    def test_charge_failure_rolls_back_then_retry_succeeds(self):
        u = _mk("accfail", days_ago=200)
        rows = [_row(1, "RECEIVED", _d(-95)), _row(2, "OVERDUE", _d(-65)), _row(3, "PENDING", _d(20))]
        DB.billings.insert_one({"user_id": u["uid"], "mode": "demo", "TEST": True, "accelerated_at": None, "payments": rows})
        _inproc("accel_fail")
        b = DB.billings.find_one({"user_id": u["uid"]})
        assert b.get("accelerated_at") is None, b.get("accelerated_at")
        assert [p["status"] for p in b["payments"]] == ["RECEIVED", "OVERDUE", "PENDING"], b["payments"]
        assert not any(p["kind"] == "antecipada" for p in b["payments"])
        assert DB.notifications.count_documents({"user_id": u["uid"], "title": "⚠️ Parcelas vencidas antecipadamente"}) == 0
        # next cycle (no failure) should accelerate: 800 + 400*(0.02+0.02) = 816
        _inproc("accel_ok")
        b = DB.billings.find_one({"user_id": u["uid"]})
        assert b.get("accelerated_at")
        assert [p["status"] for p in b["payments"][:3]] == ["RECEIVED", "ANTECIPADA", "ANTECIPADA"]
        ant = [p for p in b["payments"] if p["kind"] == "antecipada"]
        assert len(ant) == 1 and ant[0]["value"] == 816.0, ant


class TestRescissionHardening:
    def test_unique_index(self):
        idx = {i["name"]: i for i in DB.rescissions.list_indexes()}
        assert idx.get("rescission_user", {}).get("unique") is True, idx

    def test_charge_failure_502_and_rescission_removed(self):
        u = _mk("multafail", days_ago=10)
        d = _inproc("multa_fail", u["uid"])
        assert d == {"status": 502, "detail": "cobranca_indisponivel"}, d
        assert DB.rescissions.count_documents({"user_id": u["uid"]}) == 0
        assert not DB.adhesions.find_one({"user_id": u["uid"]}).get("rescinded_at")
        assert DB.notifications.count_documents({"user_id": u["uid"], "title": "Rescisão registrada"}) == 0
        assert not any(p.get("kind") == "multa" for p in (DB.billings.find_one({"user_id": u["uid"]}) or {}).get("payments", []))
        g = requests.get(f"{API}/rescission", headers=u["h"]).json()
        assert "quote" in g and g["quote"]["pct"] == 30, g

    def test_duplicate_key_returns_existing(self):
        u = _mk("dup", days_ago=1)
        d = _inproc("dup", u["uid"])
        assert d == {"rescission_id": "res_TESTwinner", "count": 1}, d


class TestRescindedGating:
    def test_adhesion_and_cobrar(self, admin_h):
        u = _mk("gate", days_ago=1)
        r = requests.post(f"{API}/rescission", headers=u["h"], json={"confirm": True})
        assert r.status_code == 200 and r.json()["fine"] == 0, r.text
        a = requests.get(f"{API}/adhesion", headers=u["h"])
        assert a.status_code == 200 and a.json().get("rescinded_at"), a.text
        DB.users.update_one({"user_id": u["uid"]}, {"$set": {"cpf": "00000000000"}})  # passa _billing_ready; bloqueio ocorre antes de qualquer cobrança
        c = requests.post(f"{API}/admin/clients/{u['uid']}/cobrar", headers=admin_h)
        assert c.status_code == 400 and c.json()["detail"] == "contrato_rescindido", c.text
        assert DB.billings.count_documents({"user_id": u["uid"]}) == 0
        DB.users.update_one({"user_id": u["uid"]}, {"$unset": {"cpf": ""}})

    def test_cobrar_allowed_when_rescinded_but_deferido_inprocess(self):
        u = _mk("gatedef", days_ago=40, case_status="deferido")
        DB.adhesions.update_one({"user_id": u["uid"]}, {"$set": {"rescinded_at": datetime.now(timezone.utc)}})
        d = _inproc("cobrar_deferido", u["uid"])
        assert d.get("status") == 200 or d.get("detail") != "contrato_rescindido", d

    def test_upgrade_after_rescission_blocked(self):
        u = _mk("upg", days_ago=1)
        requests.post(f"{API}/rescission", headers=u["h"], json={"confirm": True})
        r = requests.post(f"{API}/adhesion", headers=u["h"], json={"accepted": True, "authorize_discount": True, "with_lawyer": True})
        a = requests.get(f"{API}/adhesion", headers=u["h"]).json()
        print("upgrade after rescission:", r.status_code, r.text[:200])
        assert a.get("rescinded_at") and not a.get("with_lawyer"), f"upgrade accepted after rescission: {r.status_code} {a}"
