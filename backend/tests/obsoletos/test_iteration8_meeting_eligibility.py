# Iteration 8: meeting eligibility gating, fees config, adhesion %, admin requests docs/summary
import os
import uuid
import pytest
import requests
from pathlib import Path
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


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


def _signup():
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_Elig"}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED_USERS.append(d["user"]["user_id"])
    return d["session_token"]


def _triage(tok):
    r = requests.post(f"{BASE}/api/triage", headers=_h(tok), json={"tem_doenca_ou_acidente": True, "idade": 40, "sexo": "F"}, timeout=30)
    assert r.status_code == 200, r.text


def _adhesion(tok, with_lawyer):
    r = requests.post(f"{BASE}/api/adhesion", headers=_h(tok), json={"with_lawyer": with_lawyer, "accepted": True, "authorize_discount": True}, timeout=60)
    assert r.status_code == 200, r.text
    return r.json()


def _first_slot(tok):
    r = requests.get(f"{BASE}/api/slots", headers=_h(tok), timeout=30)
    assert r.status_code == 200
    days = r.json()
    assert days and days[0]["slots"], "no slots available"
    return days[0]["slots"][-1]["start"]


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    db = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]
    if CREATED_APPTS:
        db.appointments.delete_many({"appointment_id": {"$in": CREATED_APPTS}})
    for uid in CREATED_USERS:
        for c in ("triages", "adhesions", "gov_credentials", "user_sessions", "documents", "appointments"):
            db[c].delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid})


class TestConfigAndAdhesion:
    def test_config_fees(self):
        r = requests.get(f"{BASE}/api/config", timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["fee_self_pct"] == 10 and d["fee_lawyer_pct"] == 30

    def test_adhesion_self_10pct(self):
        tok = _signup()
        d = _adhesion(tok, False)
        assert d["percentage"] == 10 and d["with_lawyer"] is False


class TestEligibility:
    def test_new_user_falta_analise(self):
        tok = _signup()
        r = requests.get(f"{BASE}/api/meeting-eligibility", headers=_h(tok), timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["eligible"] is False and d["reason"] == "falta_analise" and d["gov_pending"] is True
        slot = _first_slot(tok)
        r1 = requests.post(f"{BASE}/api/help-requests", headers=_h(tok), json={"step": "TEST", "slot_start": slot}, timeout=30)
        assert r1.status_code == 403 and r1.json()["detail"] == "falta_analise"
        r2 = requests.post(f"{BASE}/api/appointments", headers=_h(tok), json={"lawyer_id": "x", "scheduled_at": slot}, timeout=30)
        assert r2.status_code == 403 and r2.json()["detail"] == "falta_analise"

    def test_triage_self_adhesion_falta_apoio(self):
        tok = _signup()
        _triage(tok)
        _adhesion(tok, False)
        d = requests.get(f"{BASE}/api/meeting-eligibility", headers=_h(tok), timeout=30).json()
        assert d["eligible"] is False and d["reason"] == "falta_apoio_juridico" and d["has_triage"] is True
        slot = _first_slot(tok)
        r1 = requests.post(f"{BASE}/api/help-requests", headers=_h(tok), json={"step": "TEST", "slot_start": slot}, timeout=30)
        assert r1.status_code == 403 and r1.json()["detail"] == "falta_apoio_juridico"

    def test_gov_pending_false_after_credentials(self):
        tok = _signup()
        r = requests.post(f"{BASE}/api/gov-credentials", headers=_h(tok), json={"login": "00000000000", "password": "x", "consent": True}, timeout=30)
        assert r.status_code == 200
        d = requests.get(f"{BASE}/api/meeting-eligibility", headers=_h(tok), timeout=30).json()
        assert d["gov_pending"] is False

    def test_eligible_with_lawyer_and_create(self):
        tok = _signup()
        _triage(tok)
        adh = _adhesion(tok, True)
        assert adh["percentage"] == 30
        d = requests.get(f"{BASE}/api/meeting-eligibility", headers=_h(tok), timeout=30).json()
        assert d["eligible"] is True and d["reason"] is None
        slot = _first_slot(tok)
        r = requests.post(f"{BASE}/api/help-requests", headers=_h(tok), json={"step": "TEST_step", "slot_start": slot, "note": "TEST"}, timeout=60)
        assert r.status_code == 200, r.text
        appt = r.json()
        CREATED_APPTS.append(appt["appointment_id"])
        mine = requests.get(f"{BASE}/api/appointments", headers=_h(tok), timeout=30).json()
        assert any(a["appointment_id"] == appt["appointment_id"] for a in mine)
        # admin sees it with summary + documents[]
        a = requests.post(f"{BASE}/api/auth/login", json=ADMIN, timeout=30).json()
        rows = requests.get(f"{BASE}/api/admin/requests", headers=_h(a["session_token"]), timeout=60).json()
        row = next(x for x in rows if x["appointment_id"] == appt["appointment_id"])
        assert isinstance(row["documents"], list)
        assert row["summary"] and "TEST_Elig" in row["summary"]
        assert all("documents" in x and "summary" in x for x in rows)
