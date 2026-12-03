# Iteration 99: autorização do Meu INSS (aceite eletrônico) exigida depois do pagamento e antes da emissão do CNIS + textos PPP sem "revisado por advogado"
import hashlib
import os
import uuid
from datetime import datetime, timezone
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
CLIENT = {"email": "teste@inssfacil.com", "password": "teste123"}
ADMIN = {"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}
PAY_ID = f"pay_TEST_{uuid.uuid4().hex[:8]}"
T0 = datetime.now(timezone.utc)
STATE = {}
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF"

mdb = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]


def _login(cred):
    r = requests.post(f"{BASE}/api/auth/login", json=cred, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {cred['email']}: {r.status_code}")
    d = r.json()
    return {"Authorization": f"Bearer {d['session_token']}"}, d["user"]["user_id"]


@pytest.fixture(scope="module")
def ctx():
    ch, uid = _login(CLIENT)
    ah, _ = _login(ADMIN)
    yield {"ch": ch, "ah": ah, "uid": uid}
    # cleanup: apenas o que este teste criou
    mdb.cnis_support.delete_many({"asaas_payment_id": PAY_ID})
    for did in STATE.get("doc_ids", []):
        mdb.documents.delete_one({"doc_id": did})
    mdb.notifications.delete_many({"user_id": uid, "title": "📄 Seu CNIS chegou", "created_at": {"$gte": T0}})


class TestMeuInssAuthorization:
    # sem pedido pago => 409; accepted false => 400
    def test_no_paid_order_409(self, ctx):
        assert mdb.cnis_support.count_documents({"user_id": ctx["uid"], "status": "pago"}) == 0, "cliente teste já tem pedido pago real"
        r = requests.post(f"{BASE}/api/cnis/support/authorize", json={"accepted": True}, headers=ctx["ch"], timeout=30)
        assert r.status_code == 409 and r.json()["detail"] == "sem_pedido_pago"

    def test_accept_false_400(self, ctx):
        r = requests.post(f"{BASE}/api/cnis/support/authorize", json={"accepted": False}, headers=ctx["ch"], timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "aceite_obrigatorio"

    def test_insert_paid_and_get_auth_text(self, ctx):
        mdb.cnis_support.insert_one({"user_id": ctx["uid"], "asaas_payment_id": PAY_ID, "value": 100, "status": "pago", "created_at": datetime.now(timezone.utc), "paid_at": datetime.now(timezone.utc)})
        r = requests.get(f"{BASE}/api/cnis/support", headers=ctx["ch"], timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["support"]["asaas_payment_id"] == PAY_ID and d["support"]["status"] == "pago"
        assert d["auth_text"] and "Maria Teste" in d["auth_text"] and "MEU INSS" in d["auth_text"]
        STATE["auth_text"] = d["auth_text"]

    # tarefa do admin só aparece depois da autorização
    def test_task_hidden_before_auth(self, ctx):
        r = requests.get(f"{BASE}/api/admin/tasks", headers=ctx["ah"], timeout=60)
        assert r.status_code == 200
        assert not any(t["task_id"] == f"cnis:{PAY_ID}" for t in r.json())

    def test_admin_attach_blocked_before_auth(self, ctx):
        r = requests.post(f"{BASE}/api/admin/clients/{ctx['uid']}/cnis", files={"file": ("cnis.pdf", PDF, "application/pdf")}, headers=ctx["ah"], timeout=60)
        assert r.status_code == 409 and r.json()["detail"] == "autorizacao_pendente"

    def test_admin_client_shows_pending(self, ctx):
        r = requests.get(f"{BASE}/api/admin/clients/{ctx['uid']}", headers=ctx["ah"], timeout=60)
        assert r.status_code == 200
        cs = r.json().get("cnis_support")
        assert cs and cs["asaas_payment_id"] == PAY_ID and not cs.get("authorization")

    def test_authorize_records_evidence(self, ctx):
        r = requests.post(f"{BASE}/api/cnis/support/authorize", json={"accepted": True}, headers={**ctx["ch"], "User-Agent": "TEST_UA_iter99"}, timeout=30)
        assert r.status_code == 200, r.text
        a = r.json()
        assert a["version"] == "2026-12-v1"
        assert a["at"] and a["ip"] and a["user_agent"] == "TEST_UA_iter99"
        assert a["text"] == STATE["auth_text"]
        assert a["sha256"] == hashlib.sha256(a["text"].encode()).hexdigest()
        STATE["auth"] = a
        db_rec = mdb.cnis_support.find_one({"asaas_payment_id": PAY_ID})
        assert db_rec["authorization"]["sha256"] == a["sha256"]

    def test_authorize_idempotent(self, ctx):
        r = requests.post(f"{BASE}/api/cnis/support/authorize", json={"accepted": True}, headers=ctx["ch"], timeout=30)
        assert r.status_code == 200
        # mesmo registro (mesmo segundo/ms e hash); obs.: 2ª resposta vem do Mongo sem fuso (naive) e com ms truncados
        assert r.json()["at"][:23] == STATE["auth"]["at"][:23] and r.json()["sha256"] == STATE["auth"]["sha256"]

    def test_get_after_auth_no_text(self, ctx):
        d = requests.get(f"{BASE}/api/cnis/support", headers=ctx["ch"], timeout=30).json()
        assert d["auth_text"] is None and d["support"]["authorization"]["version"] == "2026-12-v1"

    def test_task_visible_after_auth(self, ctx):
        r = requests.get(f"{BASE}/api/admin/tasks", headers=ctx["ah"], timeout=60)
        t = [t for t in r.json() if t["task_id"] == f"cnis:{PAY_ID}"]
        assert len(t) == 1 and "autorização do Meu INSS assinada" in t[0]["detail"]

    def test_admin_attach_after_auth(self, ctx):
        r = requests.post(f"{BASE}/api/admin/clients/{ctx['uid']}/cnis", files={"file": ("cnis.pdf", PDF, "application/pdf")}, headers=ctx["ah"], timeout=60)
        assert r.status_code == 200, r.text
        STATE.setdefault("doc_ids", []).append(r.json()["doc_id"])
        rec = mdb.cnis_support.find_one({"asaas_payment_id": PAY_ID})
        assert rec["status"] == "cnis_anexado" and rec["doc_id"] == r.json()["doc_id"]
        assert mdb.documents.find_one({"doc_id": r.json()["doc_id"]})["kind"] == "cnis"

    def test_ppp_page_texts(self, ctx):
        r = requests.get(f"{BASE}/api/ppp", headers=ctx["ch"], timeout=30)
        assert r.status_code == 200
        blob = str(r.json()).lower()
        assert "revisado por advogado" not in blob and "revisada por advogado" not in blob
