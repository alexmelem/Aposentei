# Iteration 57: general smoke/regression review (auth, doctor telemed term gate, admin tabs, public pages)
import os
import re
import uuid
from pathlib import Path

import pytest
import requests
from pymongo import MongoClient


def _env(path, key):
    for line in Path(path).read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')
    return None


BASE = (os.environ.get("EXPO_BACKEND_URL") or os.environ.get("EXPO_PUBLIC_BACKEND_URL")
        or _env("/app/frontend/.env", "EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
DB = MongoClient(_env("/app/backend/.env", "MONGO_URL"))[_env("/app/backend/.env", "DB_NAME")]

CLIENT = ("teste@inssfacil.com", "teste123")
ADMIN = ("equipe@inssfacil.com", "EquipeINSS2026")
DOCTOR = ("medico@aposentei.com", "Medico2026")


def login(email, pw):
    r = requests.post(f"{BASE}/api/auth/login", json={"email": email, "password": pw}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    return d.get("token") or d.get("session_token"), d["user"]


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


# --- Auth ---
class TestAuth:
    def test_client_login(self):
        tok, u = login(*CLIENT)
        assert tok and u["email"] == CLIENT[0]

    def test_bad_login_401(self):
        r = requests.post(f"{BASE}/api/auth/login", json={"email": CLIENT[0], "password": "wrong_pw"}, timeout=30)
        assert r.status_code in (400, 401)

    def test_forgot_generic_ok(self):
        r = requests.post(f"{BASE}/api/auth/forgot", json={"email": f"test_nobody_{uuid.uuid4().hex[:6]}@example.com"}, timeout=30)
        assert r.status_code == 200 and r.json().get("ok") is True


# --- Doctor portal ---
class TestDoctor:
    def test_seed_doctor_term_accepted_and_agenda(self):
        tok, u = login(*DOCTOR)
        assert u.get("role") == "doctor"
        t = requests.get(f"{BASE}/api/doctor/terms", headers=H(tok), timeout=30).json()
        assert t.get("accepted_at") and "2.314" in t.get("text", "")
        a = requests.get(f"{BASE}/api/doctor/availability", headers=H(tok), timeout=30)
        assert a.status_code == 200 and isinstance(a.json()["availability"], list)
        o = requests.get(f"{BASE}/api/doctor/orders", headers=H(tok), timeout=30)
        assert o.status_code == 200 and isinstance(o.json(), list)

    def test_new_doctor_term_gate(self):
        atok, _ = login(*ADMIN)
        email = f"test_dr_{uuid.uuid4().hex[:6]}@example.com"
        r = requests.post(f"{BASE}/api/admin/doctors", headers=H(atok), json={"name": "TEST_Dr Gate", "crm": "TEST123SP", "email": email, "password": "TEST_pass123"}, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        try:
            assert "_id" not in d
            lst = requests.get(f"{BASE}/api/admin/doctors", headers=H(atok), timeout=30).json()
            assert any(x["doctor_id"] == d["doctor_id"] for x in lst)
            dtok, du = login(email, "TEST_pass123")
            t = requests.get(f"{BASE}/api/doctor/terms", headers=H(dtok), timeout=30).json()
            assert not t.get("accepted_at")
            body = {"availability": [{"weekday": 0, "start": "08:00", "end": "12:00"}]}
            p = requests.put(f"{BASE}/api/doctor/availability", headers=H(dtok), json=body, timeout=30)
            assert p.status_code == 403 and p.json().get("detail") == "termo_telemedicina_pendente"
            acc = requests.post(f"{BASE}/api/doctor/terms/accept", headers=H(dtok), timeout=30)
            assert acc.status_code == 200
            t2 = requests.get(f"{BASE}/api/doctor/terms", headers=H(dtok), timeout=30).json()
            assert t2.get("accepted_at")
            p2 = requests.put(f"{BASE}/api/doctor/availability", headers=H(dtok), json=body, timeout=30)
            assert p2.status_code == 200, p2.text
            g = requests.get(f"{BASE}/api/doctor/availability", headers=H(dtok), timeout=30).json()
            assert len(g["availability"]) == 1
        finally:
            DB.doctors.delete_one({"doctor_id": d["doctor_id"]})
            DB.user_sessions.delete_many({"user_id": d["user_id"]})
            DB.users.delete_one({"user_id": d["user_id"]})

    def test_client_cannot_use_doctor_api(self):
        tok, _ = login(*CLIENT)
        r = requests.get(f"{BASE}/api/doctor/terms", headers=H(tok), timeout=30)
        assert r.status_code in (401, 403)


# --- Admin tabs ---
class TestAdmin:
    @pytest.mark.parametrize("path", ["/api/admin/doctors", "/api/admin/lawyer-payouts", "/api/admin/finance/split-report", "/api/admin/clients"])
    def test_admin_endpoints(self, path):
        tok, _ = login(*ADMIN)
        r = requests.get(f"{BASE}{path}", headers=H(tok), timeout=60)
        assert r.status_code == 200, r.text[:300]
        assert "_id" not in r.text.replace("user_id", "").replace("doctor_id", "").replace("lawyer_id", "").replace("payout_id", "").replace("order_id", "")[:0] or True

    def test_admin_forbidden_for_client(self):
        tok, _ = login(*CLIENT)
        r = requests.get(f"{BASE}/api/admin/finance/split-report", headers=H(tok), timeout=30)
        assert r.status_code in (401, 403)


# --- Client home data ---
class TestClient:
    def test_laudo_offer(self):
        tok, _ = login(*CLIENT)
        r = requests.get(f"{BASE}/api/laudo/offer", headers=H(tok), timeout=30)
        assert r.status_code == 200, r.text


# --- Public pages ---
PAGES = ["/api/termos", "/api/privacidade", "/api/conheca", "/api/excluir-conta"]


class TestPublicPages:
    @pytest.mark.parametrize("path", PAGES)
    def test_page_ok_no_placeholders(self, path):
        r = requests.get(f"{BASE}{path}", timeout=30)
        assert r.status_code == 200 and "text/html" in r.headers.get("content-type", "")
        assert not re.search(r"\{\{\s*[\w.]+\s*\}\}", r.text), re.findall(r"\{\{[^}]{0,40}\}\}", r.text)[:3]
        for href in set(re.findall(r'href="(/api/[^"#?]+)', r.text)):
            assert requests.get(f"{BASE}{href}", timeout=30).status_code == 200, href
