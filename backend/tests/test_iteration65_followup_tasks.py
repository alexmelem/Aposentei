# Iteration 65: WhatsApp follow-up tasks (type 'followup') in GET /api/admin/tasks + done.
import os
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import unquote

import pytest
import requests
from pymongo import MongoClient

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
MONGO = MongoClient(os.environ.get("MONGO_URL", "mongodb://localhost:27017"))[os.environ.get("DB_NAME", "test_database")]

CREATED_USERS = []
CREATED_TRIAGES = []


def _login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["session_token"]}


def _signup(tag, phone="(91) 98806-5060"):
    email = f"TEST_it65_{tag}_{uuid.uuid4().hex[:6]}@exemplo.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "teste123", "name": f"TEST Iter65 {tag}", "phone": phone}, timeout=30)
    assert r.status_code == 200, r.text
    uid = r.json()["user"]["user_id"]
    CREATED_USERS.append(uid)
    return uid


def _triage(uid, days_ago, benefit="aposentadoria_idade"):
    tid = f"tri_TEST_it65_{uuid.uuid4().hex[:8]}"
    MONGO.triages.insert_one({"triage_id": tid, "user_id": uid, "answers": {}, "recommended_benefit": benefit,
                              "created_at": datetime.now(timezone.utc) - timedelta(days=days_ago)})
    CREATED_TRIAGES.append(tid)
    return tid


@pytest.fixture(scope="module")
def admin_h():
    h = _login("equipe@inssfacil.com", "EquipeINSS2026")
    yield h
    # cleanup only what we created
    for tid in CREATED_TRIAGES:
        MONGO.triages.delete_one({"triage_id": tid})
    for uid in CREATED_USERS:
        MONGO.task_done.delete_many({"task_id": f"followup:{uid}"})
        d = requests.delete(f"{API}/admin/clients/{uid}", headers=admin_h if False else h, timeout=30)
        print("cleanup", uid, d.status_code)
        MONGO.triages.delete_many({"user_id": uid})


@pytest.fixture(scope="module")
def scenario(admin_h):
    s = {}
    s["ok"] = _signup("ok")
    _triage(s["ok"], 2)
    s["recent"] = _signup("recent")
    _triage(s["recent"], 0.2)
    s["old"] = _signup("old")
    _triage(s["old"], 40)
    s["noph"] = _signup("noph")
    _triage(s["noph"], 2)
    MONGO.users.update_one({"user_id": s["noph"]}, {"$unset": {"phone": "", "whatsapp": ""}})
    s["adh"] = _signup("adh")
    _triage(s["adh"], 2)
    MONGO.adhesions.insert_one({"adhesion_id": f"adh_TEST_it65_{uuid.uuid4().hex[:6]}", "user_id": s["adh"], "rescinded_at": None,
                                "accepted_at": datetime.now(timezone.utc), "plan": "guiado", "with_lawyer": False})
    s["demo"] = _signup("demo")
    _triage(s["demo"], 2)
    MONGO.users.update_one({"user_id": s["demo"]}, {"$set": {"is_demo": True}})
    s["doc"] = _signup("doc")
    _triage(s["doc"], 2)
    MONGO.users.update_one({"user_id": s["doc"]}, {"$set": {"role": "doctor"}})
    yield s
    MONGO.adhesions.delete_many({"user_id": s["adh"], "adhesion_id": {"$regex": "^adh_TEST_it65_"}})
    MONGO.users.update_one({"user_id": s["doc"]}, {"$set": {"role": "user"}})


def _tasks(h):
    r = requests.get(f"{API}/admin/tasks", headers=h, timeout=60)
    assert r.status_code == 200, r.text
    return r.json()


def _fu(tasks, uid):
    return [t for t in tasks if t.get("task_id") == f"followup:{uid}"]


class TestFollowupTasks:
    def test_requires_admin(self):
        assert requests.get(f"{API}/admin/tasks", timeout=30).status_code in (401, 403)
        ch = _login("teste@inssfacil.com", "teste123")
        assert requests.get(f"{API}/admin/tasks", headers=ch, timeout=30).status_code in (401, 403)

    def test_followup_present_with_wa(self, admin_h, scenario):
        tasks = _tasks(admin_h)
        fu = _fu(tasks, scenario["ok"])
        assert len(fu) == 1, fu
        t = fu[0]
        assert t["type"] == "followup"
        assert t["label"] == "Chamar no WhatsApp: dúvidas e acompanhamento personalizado"
        assert t["wa"].startswith("https://wa.me/5591988065060?text=")
        msg = unquote(t["wa"].split("text=", 1)[1])
        assert "Olá, TEST!" in msg and "Ficou alguma dúvida?" in msg and "Aposentadoria por idade".lower() in msg.lower() or "aposentadoria" in msg.lower()
        assert "Fez a análise" in t["detail"]
        assert t["name"].startswith("TEST Iter65")
        print("WA msg:", msg)

    def test_recent_triage_excluded(self, admin_h, scenario):
        assert _fu(_tasks(admin_h), scenario["recent"]) == []

    def test_older_than_30_excluded(self, admin_h, scenario):
        assert _fu(_tasks(admin_h), scenario["old"]) == []

    def test_no_phone_excluded(self, admin_h, scenario):
        assert _fu(_tasks(admin_h), scenario["noph"]) == []

    def test_with_adhesion_excluded(self, admin_h, scenario):
        assert _fu(_tasks(admin_h), scenario["adh"]) == []

    def test_demo_excluded(self, admin_h, scenario):
        assert _fu(_tasks(admin_h), scenario["demo"]) == []

    def test_doctor_excluded(self, admin_h, scenario):
        assert _fu(_tasks(admin_h), scenario["doc"]) == []

    def test_no_admin_users_in_followups(self, admin_h, scenario):
        admins = {u["user_id"] for u in MONGO.users.find({"role": {"$in": ["admin", "doctor"]}}, {"user_id": 1})}
        fus = [t for t in _tasks(admin_h) if t["type"] == "followup"]
        assert not [t for t in fus if t["user_id"] in admins]
        assert all(t.get("wa", "").startswith("https://wa.me/55") for t in fus)

    def test_done_removes_followup(self, admin_h, scenario):
        uid = scenario["ok"]
        r = requests.post(f"{API}/admin/tasks/followup:{uid}/done", headers=admin_h, timeout=30)
        assert r.status_code == 200 and r.json().get("ok") is True
        assert _fu(_tasks(admin_h), uid) == []

    def test_done_requires_admin(self, scenario):
        ch = _login("teste@inssfacil.com", "teste123")
        r = requests.post(f"{API}/admin/tasks/followup:{scenario['ok']}/done", headers=ch, timeout=30)
        assert r.status_code in (401, 403)
