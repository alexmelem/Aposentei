# Iteration 47: laudo Google Calendar sync (mocked in-process), schedule without Google, send_email skips demo, _nf_retryable + admin retry
import os
import sys
import uuid
import asyncio
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests
from pymongo import MongoClient


def _base():
    url = os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL")
    if not url:
        for line in Path("/app/frontend/.env").read_text().splitlines():
            if line.startswith("EXPO_PUBLIC_BACKEND_URL=") or line.startswith("EXPO_BACKEND_URL="):
                url = line.split("=", 1)[1].strip().strip('"')
                break
    return url.rstrip("/")


def _env(key):
    for line in Path("/app/backend/.env").read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')


BASE = _base()
ADMIN = {"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}
DB = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]
DOCTOR_ID = "dr_c51d8b2a49"
CREATED_USERS, CREATED_ORDERS, CREATED_INV = [], [], []


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


def _login(c):
    r = requests.post(f"{BASE}/api/auth/login", json=c, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["session_token"]


def _signup():
    em = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "TEST_Laudo Cliente", "phone": "11987654321"}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    CREATED_USERS.append(j["user"]["user_id"])
    return j["session_token"], j["user"]


def _paid_order(uid, name="TEST_Laudo Cliente"):
    oid = f"ld_TEST_{uuid.uuid4().hex[:8]}"
    DB.laudo_orders.insert_one({"order_id": oid, "user_id": uid, "client_name": name, "doctor_id": DOCTOR_ID, "doctor_name": "Dr. Teste Médico",
                                "price": 1, "doctor_fee": 0, "asaas_payment_id": f"pay_TEST_{oid}", "status": "pago", "scheduled_at": None,
                                "created_at": datetime.now(timezone.utc)})
    CREATED_ORDERS.append(oid)
    return oid


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for o in CREATED_ORDERS:
        DB.laudo_orders.delete_one({"order_id": o})
    for u in CREATED_USERS:
        DB.users.delete_one({"user_id": u})
        DB.notifications.delete_many({"user_id": u})
    for p in CREATED_INV:
        DB.invoices.delete_one({"payment_id": p})
    DB.notifications.delete_many({"title": "Nova consulta agendada", "body": {"$regex": "^TEST_"}})


# ---- schedule over public URL: Google NOT connected -> works, no event fields
class TestScheduleNoGoogle:
    def test_schedule_without_google(self):
        assert not (DB.app_settings.find_one({"key": "google"}) or {}).get("refresh_token"), "google connected in preview?"
        tok, u = _signup()
        oid = _paid_order(u["user_id"])
        slots = requests.get(f"{BASE}/api/laudo/orders/{oid}/slots", headers=_h(tok), timeout=30).json()
        assert slots and slots[0]["slots"], slots
        s = slots[0]["slots"][0]["start"]
        r = requests.post(f"{BASE}/api/laudo/orders/{oid}/schedule", headers=_h(tok), json={"slot_start": s}, timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["status"] == "agendado"
        assert "google_event_id" not in j and "meet_url" not in j
        db_o = DB.laudo_orders.find_one({"order_id": oid})
        assert db_o["status"] == "agendado" and db_o["scheduled_at"] is not None
        assert "google_event_id" not in db_o
        # reschedule to another slot also fine
        s2 = slots[0]["slots"][1]["start"] if len(slots[0]["slots"]) > 1 else slots[1]["slots"][0]["start"]
        r2 = requests.post(f"{BASE}/api/laudo/orders/{oid}/schedule", headers=_h(tok), json={"slot_start": s2}, timeout=30)
        assert r2.status_code == 200, r2.text


# ---- in-process tests with mocked Google
sys.path.insert(0, "/app/backend")


@pytest.fixture(scope="module")
def srv():
    import server
    return server


def _fresh_db(srv):
    # motor binds to the event loop of first use; give each asyncio.run its own client
    from motor.motor_asyncio import AsyncIOMotorClient
    srv.client = AsyncIOMotorClient(_env("MONGO_URL"))
    srv.db = srv.client[_env("DB_NAME")]


class TestGcalMocked:
    def test_create_then_move_and_demo_not_invited(self, srv, monkeypatch):
        import httpx
        calls = {"create": [], "move": []}

        async def fake_settings():
            return {"key": "google", "refresh_token": "TEST_rt"}

        def fake_create(rt, title, desc, start, attendees, booking_id, minutes=60, location=""):
            calls["create"].append(dict(rt=rt, title=title, start=start, attendees=attendees, booking_id=booking_id, minutes=minutes, location=location))
            return {"event_id": "TEST_ev_1", "meet_url": "https://meet.google.com/tst-abcd-efg", "html_link": None}

        def fake_move(rt, event_id, start, minutes=60):
            calls["move"].append(dict(event_id=event_id, start=start, minutes=minutes))

        monkeypatch.setattr(srv, "_google_settings", fake_settings)
        monkeypatch.setattr(srv, "_gcal_create_sync", fake_create)
        monkeypatch.setattr(srv, "_gcal_move_sync", fake_move)
        tok, u = _signup()
        oid = _paid_order(u["user_id"])

        async def run():
            _fresh_db(srv)
            tr = httpx.ASGITransport(app=srv.app)
            async with httpx.AsyncClient(transport=tr, base_url="http://t") as c:
                slots = (await c.get(f"/api/laudo/orders/{oid}/slots", headers=_h(tok))).json()
                flat = [s["start"] for d in slots for s in d["slots"]]
                r1 = await c.post(f"/api/laudo/orders/{oid}/schedule", headers=_h(tok), json={"slot_start": flat[0]})
                r2 = await c.post(f"/api/laudo/orders/{oid}/schedule", headers=_h(tok), json={"slot_start": flat[1]})
                # demo client: not invited
                d = await srv.db.doctors.find_one({"doctor_id": DOCTOR_ID}, {"_id": 0})
                res_demo = await srv._laudo_gcal_sync({"order_id": "ld_TEST_demo_nostore", "client_name": "Cliente Demonstração", "doctor_name": d["name"],
                                                        "scheduled_at": datetime.now(timezone.utc) + timedelta(days=3)}, d,
                                                       {"email": "revisao@aposentei.com", "is_demo": True, "name": "Demo"})
                return r1, r2, flat, res_demo

        r1, r2, flat, res_demo = asyncio.run(run())
        assert r1.status_code == 200, r1.text
        j1 = r1.json()
        assert j1["google_event_id"] == "TEST_ev_1" and j1["meet_url"].startswith("https://meet.google.com/")
        c0 = calls["create"][0]
        assert c0["minutes"] == 30 and c0["rt"] == "TEST_rt" and c0["booking_id"] == oid
        assert c0["attendees"] == ["medico@aposentei.com", u["email"]], c0["attendees"]
        assert c0["location"] == "Consultório Exemplo, São Paulo", c0["location"]
        db_o = DB.laudo_orders.find_one({"order_id": oid})
        assert db_o["google_event_id"] == "TEST_ev_1" and db_o["meet_url"] == "https://meet.google.com/tst-abcd-efg"
        # reschedule -> move, no new create
        assert r2.status_code == 200, r2.text
        assert len(calls["move"]) == 1 and calls["move"][0]["event_id"] == "TEST_ev_1" and calls["move"][0]["minutes"] == 30
        assert r2.json()["meet_url"] == "https://meet.google.com/tst-abcd-efg"
        # demo
        demo_call = calls["create"][-1]
        assert len(calls["create"]) == 2
        assert "revisao@aposentei.com" not in [a for a in demo_call["attendees"] if a]
        assert demo_call["attendees"][0] == "medico@aposentei.com"

    def test_gcal_error_does_not_break_schedule(self, srv, monkeypatch):
        import httpx

        async def fake_settings():
            return {"key": "google", "refresh_token": "TEST_rt"}

        def boom(*a, **k):
            raise RuntimeError("TEST_google_down")

        monkeypatch.setattr(srv, "_google_settings", fake_settings)
        monkeypatch.setattr(srv, "_gcal_create_sync", boom)
        tok, u = _signup()
        oid = _paid_order(u["user_id"])

        async def run():
            _fresh_db(srv)
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=srv.app), base_url="http://t") as c:
                slots = (await c.get(f"/api/laudo/orders/{oid}/slots", headers=_h(tok))).json()
                flat = [s["start"] for d in slots for s in d["slots"]]
                return await c.post(f"/api/laudo/orders/{oid}/schedule", headers=_h(tok), json={"slot_start": flat[-1]})

        r = asyncio.run(run())
        assert r.status_code == 200, r.text
        assert r.json()["status"] == "agendado"


class TestSendEmailDemo:
    def test_demo_skipped_normal_sent(self, srv, monkeypatch):
        import httpx
        posted = []

        class FakeResp:
            status_code = 200

            def json(self):
                return {"id": "TEST_mail"}

        class FakeClient:
            def __init__(self, *a, **k):
                pass

            async def __aenter__(self):
                return self

            async def __aexit__(self, *a):
                return False

            async def post(self, url, **k):
                posted.append(k.get("json", {}).get("to"))
                return FakeResp()

        monkeypatch.setattr(srv.httpx, "AsyncClient", FakeClient)

        async def run():
            _fresh_db(srv)
            a = await srv.send_email(to="revisao@aposentei.com", subject="TEST assunto", html="<p>ola</p>")
            b = await srv.send_email(to="REVISAO@aposentei.com", subject="TEST assunto", html="<p>ola</p>")
            c = await srv.send_email(to="teste@inssfacil.com", subject="TEST assunto", html="<p>ola</p>")
            return a, b, c

        a, b, c = asyncio.run(run())
        assert a is None and b is None
        assert c == "TEST_mail"
        assert posted == [["teste@inssfacil.com"]], posted


class TestNfRetryable:
    def test_unit(self, srv):
        now = datetime.now(timezone.utc)
        assert srv._nf_retryable({"status": "ERRO_ENVIO"}) is True
        assert srv._nf_retryable({"status": "ENVIANDO", "updated_at": now - timedelta(minutes=11)}) is True
        assert srv._nf_retryable({"status": "ENVIANDO", "updated_at": (now - timedelta(minutes=11)).replace(tzinfo=None)}) is True
        assert srv._nf_retryable({"status": "ENVIANDO", "created_at": now - timedelta(minutes=30)}) is True
        assert srv._nf_retryable({"status": "ENVIANDO", "updated_at": now - timedelta(minutes=2)}) is False
        assert srv._nf_retryable({"status": "SCHEDULED", "updated_at": now - timedelta(hours=2)}) is False
        assert srv._nf_retryable(None) is False

    def test_admin_retry_api(self):
        tok = _login(ADMIN)
        now = datetime.now(timezone.utc)
        cases = [("ENVIANDO", now - timedelta(minutes=15), 200), ("ENVIANDO", now - timedelta(minutes=1), 409), ("ERRO_ENVIO", now, 200)]
        for st, t, exp in cases:
            pid = f"pay_TEST_{uuid.uuid4().hex[:8]}"
            CREATED_INV.append(pid)
            DB.invoices.insert_one({"payment_id": pid, "invoice_id": None, "status": st, "value": 1.0, "description": "TEST_nf", "created_at": t, "updated_at": t})
            r = requests.post(f"{BASE}/api/admin/invoices/{pid}/retry", headers=_h(tok), timeout=30)
            assert r.status_code == exp, (st, r.status_code, r.text)
