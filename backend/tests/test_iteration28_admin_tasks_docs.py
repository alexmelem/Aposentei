# Iteration 28: GET /api/admin/tasks + POST done, BENEFIT_DOCS CTPS/CNIS separated, upload kind ctps. Run with -n 0.
import os, uuid
from datetime import datetime, timedelta, timezone
import pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = BASE_URL + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
CREATED, TASKS_DONE = [], []
NOW = datetime.now(timezone.utc)
S = {}


def _login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


def _signup(tag):
    email = f"test_iter28_{tag}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "Teste123!", "name": f"TEST_Iter28 {tag}"})
    assert r.status_code == 200, r.text
    d = r.json(); CREATED.append(d["user"]["user_id"])
    return {"uid": d["user"]["user_id"], "h": {"Authorization": f"Bearer {d['session_token']}"}}


def _adh(uid, days, **kw):
    aid = f"TEST_adh_{uuid.uuid4().hex[:8]}"
    DB.adhesions.insert_one({"adhesion_id": aid, "user_id": uid, "with_lawyer": False, "plan": "guiado", "price": 1621.0, "installments": 12,
                             "accepted": True, "accepted_at": NOW - timedelta(days=days), "rescinded_at": None, **kw})
    return aid


@pytest.fixture(scope="session", autouse=True)
def seed():
    a = _signup("adh"); S["adh"] = a; S["adh_id"] = _adh(a["uid"], 400)          # no case -> protocolo task (oldest)
    p = _signup("prep"); S["prep"] = p; S["prep_id"] = _adh(p["uid"], 300, with_lawyer=True)
    DB.cases.insert_one({"case_id": f"TEST_case_{uuid.uuid4().hex[:6]}", "user_id": p["uid"], "status": "em_preparacao", "created_at": NOW})
    g = _signup("going"); S["going"] = g; S["going_id"] = _adh(g["uid"], 350)  # case em_analise -> NOT a task
    DB.cases.insert_one({"case_id": f"TEST_case_{uuid.uuid4().hex[:6]}", "user_id": g["uid"], "status": "em_analise", "created_at": NOW})
    r = _signup("resc"); S["resc"] = r; S["resc_adh"] = _adh(r["uid"], 380, rescinded_at=NOW - timedelta(days=200))  # rescinded -> no protocolo
    S["resc_id"] = f"TEST_res_{uuid.uuid4().hex[:8]}"
    DB.rescissions.insert_one({"rescission_id": S["resc_id"], "user_id": r["uid"], "pct": 20, "fine": 300.0, "created_at": NOW - timedelta(days=200), "payment_id": None})
    c = _signup("cnis"); S["cnis"] = c; S["cnis_pay"] = f"TEST_pay_{uuid.uuid4().hex[:8]}"
    DB.cnis_support.insert_one({"user_id": c["uid"], "asaas_payment_id": S["cnis_pay"], "value": 100.0, "status": "pago", "created_at": NOW - timedelta(days=251), "paid_at": NOW - timedelta(days=250)})
    S["cnis_wait"] = f"TEST_pay_{uuid.uuid4().hex[:8]}"
    DB.cnis_support.insert_one({"user_id": c["uid"], "asaas_payment_id": S["cnis_wait"], "value": 100.0, "status": "aguardando_pagamento", "created_at": NOW - timedelta(days=10)})
    S["appt"] = f"TEST_appt_{uuid.uuid4().hex[:8]}"
    DB.appointments.insert_one({"appointment_id": S["appt"], "user_id": c["uid"], "status": "aguardando_advogado", "step": "TEST step", "created_at": NOW - timedelta(days=150), "scheduled_at": NOW + timedelta(days=3)})
    DB.debit_auth.insert_one({"user_id": c["uid"], "method": "prevsempre", "status": "pendente", "authorized_at": NOW - timedelta(days=100)})
    yield
    for uid in CREATED:
        u = DB.users.find_one({"user_id": uid}, {"email": 1})
        if not u or not u["email"].startswith("test_iter28_"):
            continue
        for col in ("adhesions", "cases", "rescissions", "cnis_support", "appointments", "debit_auth", "documents", "notifications", "triages", "user_sessions", "sessions"):
            DB[col].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    for tid in TASKS_DONE:
        DB.task_done.delete_one({"task_id": tid})


@pytest.fixture(scope="session")
def admin():
    return _login("equipe@inssfacil.com", "EquipeINSS2026")


def _tasks(admin):
    r = requests.get(f"{API}/admin/tasks", headers=admin)
    assert r.status_code == 200, r.text
    return r.json()


# ---- Admin tasks
class TestAdminTasks:
    def test_client_forbidden(self):
        h = _login("teste@inssfacil.com", "teste123")
        assert requests.get(f"{API}/admin/tasks", headers=h).status_code == 403
        assert requests.post(f"{API}/admin/tasks/protocolo:x/done", headers=h).status_code == 403
        assert requests.get(f"{API}/admin/tasks").status_code == 401

    def test_list_contents_and_order(self, admin):
        t = _tasks(admin)
        ids = [x["task_id"] for x in t]
        for x in t:
            assert {"task_id", "type", "user_id", "at", "label", "name", "detail"} <= set(x), x
        ats = [x["at"] for x in t if x["at"]]
        parsed = [datetime.fromisoformat(a.replace("Z", "+00:00")) for a in ats]
        assert parsed == sorted(parsed), "not ascending"
        assert f"protocolo:{S['adh_id']}" in ids
        assert f"protocolo:{S['prep_id']}" in ids
        assert f"protocolo:{S['going_id']}" not in ids
        assert f"protocolo:{S['resc_adh']}" not in ids
        assert f"rescisao:{S['resc_id']}" in ids
        assert f"cnis:{S['cnis_pay']}" in ids
        assert f"cnis:{S['cnis_wait']}" not in ids
        assert f"reuniao:{S['appt']}" in ids
        assert f"debito:{S['cnis']['uid']}" in ids
        by = {x["task_id"]: x for x in t}
        a = by[f"protocolo:{S['adh_id']}"]
        assert a["label"] == "Protocolar o pedido no INSS" and a["name"] == "TEST_Iter28 adh" and a["detail"] == "Apoio do App"
        assert by[f"protocolo:{S['prep_id']}"]["detail"] == "Apoio Jurídico"
        assert by[f"cnis:{S['cnis_pay']}"]["label"].startswith("Emitir o CNIS")
        assert "R$" in by[f"cnis:{S['cnis_pay']}"]["detail"]
        assert "20%" in by[f"rescisao:{S['resc_id']}"]["detail"]
        # relative order of our seeded items (400d, 380->200d rescisao, 300d, 250d cnis, 150d reuniao, 100d debito)
        mine = [i for i in ids if i in {f"protocolo:{S['adh_id']}", f"protocolo:{S['prep_id']}", f"rescisao:{S['resc_id']}", f"cnis:{S['cnis_pay']}", f"reuniao:{S['appt']}", f"debito:{S['cnis']['uid']}"}]
        assert mine == [f"protocolo:{S['adh_id']}", f"protocolo:{S['prep_id']}", f"cnis:{S['cnis_pay']}", f"rescisao:{S['resc_id']}", f"reuniao:{S['appt']}", f"debito:{S['cnis']['uid']}"], mine

    def test_real_client_cnis_task_present(self, admin):
        teste = DB.users.find_one({"email": "teste@inssfacil.com"}, {"user_id": 1})
        paid = DB.cnis_support.find_one({"user_id": teste["user_id"], "status": "pago"})
        if not paid:
            pytest.skip("teste@ has no paid cnis_support")
        t = [x for x in _tasks(admin) if x["task_id"] == f"cnis:{paid['asaas_payment_id']}"]
        assert t and t[0]["type"] == "cnis" and t[0]["name"]

    def test_done_removes(self, admin):
        tid = f"protocolo:{S['adh_id']}"
        TASKS_DONE.append(tid)
        r = requests.post(f"{API}/admin/tasks/{tid}/done", headers=admin)
        assert r.status_code == 200 and r.json() == {"ok": True}
        assert tid not in [x["task_id"] for x in _tasks(admin)]
        assert DB.task_done.find_one({"task_id": tid})["by"] == "equipe@inssfacil.com"
        # idempotent
        assert requests.post(f"{API}/admin/tasks/{tid}/done", headers=admin).status_code == 200
        assert DB.task_done.count_documents({"task_id": tid}) == 1
        # others still there
        assert f"cnis:{S['cnis_pay']}" in [x["task_id"] for x in _tasks(admin)]


# ---- Benefit docs: CTPS and CNIS separated
class TestBenefitDocs:
    @pytest.mark.parametrize("benefit", ["auxilio_doenca", "salario_maternidade", "auxilio_acidente", None])
    def test_separate(self, benefit):
        u = _signup(f"bd{benefit or 'none'}"[:14])
        if benefit:
            DB.triages.insert_one({"triage_id": f"TEST_tri_{uuid.uuid4().hex[:8]}", "user_id": u["uid"], "answers": {}, "recommended_benefit": benefit, "created_at": NOW})
        r = requests.get(f"{API}/benefit-docs", headers=u["h"])
        assert r.status_code == 200, r.text
        docs = r.json()["documents"]
        assert "Carteira de trabalho (todas as páginas anotadas)" in docs
        assert "CNIS (extrato do Meu INSS)" in docs
        assert not any("cnis" in d.lower() and "carteira" in d.lower() for d in docs), docs

    def test_upload_kind_ctps(self):
        u = _signup("upl")
        r = requests.post(f"{API}/upload", headers=u["h"], data={"kind": "ctps"}, files={"file": ("ctps.jpg", b"\xff\xd8\xff\xe0TESTJPEG", "image/jpeg")})
        assert r.status_code == 200, r.text
        assert r.json()["kind"] == "ctps"
        docs = requests.get(f"{API}/documents", headers=u["h"]).json()
        assert any(d["doc_id"] == r.json()["doc_id"] and d["kind"] == "ctps" for d in docs)
