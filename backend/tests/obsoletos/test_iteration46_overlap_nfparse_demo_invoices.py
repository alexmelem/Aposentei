# Iteration 46: doctor agenda overlap rejection, strict nf_enabled parse, demo reviewer account, NF invoices (admin list/retry, auto issue on webhook, INVOICE_* webhook)
import os
import time
import uuid
import subprocess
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
CLIENT = {"email": "teste@inssfacil.com", "password": "teste123"}
DEMO = {"email": "revisao@aposentei.com", "password": "Revisao2026"}
DB = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]
WH = {"asaas-access-token": _env("ASAAS_WEBHOOK_TOKEN")}
CREATED_PAYMENTS, CREATED_EVENTS = [], []


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


def _login(c):
    r = requests.post(f"{BASE}/api/auth/login", json=c, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["session_token"]


def _hook(ev):
    ev.setdefault("id", f"evt_TEST_{uuid.uuid4().hex[:10]}")
    CREATED_EVENTS.append(ev["id"])
    return requests.post(f"{BASE}/api/webhooks/asaas", json=ev, headers=WH, timeout=30)


@pytest.fixture(scope="module")
def admin_tok():
    return _login(ADMIN)


@pytest.fixture(scope="module")
def doc_tok():
    return _login(DOCTOR)


@pytest.fixture(scope="module", autouse=True)
def cleanup(admin_tok):
    cfg0 = requests.get(f"{BASE}/api/admin/config", headers=_h(admin_tok), timeout=30).json()
    yield
    requests.put(f"{BASE}/api/admin/config", headers=_h(admin_tok), timeout=30,
                 json={"nf_enabled": False, "nf_service_code": cfg0.get("nf_service_code") or "", "nf_service_name": cfg0.get("nf_service_name") or "", "nf_iss_pct": cfg0.get("nf_iss_pct") or 0})
    for p in CREATED_PAYMENTS:
        DB.invoices.delete_one({"payment_id": p})
    for e in CREATED_EVENTS:
        DB.asaas_events.delete_one({"event_id": e})


# ---- Doctor agenda: overlap rejection
class TestAgendaOverlap:
    def test_overlap_rejected_and_valid_accepted(self, doc_tok):
        orig = requests.get(f"{BASE}/api/doctor/availability", headers=_h(doc_tok), timeout=30).json()["availability"]
        try:
            r = requests.put(f"{BASE}/api/doctor/availability", headers=_h(doc_tok), timeout=30,
                             json={"availability": [{"weekday": 0, "start": "08:00", "end": "12:00"}, {"weekday": 0, "start": "11:00", "end": "13:00"}]})
            assert r.status_code == 400 and r.json()["detail"] == "horario_sobreposto", r.text
            r = requests.put(f"{BASE}/api/doctor/availability", headers=_h(doc_tok), timeout=30,
                             json={"availability": [{"weekday": 0, "start": "08:00", "end": "12:00"}, {"weekday": 0, "start": "09:00", "end": "10:00"}]})
            assert r.status_code == 400 and r.json()["detail"] == "horario_sobreposto", r.text
            ok = [{"weekday": 0, "start": "08:00", "end": "10:00"}, {"weekday": 0, "start": "10:00", "end": "12:00"},
                  {"weekday": 0, "start": "14:00", "end": "16:00"}, {"weekday": 2, "start": "08:00", "end": "12:00"}]
            r = requests.put(f"{BASE}/api/doctor/availability", headers=_h(doc_tok), json={"availability": ok}, timeout=30)
            assert r.status_code == 200, r.text
            got = requests.get(f"{BASE}/api/doctor/availability", headers=_h(doc_tok), timeout=30).json()["availability"]
            assert got == ok
        finally:
            requests.put(f"{BASE}/api/doctor/availability", headers=_h(doc_tok), json={"availability": orig}, timeout=30)
        assert requests.get(f"{BASE}/api/doctor/availability", headers=_h(doc_tok), timeout=30).json()["availability"] == orig


# ---- nf_enabled strict parse
class TestNfParse:
    @pytest.mark.parametrize("val,exp", [("false", False), (True, True), ("0", False), ("sim", True), ("no", False), (False, False)])
    def test_parse(self, admin_tok, val, exp):
        r = requests.put(f"{BASE}/api/admin/config", headers=_h(admin_tok), json={"nf_enabled": val}, timeout=30)
        assert r.status_code == 200, r.text
        cfg = requests.get(f"{BASE}/api/admin/config", headers=_h(admin_tok), timeout=30).json()
        assert cfg["nf_enabled"] is exp


# ---- Demo reviewer account
class TestDemo:
    def test_demo_data(self):
        tok = _login(DEMO)
        c = requests.get(f"{BASE}/api/case", headers=_h(tok), timeout=30).json()
        assert c["status"] == "em_analise"
        t = requests.get(f"{BASE}/api/triage/latest", headers=_h(tok), timeout=30).json()
        assert t["recommended_benefit"] == "auxilio_doenca"
        n = requests.get(f"{BASE}/api/notifications", headers=_h(tok), timeout=30).json()
        assert any("demonstração" in x["title"] for x in n)

    def test_seed_idempotent_after_restart(self):
        uid = "user_demo_revisao"
        before = (DB.users.count_documents({"email": DEMO["email"]}), DB.triages.count_documents({"user_id": uid}),
                  DB.cases.count_documents({"user_id": uid}), DB.notifications.count_documents({"user_id": uid, "notification_id": "ntf_demo_revisao"}))
        subprocess.run(["sudo", "supervisorctl", "restart", "backend"], check=True, capture_output=True)
        for _ in range(30):
            time.sleep(2)
            try:
                if requests.post(f"{BASE}/api/auth/login", json=DEMO, timeout=10).status_code == 200:
                    break
            except Exception:
                pass
        time.sleep(3)
        after = (DB.users.count_documents({"email": DEMO["email"]}), DB.triages.count_documents({"user_id": uid}),
                 DB.cases.count_documents({"user_id": uid}), DB.notifications.count_documents({"user_id": uid, "notification_id": "ntf_demo_revisao"}))
        assert before == after == (1, 1, 1, 1), (before, after)


# ---- Admin invoices
class TestInvoicesAdmin:
    def test_list_admin_only(self, admin_tok):
        r = requests.get(f"{BASE}/api/admin/invoices", headers=_h(admin_tok), timeout=30)
        assert r.status_code == 200 and isinstance(r.json(), list)
        assert requests.get(f"{BASE}/api/admin/invoices", headers=_h(_login(CLIENT)), timeout=30).status_code == 403

    def test_retry_404(self, admin_tok):
        r = requests.post(f"{BASE}/api/admin/invoices/pay_TEST_nope/retry", headers=_h(admin_tok), timeout=30)
        assert r.status_code == 404


# ---- Auto issue on payment webhook + INVOICE_* webhook
class TestNfIssue:
    def test_disabled_no_issue(self, admin_tok):
        requests.put(f"{BASE}/api/admin/config", headers=_h(admin_tok), json={"nf_enabled": False, "nf_service_code": "TEST_0107"}, timeout=30)
        pid = f"pay_TEST_{uuid.uuid4().hex[:10]}"
        CREATED_PAYMENTS.append(pid)
        assert _hook({"event": "PAYMENT_CONFIRMED", "payment": {"id": pid, "value": 10, "description": "TEST_"}}).status_code == 200
        time.sleep(4)
        assert DB.invoices.count_documents({"payment_id": pid}) == 0

    def test_enabled_error_and_dedupe(self, admin_tok):
        requests.put(f"{BASE}/api/admin/config", headers=_h(admin_tok), json={"nf_enabled": True, "nf_service_code": "TEST_0107"}, timeout=30)
        pid = f"pay_TEST_{uuid.uuid4().hex[:10]}"
        CREATED_PAYMENTS.append(pid)
        try:
            assert _hook({"event": "PAYMENT_CONFIRMED", "payment": {"id": pid, "value": 10, "description": "TEST_ serviço"}}).status_code == 200
            assert _hook({"event": "PAYMENT_RECEIVED", "payment": {"id": pid, "value": 10, "description": "TEST_ serviço"}}).status_code == 200
            time.sleep(8)
            rows = list(DB.invoices.find({"payment_id": pid}, {"_id": 0}))
            print("invoice rows:", rows)
            assert len(rows) == 1
            assert rows[0]["status"] == "ERRO_ENVIO" and rows[0].get("error"), rows
            lst = requests.get(f"{BASE}/api/admin/invoices", headers=_h(admin_tok), timeout=30).json()
            assert any(x["payment_id"] == pid for x in lst) and all("_id" not in x for x in lst)
            rr = requests.post(f"{BASE}/api/admin/invoices/{pid}/retry", headers=_h(admin_tok), timeout=60)
            assert rr.status_code == 200 and rr.json()["status"] == "ERRO_ENVIO", rr.text
            assert DB.invoices.count_documents({"payment_id": pid}) == 1
        finally:
            requests.put(f"{BASE}/api/admin/config", headers=_h(admin_tok), json={"nf_enabled": False}, timeout=30)

    def test_invoice_webhook_updates(self, admin_tok):
        pid, iid = f"pay_TEST_{uuid.uuid4().hex[:10]}", f"inv_TEST_{uuid.uuid4().hex[:8]}"
        CREATED_PAYMENTS.append(pid)
        DB.invoices.insert_one({"payment_id": pid, "invoice_id": iid, "status": "SCHEDULED", "value": 10, "description": "TEST_"})
        r = _hook({"event": "INVOICE_AUTHORIZED", "invoice": {"id": iid, "status": "AUTHORIZED", "pdfUrl": "https://x/test.pdf", "number": "123"}})
        assert r.status_code == 200
        d = DB.invoices.find_one({"payment_id": pid})
        assert d["status"] == "AUTHORIZED" and d["pdf_url"] == "https://x/test.pdf" and d["number"] == "123" and d.get("error") is None
        rr = requests.post(f"{BASE}/api/admin/invoices/{pid}/retry", headers=_h(admin_tok), timeout=30)
        assert rr.status_code == 409
        _hook({"event": "INVOICE_ERROR", "invoice": {"id": iid, "status": "ERROR", "statusDescription": "TEST_ falha prefeitura"}})
        d = DB.invoices.find_one({"payment_id": pid})
        assert d["status"] == "ERROR" and d["error"] == "TEST_ falha prefeitura"

    def test_webhook_bad_token(self):
        r = requests.post(f"{BASE}/api/webhooks/asaas", json={"id": "x"}, headers={"asaas-access-token": "wrong"}, timeout=30)
        assert r.status_code == 401
