# Conta Digital (BaaS) over HTTP: GET status owner/member (no account), webhook auth + idempotency + status updates. Needs ui_setup_baas.py setup.
import os, json, uuid
import pytest, requests
from dotenv import load_dotenv, dotenv_values
from pymongo import MongoClient
load_dotenv("/app/frontend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
_env = dotenv_values("/app/backend/.env")
db = MongoClient(_env["MONGO_URL"])[_env["DB_NAME"]]
TOK = _env.get("ASAAS_WEBHOOK_TOKEN") or ""
ST = json.load(open("/tmp/baas_ui.json"))
WH = f"{BASE}/baas/webhooks"


def H(t): return {"Authorization": f"Bearer {t}"}


class TestStatusNoAccount:
    def test_owner(self):
        db.baas_contas.delete_many({"office_id": ST["office_id"]})
        r = requests.get(f"{BASE}/office/conta-digital", headers=H(ST["token"]), timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["aberta"] is False and d["dono"] is True and d["taxa_pct"] == 2.0 and "Asaas Gestão Financeira" in d["aviso"]

    def test_member(self):
        r = requests.get(f"{BASE}/office/conta-digital", headers=H(ST["member_token"]), timeout=30)
        assert r.status_code == 200, r.text
        assert r.json()["aberta"] is False and r.json()["dono"] is False

    def test_member_open_forbidden(self):
        # member is rejected before any Asaas call (CD-03)
        r = requests.post(f"{BASE}/office/conta-digital", headers=H(ST["member_token"]), json={"personType": "PF", "name": "TEST X", "email": "t@t.com", "cpfCnpj": "52998224725",
                          "mobilePhone": "11988887777", "incomeValue": 1, "address": "Rua", "addressNumber": "1", "province": "Ce", "postalCode": "01001000", "aceite": True}, timeout=30)
        assert r.status_code == 403 and "CD-03" in r.text

    def test_unauth(self):
        assert requests.get(f"{BASE}/office/conta-digital", timeout=30).status_code == 401


@pytest.fixture(scope="class")
def seeded():
    oid = f"of_TEST_wh_{uuid.uuid4().hex[:6]}"
    pid, acc = f"pay_TEST_{uuid.uuid4().hex[:6]}", f"acc_TEST_{uuid.uuid4().hex[:6]}"
    db.baas_contas.insert_one({"office_id": oid, "asaas_id": acc, "status": "PENDING", "enc": None})
    db.baas_transacoes.insert_one({"office_id": oid, "tipo": "COBRANCA", "asaas_id": pid, "status": "PENDING", "valor": 10})
    eids = []
    yield {"oid": oid, "pid": pid, "acc": acc, "eids": eids}
    db.baas_contas.delete_many({"office_id": oid}); db.baas_transacoes.delete_many({"office_id": oid})
    db.baas_eventos.delete_many({"event_id": {"$in": eids}})


class TestWebhook:
    def test_missing_token_401(self):
        assert requests.post(WH, json={"id": "evt_TEST_x", "event": "PAYMENT_RECEIVED"}, timeout=30).status_code == 401

    def test_wrong_token_401(self):
        assert requests.post(WH, json={"id": "evt_TEST_x"}, headers={"asaas-access-token": "wrong"}, timeout=30).status_code == 401

    def test_payment_event_and_duplicate(self, seeded):
        assert TOK, "ASAAS_WEBHOOK_TOKEN not set"
        eid = f"evt_TEST_{uuid.uuid4().hex[:8]}"; seeded["eids"].append(eid)
        body = {"id": eid, "event": "PAYMENT_RECEIVED", "payment": {"id": seeded["pid"], "status": "RECEIVED"}}
        r = requests.post(WH, json=body, headers={"asaas-access-token": TOK}, timeout=30)
        assert r.status_code == 200 and r.json() == {"received": True}
        assert db.baas_transacoes.find_one({"asaas_id": seeded["pid"]})["status"] == "RECEIVED"
        r2 = requests.post(WH, json=body, headers={"asaas-access-token": TOK}, timeout=30)
        assert r2.status_code == 200 and r2.json().get("duplicate") is True

    def test_account_approved(self, seeded):
        eid = f"evt_TEST_{uuid.uuid4().hex[:8]}"; seeded["eids"].append(eid)
        r = requests.post(WH, json={"id": eid, "event": "ACCOUNT_STATUS_GENERAL_APPROVAL_APPROVED", "accountStatus": {"id": seeded["acc"], "general": "APPROVED"}},
                          headers={"asaas-access-token": TOK}, timeout=30)
        assert r.status_code == 200
        assert db.baas_contas.find_one({"asaas_id": seeded["acc"]})["status"] == "APPROVED"

    def test_account_rejected(self, seeded):
        eid = f"evt_TEST_{uuid.uuid4().hex[:8]}"; seeded["eids"].append(eid)
        requests.post(WH, json={"id": eid, "event": "ACCOUNT_STATUS_GENERAL_APPROVAL_REJECTED", "accountStatus": {"id": seeded["acc"]}}, headers={"asaas-access-token": TOK}, timeout=30)
        assert db.baas_contas.find_one({"asaas_id": seeded["acc"]})["status"] == "REJECTED"

    def test_invalid_json_body(self):
        r = requests.post(WH, data="not json", headers={"asaas-access-token": TOK, "Content-Type": "application/json"}, timeout=30)
        assert r.status_code < 500, r.status_code
