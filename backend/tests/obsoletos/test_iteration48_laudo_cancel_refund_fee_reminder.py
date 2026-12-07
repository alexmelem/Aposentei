# Iteration 48: consulta médica — cancelar (cliente/médico/equipe), estorno, prazo de 2 dias úteis, remarcar, lembrete D-1, repasse ao médico
import os
import sys
import uuid
import asyncio
from datetime import datetime, timedelta, timezone, date
from pathlib import Path
from zoneinfo import ZoneInfo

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
DOCTOR = {"email": "medico@aposentei.com", "password": "Medico2026"}
DB = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]
DOCTOR_ID = "dr_c51d8b2a49"
DOCTOR_UID = "user_9fbdf74ced59"
BRT = ZoneInfo("America/Sao_Paulo")
CREATED_USERS, CREATED_ORDERS = [], []
AVAIL = [{"weekday": 0, "start": "08:00", "end": "10:00"}, {"weekday": 2, "start": "14:00", "end": "16:00"}]


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


def _login(c):
    r = requests.post(f"{BASE}/api/auth/login", json=c, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["session_token"]


def _signup():
    em = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": em, "password": "TEST_pass123", "name": "TEST_Cancel Cliente", "phone": "11987654321"}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    CREATED_USERS.append(j["user"]["user_id"])
    return j["session_token"], j["user"]


def _brt(y, m, d, hh, mm=0):
    return datetime(y, m, d, hh, mm, tzinfo=BRT).astimezone(timezone.utc)


def _next_weekday(wd, min_days):
    d = datetime.now(BRT).date() + timedelta(days=min_days)
    while d.weekday() != wd:
        d += timedelta(days=1)
    return d


def _order(uid, status="agendado", when=None, **kw):
    oid = f"ld_TEST_{uuid.uuid4().hex[:8]}"
    doc = {"order_id": oid, "user_id": uid, "client_name": "TEST_Cancel Cliente", "doctor_id": DOCTOR_ID, "doctor_name": "Dr. Teste Médico",
           "price": 150.0, "doctor_fee": 100.0, "asaas_payment_id": f"demo_TEST_{oid}", "status": status, "scheduled_at": when,
           "google_event_id": "ev_TEST" if when else None, "created_at": datetime.now(timezone.utc)}
    doc.update(kw)
    DB.laudo_orders.insert_one(doc)
    CREATED_ORDERS.append(oid)
    return oid


def _far_ok():
    """Consulta com prazo de troca ainda aberto (>= 7 dias)."""
    d = datetime.now(BRT).date() + timedelta(days=10)
    return _brt(d.year, d.month, d.day, 15)


def _closed():
    """Consulta amanhã às 23h (BRT) — prazo de 2 dias úteis já passou."""
    d = datetime.now(BRT).date() + timedelta(days=1)
    return _brt(d.year, d.month, d.day, 23)


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for o in CREATED_ORDERS:
        DB.laudo_orders.delete_one({"order_id": o})
    for u in CREATED_USERS:
        DB.users.delete_one({"user_id": u})
        DB.user_sessions.delete_many({"user_id": u})
        DB.notifications.delete_many({"user_id": u})
    DB.notifications.delete_many({"user_id": DOCTOR_UID, "body": {"$regex": "TEST_"}})
    DB.doctors.update_one({"doctor_id": DOCTOR_ID}, {"$set": {"availability": AVAIL}})


@pytest.fixture(scope="module")
def client():
    return _signup()


@pytest.fixture(scope="module")
def admin_tok():
    return _login(ADMIN)


@pytest.fixture(scope="module")
def doctor_tok():
    return _login(DOCTOR)


sys.path.insert(0, "/app/backend")


@pytest.fixture(scope="module")
def srv():
    import server
    return server


def _fresh_db(srv):
    from motor.motor_asyncio import AsyncIOMotorClient
    srv.client = AsyncIOMotorClient(_env("MONGO_URL"))
    srv.db = srv.client[_env("DB_NAME")]


# ---- _laudo_deadline: 2 dias úteis antes (fim de semana e feriados nacionais fora)
class TestDeadline:
    def test_deadline_rules(self, srv):
        assert srv._laudo_deadline(_brt(2026, 11, 26, 10)) == date(2026, 11, 24)
        assert srv._laudo_deadline(_brt(2026, 11, 23, 10)) == date(2026, 11, 18)  # 20/11 feriado
        assert srv._laudo_deadline(_brt(2026, 11, 30, 8)) == date(2026, 11, 26)  # pula fim de semana
        assert srv._laudo_deadline(_brt(2027, 1, 4, 8)) == date(2026, 12, 30)  # 01/01 feriado, ano anterior
        assert srv._laudo_deadline(datetime(2026, 11, 26, 13, 0)) == date(2026, 11, 24)  # naive = UTC


# ---- GET /api/laudo/offer -> can_change, change_deadline, refund_allowed
class TestOfferFlags:
    def test_flags(self, client):
        tok, u = client
        ok, closed, paid = _order(u["user_id"], when=_far_ok()), _order(u["user_id"], when=_closed()), _order(u["user_id"], status="pago")
        r = requests.get(f"{BASE}/api/laudo/offer", headers=_h(tok), timeout=30)
        assert r.status_code == 200, r.text
        by = {o["order_id"]: o for o in r.json()["orders"]}
        assert by[ok]["can_change"] is True and by[ok]["refund_allowed"] is True
        assert len(by[ok]["change_deadline"]) == 10 and by[ok]["change_deadline"].count("/") == 2
        assert by[closed]["can_change"] is False and by[closed]["refund_allowed"] is False
        assert by[paid]["refund_allowed"] is True and "can_change" not in by[paid]
        for o in (ok, closed, paid):
            DB.laudo_orders.update_one({"order_id": o}, {"$set": {"status": "expirado"}})


# ---- POST /api/laudo/orders/{id}/cancel (cliente)
class TestClientCancel:
    def test_cancel_rebook(self, client):
        tok, u = client
        oid = _order(u["user_id"], when=_far_ok())
        r = requests.post(f"{BASE}/api/laudo/orders/{oid}/cancel", json={"refund": False}, headers=_h(tok), timeout=30)
        assert r.status_code == 200, r.text
        o = DB.laudo_orders.find_one({"order_id": oid})
        assert o["status"] == "pago" and o["scheduled_at"] is None and o["google_event_id"] is None and o["cancelled_by"] == "cliente"
        assert DB.notifications.find_one({"user_id": u["user_id"], "title": "Consulta médica cancelada"})
        assert DB.notifications.find_one({"user_id": DOCTOR_UID, "title": "Consulta cancelada", "body": {"$regex": "TEST_"}})
        # agora 'pago' sem data: refund:false -> 409 nao_agendado; refund:true -> reembolsado
        r = requests.post(f"{BASE}/api/laudo/orders/{oid}/cancel", json={"refund": False}, headers=_h(tok), timeout=30)
        assert r.status_code == 409 and r.json()["detail"] == "nao_agendado"
        r = requests.post(f"{BASE}/api/laudo/orders/{oid}/cancel", json={"refund": True}, headers=_h(tok), timeout=30)
        assert r.status_code == 200 and r.json()["status"] == "reembolsado"
        assert DB.laudo_orders.find_one({"order_id": oid})["status"] == "reembolsado"

    def test_cancel_refund_inside(self, client):
        tok, u = client
        oid = _order(u["user_id"], when=_far_ok())
        r = requests.post(f"{BASE}/api/laudo/orders/{oid}/cancel", json={"refund": True}, headers=_h(tok), timeout=30)
        assert r.status_code == 200, r.text
        o = DB.laudo_orders.find_one({"order_id": oid})
        assert o["status"] == "reembolsado" and o["cancelled_by"] == "cliente" and o.get("refunded_at")

    def test_cancel_outside_deadline(self, client):
        tok, u = client
        oid = _order(u["user_id"], when=_closed())
        for refund in (False, True):
            r = requests.post(f"{BASE}/api/laudo/orders/{oid}/cancel", json={"refund": refund}, headers=_h(tok), timeout=30)
            assert r.status_code == 409 and r.json()["detail"] == "prazo_encerrado"
        assert DB.laudo_orders.find_one({"order_id": oid})["status"] == "agendado"
        DB.laudo_orders.update_one({"order_id": oid}, {"$set": {"status": "expirado"}})

    def test_other_user_404(self, client):
        tok, _ = client
        oid = _order("user_TEST_other", when=_far_ok())
        r = requests.post(f"{BASE}/api/laudo/orders/{oid}/cancel", json={"refund": True}, headers=_h(tok), timeout=30)
        assert r.status_code == 404


# ---- POST /api/laudo/orders/{id}/schedule (remarcar)
class TestReschedule:
    def test_reschedule(self, client):
        tok, u = client
        DB.doctors.update_one({"doctor_id": DOCTOR_ID}, {"$set": {"availability": AVAIL}})
        closed = _order(u["user_id"], when=_closed())
        wed = _next_weekday(2, 3)
        slot = _brt(wed.year, wed.month, wed.day, 14, 30)
        r = requests.post(f"{BASE}/api/laudo/orders/{closed}/schedule", json={"slot_start": slot.isoformat()}, headers=_h(tok), timeout=30)
        assert r.status_code == 409 and r.json()["detail"] == "prazo_encerrado"
        DB.laudo_orders.update_one({"order_id": closed}, {"$set": {"status": "expirado"}})
        ok = _order(u["user_id"], when=_far_ok(), google_event_id=None)
        r = requests.post(f"{BASE}/api/laudo/orders/{ok}/schedule", json={"slot_start": slot.isoformat()}, headers=_h(tok), timeout=30)
        assert r.status_code == 200, r.text
        o = DB.laudo_orders.find_one({"order_id": ok})
        assert o["status"] == "agendado" and o["scheduled_at"].replace(tzinfo=timezone.utc) == slot
        DB.laudo_orders.update_one({"order_id": ok}, {"$set": {"status": "expirado"}})


# ---- POST /api/doctor/orders/{id}/cancel
class TestDoctorCancel:
    def test_doctor_cancel(self, client, doctor_tok):
        _, u = client
        oid = _order(u["user_id"], when=_closed())  # médico pode cancelar mesmo perto da data
        r = requests.post(f"{BASE}/api/doctor/orders/{oid}/cancel", headers=_h(doctor_tok), timeout=30)
        assert r.status_code == 200, r.text
        o = DB.laudo_orders.find_one({"order_id": oid})
        assert o["status"] == "pago" and o["cancelled_by"] == "medico" and o["scheduled_at"] is None
        r = requests.post(f"{BASE}/api/doctor/orders/{oid}/cancel", headers=_h(doctor_tok), timeout=30)
        assert r.status_code == 409

    def test_client_cannot_use_doctor_route(self, client):
        tok, u = client
        oid = _order(u["user_id"], when=_far_ok())
        r = requests.post(f"{BASE}/api/doctor/orders/{oid}/cancel", headers=_h(tok), timeout=30)
        assert r.status_code in (401, 403)


# ---- POST /api/admin/laudo-orders/{id}/cancel
class TestAdminCancel:
    def test_admin_cancel(self, client, admin_tok):
        _, u = client
        a = _order(u["user_id"], when=_closed())
        r = requests.post(f"{BASE}/api/admin/laudo-orders/{a}/cancel", json={"refund": False}, headers=_h(admin_tok), timeout=30)
        assert r.status_code == 200, r.text
        o = DB.laudo_orders.find_one({"order_id": a})
        assert o["status"] == "pago" and o["cancelled_by"] == "equipe"
        b = _order(u["user_id"], when=_closed())
        r = requests.post(f"{BASE}/api/admin/laudo-orders/{b}/cancel", json={"refund": True}, headers=_h(admin_tok), timeout=30)
        assert r.status_code == 200 and DB.laudo_orders.find_one({"order_id": b})["status"] == "reembolsado"
        for st in ("laudo_enviado", "medico_pago"):
            c = _order(u["user_id"], status=st, when=_far_ok())
            for refund in (False, True):
                r = requests.post(f"{BASE}/api/admin/laudo-orders/{c}/cancel", json={"refund": refund}, headers=_h(admin_tok), timeout=30)
                assert r.status_code == 409, (st, refund, r.text)

    def test_non_admin_403(self, client):
        tok, u = client
        oid = _order(u["user_id"], when=_far_ok())
        r = requests.post(f"{BASE}/api/admin/laudo-orders/{oid}/cancel", json={"refund": True}, headers=_h(tok), timeout=30)
        assert r.status_code == 403


# ---- PATCH /api/admin/laudo-orders/{id}/fee
class TestFee:
    def test_fee(self, client, admin_tok):
        tok, u = client
        oid = _order(u["user_id"], status="laudo_enviado", when=_far_ok())
        r = requests.patch(f"{BASE}/api/admin/laudo-orders/{oid}/fee", json={"doctor_fee": 80.5}, headers=_h(admin_tok), timeout=30)
        assert r.status_code == 200 and r.json()["doctor_fee"] == 80.5
        assert DB.laudo_orders.find_one({"order_id": oid})["doctor_fee"] == 80.5
        r = requests.patch(f"{BASE}/api/admin/laudo-orders/{oid}/fee", json={"doctor_fee": 150.01}, headers=_h(admin_tok), timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "repasse_maior_que_valor"
        r = requests.patch(f"{BASE}/api/admin/laudo-orders/{oid}/fee", json={"doctor_fee": -1}, headers=_h(admin_tok), timeout=30)
        assert r.status_code == 422
        r = requests.patch(f"{BASE}/api/admin/laudo-orders/{oid}/fee", json={"doctor_fee": 50}, headers=_h(tok), timeout=30)
        assert r.status_code == 403
        for st in ("medico_pago", "reembolsado", "expirado"):
            c = _order(u["user_id"], status=st)
            r = requests.patch(f"{BASE}/api/admin/laudo-orders/{c}/fee", json={"doctor_fee": 50}, headers=_h(admin_tok), timeout=30)
            assert r.status_code == 409, st
        r = requests.patch(f"{BASE}/api/admin/laudo-orders/ld_TEST_missing/fee", json={"doctor_fee": 50}, headers=_h(admin_tok), timeout=30)
        assert r.status_code == 404

    def test_pay_doctor_uses_order_fee(self, srv, monkeypatch, client):
        _, u = client
        oid = _order(u["user_id"], status="laudo_enviado", when=_far_ok(), doctor_fee=72.0)
        calls = []

        async def fake_asaas(method, path, body=None, params=None):
            calls.append((method, path, body))
            return {"id": "tr_TEST", "status": "PENDING"}
        monkeypatch.setattr(srv, "_asaas", fake_asaas)

        async def run():
            _fresh_db(srv)
            return await srv.admin_pay_doctor(oid, admin={"user_id": "TEST_admin", "email": "t@t"})
        res = asyncio.run(run())
        assert res["ok"] and calls[0][1] == "/transfers" and calls[0][2]["value"] == 72.0
        DB.audit_log.delete_many({"order_id": oid})


# ---- _laudo_cancel in-process: Google delete (sendUpdates=all), e-mails, estorno Asaas
class TestCancelInternals:
    def test_cancel_google_email_refund(self, srv, monkeypatch, client):
        _, u = client
        oid = _order(u["user_id"], when=_far_ok(), asaas_payment_id="pay_TEST_real")
        deleted, emails, asaas = [], [], []

        async def fake_settings():
            return {"refresh_token": "rt_TEST"}

        class Ev:
            def delete(self, **kw):
                deleted.append(kw)
                return self

            def execute(self):
                return {}

        class Svc:
            def events(self):
                return Ev()

        async def fake_email(*, to, subject, html, force=False):
            emails.append((to, subject))

        async def fake_asaas(method, path, body=None, params=None):
            asaas.append((method, path))
            return {"status": "REFUNDED"}
        monkeypatch.setattr(srv, "_google_settings", fake_settings)
        monkeypatch.setattr(srv, "_calendar_service", lambda rt: Svc())
        monkeypatch.setattr(srv, "send_email", fake_email)
        monkeypatch.setattr(srv, "_asaas", fake_asaas)
        monkeypatch.setenv("ASAAS_API_KEY", "$aact_hmlg_TEST")

        async def run():
            _fresh_db(srv)
            o = await srv.db.laudo_orders.find_one({"order_id": oid}, {"_id": 0})
            return await srv._laudo_cancel(o, "equipe", True)
        res = asyncio.run(run())
        assert res["status"] == "reembolsado"
        assert deleted and deleted[0]["eventId"] == "ev_TEST" and deleted[0]["sendUpdates"] == "all"
        assert asaas == [("POST", "/payments/pay_TEST_real/refund")]
        tos = {e[0] for e in emails}
        assert u["email"] in tos and "medico@aposentei.com" in tos


# ---- _laudo_reminders_once: lembrete D-1 uma única vez
class TestReminder:
    def test_reminder_once(self, srv, monkeypatch, client):
        _, u = client
        oid = _order(u["user_id"], when=datetime.now(timezone.utc) + timedelta(hours=20))
        far = _order(u["user_id"], when=datetime.now(timezone.utc) + timedelta(hours=30))
        emails = []

        async def fake_email(*, to, subject, html, force=False):
            emails.append((to, subject))
        monkeypatch.setattr(srv, "send_email", fake_email)

        async def run():
            _fresh_db(srv)
            await srv._laudo_reminders_once()
            await srv._laudo_reminders_once()
        asyncio.run(run())
        mine = [e for e in emails if e[0] == u["email"]]
        assert len(mine) == 1 and mine[0][1] == "Lembrete: sua consulta médica é amanhã"
        assert DB.notifications.count_documents({"user_id": u["user_id"], "title": "Lembrete: sua consulta médica é amanhã"}) == 1
        assert DB.laudo_orders.find_one({"order_id": oid}).get("reminder_day_sent_at")
        assert not DB.laudo_orders.find_one({"order_id": far}).get("reminder_day_sent_at")
        DB.laudo_orders.update_many({"order_id": {"$in": [oid, far]}}, {"$set": {"status": "expirado"}})
