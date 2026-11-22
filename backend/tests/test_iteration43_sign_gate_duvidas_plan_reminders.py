# Iteration 43: meeting gate by contract signature, "duvidas" meeting with team, plan reminders (kind 'plans')
import io
import os
import uuid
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
CREATED_USERS, CREATED_APPTS = [], []
DB = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


def _signup(tag="Gate"):
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": f"TEST_{tag}"}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED_USERS.append(d["user"]["user_id"])
    return d["session_token"], d["user"]["user_id"]


def _triage(tok):
    r = requests.post(f"{BASE}/api/triage", headers=_h(tok), json={"tem_doenca_ou_acidente": True, "idade": 40, "sexo": "F"}, timeout=60)
    assert r.status_code == 200, r.text


def _adhesion(tok, with_lawyer):
    r = requests.post(f"{BASE}/api/adhesion", headers=_h(tok), json={"with_lawyer": with_lawyer, "accepted": True, "authorize_discount": True}, timeout=60)
    assert r.status_code == 200, r.text


def _slot(tok, idx=-1):
    r = requests.get(f"{BASE}/api/slots", headers=_h(tok), timeout=30)
    assert r.status_code == 200
    days = [d for d in r.json() if d["slots"]]
    assert days, "no slots"
    return days[0]["slots"][idx]["start"]


def _jpeg():
    from PIL import Image
    import random
    img = Image.new("RGB", (300, 300))
    img.putdata([(random.randint(0, 255), random.randint(0, 255), random.randint(0, 255)) for _ in range(300 * 300)])
    b = io.BytesIO()
    img.save(b, format="JPEG", quality=90)
    return b.getvalue()


@pytest.fixture(scope="module")
def admin_tok():
    r = requests.post(f"{BASE}/api/auth/login", json=ADMIN, timeout=30)
    assert r.status_code == 200
    return r.json()["session_token"]


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for aid in CREATED_APPTS:
        DB.appointments.delete_one({"appointment_id": aid})
    for uid in CREATED_USERS:
        for c in ("triages", "adhesions", "gov_credentials", "user_sessions", "documents", "appointments", "notifications", "signatures", "declarations", "cases"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


# --- Meeting eligibility gated by contract signature
class TestSignatureGate:
    def test_reasons_and_gate(self):
        tok, uid = _signup()
        assert requests.get(f"{BASE}/api/meeting-eligibility", headers=_h(tok), timeout=30).json()["reason"] == "falta_analise"
        _triage(tok)
        assert requests.get(f"{BASE}/api/meeting-eligibility", headers=_h(tok), timeout=30).json()["reason"] == "falta_apoio_juridico"
        _adhesion(tok, True)
        n = DB.documents.count_documents({"user_id": uid, "kind": "contrato_adesao", "generated": True})
        assert n >= 1, "contrato_adesao not generated"
        d = requests.get(f"{BASE}/api/meeting-eligibility", headers=_h(tok), timeout=30).json()
        assert d["eligible"] is False and d["reason"] == "falta_assinatura" and d["signed"] is False and d["with_lawyer"] is True
        slot = _slot(tok)
        r1 = requests.post(f"{BASE}/api/help-requests", headers=_h(tok), json={"step": "TEST", "slot_start": slot}, timeout=30)
        assert r1.status_code == 403 and r1.json()["detail"] == "falta_assinatura", r1.text
        r2 = requests.post(f"{BASE}/api/appointments", headers=_h(tok), json={"lawyer_id": "x", "scheduled_at": slot}, timeout=30)
        assert r2.status_code == 403 and r2.json()["detail"] == "falta_assinatura", r2.text
        # sign via real endpoint
        rs = requests.post(f"{BASE}/api/legal-docs/sign", headers=_h(tok), files={"selfie": ("s.jpg", _jpeg(), "image/jpeg")},
                           data={"full_name": "TEST Gate Assinante", "consent": "true"}, timeout=90)
        assert rs.status_code == 200, rs.text
        d2 = requests.get(f"{BASE}/api/meeting-eligibility", headers=_h(tok), timeout=30).json()
        assert d2["eligible"] is True and d2["reason"] is None and d2["signed"] is True
        r3 = requests.post(f"{BASE}/api/help-requests", headers=_h(tok), json={"step": "TEST_step", "slot_start": slot}, timeout=60)
        assert r3.status_code == 200, r3.text
        CREATED_APPTS.append(r3.json()["appointment_id"])
        assert r3.json()["source"] == "help"


# --- "Dúvidas sobre a contratação" meeting with the team
class TestDuvidas:
    def test_duvidas_without_plan(self):
        tok, uid = _signup("Duv")
        slot = _slot(tok)
        r = requests.post(f"{BASE}/api/help-requests", headers=_h(tok), json={"step": "Dúvidas sobre a contratação", "slot_start": slot, "purpose": "duvidas", "lawyer_id": "ignored"}, timeout=60)
        assert r.status_code == 200, r.text
        a = r.json()
        CREATED_APPTS.append(a["appointment_id"])
        assert a["source"] == "duvidas"
        assert a["topic"] == "Dúvidas sobre a contratação"
        assert a["lawyer_name"] == "Equipe Aposentei!"
        assert a["status"] == "confirmado"
        assert a["meet_link"] and a["meet_link"].startswith("http")
        assert a["lawyer_id"] is None
        mine = requests.get(f"{BASE}/api/appointments", headers=_h(tok), timeout=30).json()
        assert any(x["appointment_id"] == a["appointment_id"] for x in mine)
        # second attempt -> 409
        slot2 = _slot(tok, 0)
        r2 = requests.post(f"{BASE}/api/help-requests", headers=_h(tok), json={"step": "x", "slot_start": slot2, "purpose": "duvidas"}, timeout=30)
        assert r2.status_code == 409 and r2.json()["detail"] == "duvidas_ja_agendada", r2.text
        # cancel -> can book again
        rc = requests.post(f"{BASE}/api/appointments/{a['appointment_id']}/cancel", headers=_h(tok), timeout=30)
        assert rc.status_code == 200, rc.text
        r3 = requests.post(f"{BASE}/api/help-requests", headers=_h(tok), json={"step": "x", "slot_start": slot2, "purpose": "duvidas"}, timeout=60)
        assert r3.status_code == 200, r3.text
        CREATED_APPTS.append(r3.json()["appointment_id"])
        requests.post(f"{BASE}/api/appointments/{r3.json()['appointment_id']}/cancel", headers=_h(tok), timeout=30)

    def test_duvidas_invalid_slot(self):
        tok, _ = _signup("DuvSlot")
        r = requests.post(f"{BASE}/api/help-requests", headers=_h(tok), json={"step": "x", "slot_start": "2020-01-01T10:00:00-03:00", "purpose": "duvidas"}, timeout=30)
        assert r.status_code == 409 and r.json()["detail"] == "horario_indisponivel"

    def test_duvidas_requires_auth(self):
        r = requests.post(f"{BASE}/api/help-requests", json={"step": "x", "slot_start": "2030-01-01T10:00:00-03:00", "purpose": "duvidas"}, timeout=30)
        assert r.status_code == 401


# --- Plan reminders: in-app notification every 3 days, max 3
class TestPlanReminders:
    def _plans(self, tok):
        return [n for n in requests.get(f"{BASE}/api/notifications", headers=_h(tok), timeout=30).json() if n.get("kind") == "plans"]

    def test_reminder_cycle(self, admin_tok):
        tok, uid = _signup("Remind")
        tok2, uid2 = _signup("RemindAdh")
        _adhesion(tok2, False)
        tok3, uid3 = _signup("RemindNew")  # created now -> not eligible yet
        old = datetime.now(timezone.utc) - timedelta(days=2)
        DB.users.update_many({"user_id": {"$in": [uid, uid2]}}, {"$set": {"created_at": old}})
        run = lambda: requests.post(f"{BASE}/api/admin/notifications/run-nudges", headers=_h(admin_tok), timeout=120)
        r = run()
        assert r.status_code == 200, r.text
        p = self._plans(tok)
        assert len(p) == 1 and p[0]["title"] == "Conheça os planos do Aposentei!"
        assert self._plans(tok2) == []
        assert self._plans(tok3) == []
        assert DB.users.find_one({"user_id": uid})["plan_reminder_count"] == 1
        # again immediately -> no repeat
        run()
        assert len(self._plans(tok)) == 1
        # simulate 3+ days later, 3 times -> max 3
        for expected in (2, 3, 3):
            DB.users.update_one({"user_id": uid}, {"$set": {"plan_reminder_at": datetime.now(timezone.utc) - timedelta(days=3, minutes=5)}})
            run()
            assert len(self._plans(tok)) == expected
        titles = {n["title"] for n in self._plans(tok)}
        assert "Ainda com dúvidas sobre os planos?" in titles and "Seu pedido pode começar hoje" in titles

    def test_non_admin_forbidden(self):
        tok, _ = _signup("RemNA")
        r = requests.post(f"{BASE}/api/admin/notifications/run-nudges", headers=_h(tok), timeout=30)
        assert r.status_code in (401, 403)
