# Iteration 45: doctor own agenda (availability), slots from doctor agenda, laudo order 3-day expiry, NF config (admin)
import os
import random
import uuid
from datetime import datetime, timezone, timedelta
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
DOCTOR = {"email": "medico@aposentei.com", "password": "Medico2026"}
DB = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]
CREATED_USERS, CREATED_ORDERS = [], []
TZ_BR = timezone(timedelta(hours=-3))


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


def _cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def _login(c):
    r = requests.post(f"{BASE}/api/auth/login", json=c, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["session_token"]


def _signup_with_cpf(tag):
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": f"TEST_{tag} Silva"}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    uid = d["user"]["user_id"]
    CREATED_USERS.append(uid)
    DB.users.update_one({"user_id": uid}, {"$set": {"cpf": _cpf(), "phone": "11999998888"}})
    return d["session_token"], uid


@pytest.fixture(scope="module")
def admin_tok():
    return _login(ADMIN)


@pytest.fixture(scope="module")
def doc_tok():
    return _login(DOCTOR)


@pytest.fixture(scope="module")
def doctor():
    dr = DB.doctors.find_one({"email": "medico@aposentei.com"}, {"_id": 0})
    assert dr, "Dr. Teste Médico missing"
    return dr


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    dr = DB.doctors.find_one({"email": "medico@aposentei.com"}, {"_id": 0, "availability": 1})
    orig_av = (dr or {}).get("availability")
    yield
    for oid in CREATED_ORDERS:
        DB.laudo_orders.delete_one({"order_id": oid})
    for uid in CREATED_USERS:
        for c in ("triages", "user_sessions", "notifications", "laudo_orders"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    DB.doctors.update_many({"email": "medico@aposentei.com"}, {"$set": {"active": True, "availability": orig_av or []}})


# --- doctor availability
class TestDoctorAvailability:
    def test_get_availability(self, doc_tok):
        r = requests.get(f"{BASE}/api/doctor/availability", headers=_h(doc_tok), timeout=30)
        assert r.status_code == 200, r.text
        av = r.json()["availability"]
        print("current availability:", av)
        assert isinstance(av, list)

    def test_non_doctor_forbidden(self, admin_tok):
        tok = _login({"email": "teste@inssfacil.com", "password": "teste123"})
        assert requests.get(f"{BASE}/api/doctor/availability", headers=_h(tok), timeout=30).status_code == 403
        assert requests.put(f"{BASE}/api/doctor/availability", headers=_h(tok), json={"availability": []}, timeout=30).status_code == 403

    @pytest.mark.parametrize("row", [
        {"weekday": 0, "start": "10:00", "end": "08:00"},
        {"weekday": 7, "start": "08:00", "end": "10:00"},
        {"weekday": 1, "start": "25:00", "end": "26:00"},
        {"weekday": 1, "start": "08:00", "end": "08:15"},
        {"weekday": "x", "start": "08:00", "end": "10:00"},
    ])
    def test_invalid_rows(self, doc_tok, row):
        r = requests.put(f"{BASE}/api/doctor/availability", headers=_h(doc_tok), json={"availability": [row]}, timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "horario_invalido", r.text

    def test_put_and_persist(self, doc_tok):
        rows = [{"weekday": 0, "start": "08:00", "end": "10:00"}, {"weekday": 2, "start": "14:00", "end": "16:00"}, {"weekday": 4, "start": "09:00", "end": "10:30"}]
        r = requests.put(f"{BASE}/api/doctor/availability", headers=_h(doc_tok), json={"availability": rows}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["availability"] == rows
        g = requests.get(f"{BASE}/api/doctor/availability", headers=_h(doc_tok), timeout=30).json()
        assert g["availability"] == rows


# --- slots + schedule + expiry
class TestLaudoSlotsAndExpiry:
    def test_slots_from_agenda_and_schedule(self, doc_tok, doctor):
        rows = [{"weekday": 0, "start": "08:00", "end": "10:00"}, {"weekday": 2, "start": "14:00", "end": "16:00"}]
        assert requests.put(f"{BASE}/api/doctor/availability", headers=_h(doc_tok), json={"availability": rows}, timeout=30).status_code == 200
        tok, uid = _signup_with_cpf("Slots")
        r = requests.post(f"{BASE}/api/laudo/orders", headers=_h(tok), json={"doctor_id": doctor["doctor_id"]}, timeout=90)
        assert r.status_code == 200, r.text
        o = r.json()
        CREATED_ORDERS.append(o["order_id"])
        days = requests.get(f"{BASE}/api/laudo/orders/{o['order_id']}/slots", headers=_h(tok), timeout=30)
        assert days.status_code == 200, days.text
        days = days.json()
        assert days, "no days returned"
        print("first days:", [(d["date"], d["label"], [s["label"] for s in d["slots"]]) for d in days[:3]])
        limit = datetime.now(timezone.utc) + timedelta(hours=2)
        for d in days:
            assert set(d.keys()) >= {"date", "label", "slots"}
            for s in d["slots"]:
                st = datetime.fromisoformat(s["start"])
                local = st.astimezone(TZ_BR)
                assert local.weekday() in (0, 2), s
                assert st > limit
                if local.weekday() == 0:
                    assert s["label"] in ("08:00", "08:30", "09:00", "09:30"), s
                else:
                    assert s["label"] in ("14:00", "14:30", "15:00", "15:30"), s
                assert s["label"] == local.strftime("%H:%M")
        # 404 for other user's order
        other, _ = _signup_with_cpf("Other")
        assert requests.get(f"{BASE}/api/laudo/orders/{o['order_id']}/slots", headers=_h(other), timeout=30).status_code == 404
        # pay
        DB.laudo_orders.update_one({"order_id": o["order_id"]}, {"$set": {"status": "pago"}})
        # outside agenda: a Tuesday 11:00 local
        nxt = datetime.now(TZ_BR) + timedelta(days=3)
        while nxt.weekday() != 1:
            nxt += timedelta(days=1)
        bad = nxt.replace(hour=11, minute=0, second=0, microsecond=0)
        rb = requests.post(f"{BASE}/api/laudo/orders/{o['order_id']}/schedule", headers=_h(tok), json={"slot_start": bad.isoformat()}, timeout=30)
        assert rb.status_code == 409 and rb.json()["detail"] == "horario_indisponivel", rb.text
        # inside agenda
        chosen = days[0]["slots"][0]["start"]
        rs = requests.post(f"{BASE}/api/laudo/orders/{o['order_id']}/schedule", headers=_h(tok), json={"slot_start": chosen}, timeout=30)
        assert rs.status_code == 200 and rs.json()["status"] == "agendado", rs.text
        assert DB.laudo_orders.find_one({"order_id": o["order_id"]})["status"] == "agendado"
        # booked slot removed for another client
        tok2, _ = _signup_with_cpf("Slots2")
        r2 = requests.post(f"{BASE}/api/laudo/orders", headers=_h(tok2), json={"doctor_id": doctor["doctor_id"]}, timeout=90)
        assert r2.status_code == 200, r2.text
        o2 = r2.json()
        CREATED_ORDERS.append(o2["order_id"])
        days2 = requests.get(f"{BASE}/api/laudo/orders/{o2['order_id']}/slots", headers=_h(tok2), timeout=30).json()
        starts2 = {s["start"] for d in days2 for s in d["slots"]}
        assert chosen not in starts2, "booked slot still offered"
        DB.laudo_orders.update_one({"order_id": o2["order_id"]}, {"$set": {"status": "pago"}})
        rc = requests.post(f"{BASE}/api/laudo/orders/{o2['order_id']}/schedule", headers=_h(tok2), json={"slot_start": chosen}, timeout=30)
        assert rc.status_code == 409 and rc.json()["detail"] == "horario_indisponivel", rc.text
        # Z-suffix format of a free slot should also work
        z = datetime.fromisoformat(days2[0]["slots"][-1]["start"]).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        rz = requests.post(f"{BASE}/api/laudo/orders/{o2['order_id']}/schedule", headers=_h(tok2), json={"slot_start": z}, timeout=30)
        assert rz.status_code == 200, rz.text

    def test_empty_agenda_no_slots(self, doc_tok, doctor):
        assert requests.put(f"{BASE}/api/doctor/availability", headers=_h(doc_tok), json={"availability": []}, timeout=30).status_code == 200
        tok, _ = _signup_with_cpf("Empty")
        r = requests.post(f"{BASE}/api/laudo/orders", headers=_h(tok), json={"doctor_id": doctor["doctor_id"]}, timeout=90)
        assert r.status_code == 200, r.text
        CREATED_ORDERS.append(r.json()["order_id"])
        assert requests.get(f"{BASE}/api/laudo/orders/{r.json()['order_id']}/slots", headers=_h(tok), timeout=30).json() == []
        requests.put(f"{BASE}/api/doctor/availability", headers=_h(doc_tok), json={"availability": [{"weekday": 0, "start": "08:00", "end": "10:00"}, {"weekday": 2, "start": "14:00", "end": "16:00"}]}, timeout=30)

    def test_expiry_after_3_days(self, doctor):
        tok, uid = _signup_with_cpf("Exp")
        r = requests.post(f"{BASE}/api/laudo/orders", headers=_h(tok), json={"doctor_id": doctor["doctor_id"]}, timeout=90)
        assert r.status_code == 200, r.text
        o = r.json()
        CREATED_ORDERS.append(o["order_id"])
        r409 = requests.post(f"{BASE}/api/laudo/orders", headers=_h(tok), json={"doctor_id": doctor["doctor_id"]}, timeout=30)
        assert r409.status_code == 409 and r409.json()["detail"] == "pedido_em_aberto"
        # 2 days old -> stays open
        DB.laudo_orders.update_one({"order_id": o["order_id"]}, {"$set": {"created_at": datetime.now(timezone.utc) - timedelta(days=2)}})
        off = requests.get(f"{BASE}/api/laudo/offer", headers=_h(tok), timeout=30).json()
        assert next(x for x in off["orders"] if x["order_id"] == o["order_id"])["status"] == "aguardando_pagamento"
        # 4 days old -> expires
        DB.laudo_orders.update_one({"order_id": o["order_id"]}, {"$set": {"created_at": datetime.now(timezone.utc) - timedelta(days=4)}})
        off = requests.get(f"{BASE}/api/laudo/offer", headers=_h(tok), timeout=30)
        assert off.status_code == 200
        st = next(x for x in off.json()["orders"] if x["order_id"] == o["order_id"])["status"]
        assert st == "expirado", st
        assert "não se responsabiliza pelos atos" in off.json()["doctor_disclaimer"]
        r2 = requests.post(f"{BASE}/api/laudo/orders", headers=_h(tok), json={"doctor_id": doctor["doctor_id"]}, timeout=90)
        assert r2.status_code == 200, r2.text
        CREATED_ORDERS.append(r2.json()["order_id"])

    def test_expiry_on_create_directly(self, doctor):
        tok, uid = _signup_with_cpf("Exp2")
        r = requests.post(f"{BASE}/api/laudo/orders", headers=_h(tok), json={"doctor_id": doctor["doctor_id"]}, timeout=90)
        assert r.status_code == 200, r.text
        CREATED_ORDERS.append(r.json()["order_id"])
        DB.laudo_orders.update_one({"order_id": r.json()["order_id"]}, {"$set": {"created_at": datetime.now(timezone.utc) - timedelta(days=3, hours=1)}})
        r2 = requests.post(f"{BASE}/api/laudo/orders", headers=_h(tok), json={"doctor_id": doctor["doctor_id"]}, timeout=90)
        assert r2.status_code == 200, r2.text
        CREATED_ORDERS.append(r2.json()["order_id"])
        assert DB.laudo_orders.find_one({"order_id": r.json()["order_id"]})["status"] == "expirado"


# --- NF config
class TestNFConfig:
    def test_nf_config_roundtrip(self, admin_tok):
        g = requests.get(f"{BASE}/api/admin/config", headers=_h(admin_tok), timeout=30).json()
        assert "nf_enabled" in g and "nf_service_code" in g and "nf_iss_pct" in g, g
        orig = {k: g.get(k) for k in ("nf_enabled", "nf_service_code", "nf_service_name", "nf_iss_pct")}
        try:
            p = requests.put(f"{BASE}/api/admin/config", headers=_h(admin_tok), json={"nf_enabled": True, "nf_service_code": " 01.07 ", "nf_service_name": "TEST_Consultoria", "nf_iss_pct": "2,5"}, timeout=30)
            assert p.status_code == 200, p.text
            g2 = requests.get(f"{BASE}/api/admin/config", headers=_h(admin_tok), timeout=30).json()
            assert g2["nf_enabled"] is True and g2["nf_service_code"] == "01.07" and g2["nf_iss_pct"] == 2.5 and g2["nf_service_name"] == "TEST_Consultoria", g2
            bad = requests.put(f"{BASE}/api/admin/config", headers=_h(admin_tok), json={"nf_iss_pct": 15}, timeout=30)
            assert bad.status_code == 400 and bad.json()["detail"] == "nf_iss_pct_invalido"
        finally:
            requests.put(f"{BASE}/api/admin/config", headers=_h(admin_tok), json={"nf_enabled": False, "nf_service_code": "", "nf_service_name": orig.get("nf_service_name") or "", "nf_iss_pct": orig.get("nf_iss_pct") or 0}, timeout=30)
        g3 = requests.get(f"{BASE}/api/admin/config", headers=_h(admin_tok), timeout=30).json()
        assert g3["nf_enabled"] is False and g3["nf_service_code"] == ""

    def test_nf_config_requires_admin(self):
        tok = _login({"email": "teste@inssfacil.com", "password": "teste123"})
        assert requests.get(f"{BASE}/api/admin/config", headers=_h(tok), timeout=30).status_code in (401, 403)
