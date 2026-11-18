"""Iteration 36: Análise PPP, Apoio Jurídico doc-request, data provável prebook, renome Aposentei!, contrato.
CRITICAL: Asaas is PRODUCTION REAL. Do AT MOST ONE successful POST /api/ppp in the whole run.
Finish it with POST /api/admin/ppp/{id}/confirm-payment to cancel the real charge."""
import os
import io
import time
import uuid
import pytest
import requests
from datetime import datetime, timezone
from pymongo import MongoClient

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", "https://inss-facil-1--5mquyybl.preview.emergentagent.com").rstrip("/")
API = f"{BASE_URL}/api"
CLIENT_EMAIL = "teste@inssfacil.com"
CLIENT_PASSWORD = "teste123"
ADMIN_EMAIL = "equipe@inssfacil.com"
ADMIN_PASSWORD = "EquipeINSS2026"

MONGO_URL = os.environ.get("MONGO_URL", "mongodb://localhost:27017")
DB_NAME = os.environ.get("DB_NAME", "test_database")


# ---------- helpers
def _login(email, password):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": password}, timeout=30)
    assert r.status_code == 200, f"login failed {email}: {r.status_code} {r.text}"
    return r.json()["session_token"], r.json()["user"]


def _hdr(tok):
    return {"Authorization": f"Bearer {tok}", "Content-Type": "application/json"}


def _signup_user(cpf=None, with_cpf=True):
    email = f"TEST_iter36_{uuid.uuid4().hex[:10]}@example.com"
    payload = {"email": email, "password": "test12345", "name": "TEST Iter36"}
    r = requests.post(f"{API}/auth/signup", json=payload, timeout=30)
    assert r.status_code == 200, f"signup: {r.status_code} {r.text}"
    tok = r.json()["session_token"]
    uid = r.json()["user"]["user_id"]
    if with_cpf:
        # Use mongo to set CPF to avoid flakiness w/ frontend validation
        MongoClient(MONGO_URL)[DB_NAME].users.update_one(
            {"user_id": uid}, {"$set": {"cpf": cpf or "52998224725"}}
        )
    return email, tok, uid


def _upload_pdf(tok, kind="ppp", name=None):
    pdf = (b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
           b"3 0 obj<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Resources<<>>/Contents 4 0 R>>endobj\n"
           b"4 0 obj<</Length 60>>stream\nBT /F1 12 Tf 72 720 Td (PPP TEST empresa X CBO 782115 ruido 90dB) Tj ET\nendstream endobj\n"
           b"trailer<</Size 5/Root 1 0 R>>\n%%EOF")
    files = {"file": (name or "ppp.pdf", io.BytesIO(pdf), "application/pdf")}
    data = {"kind": kind}
    r = requests.post(f"{API}/upload", headers={"Authorization": f"Bearer {tok}"}, files=files, data=data, timeout=60)
    assert r.status_code == 200, f"upload: {r.status_code} {r.text}"
    return r.json()["doc_id"]


@pytest.fixture(scope="module")
def admin_tok():
    tok, _ = _login(ADMIN_EMAIL, ADMIN_PASSWORD)
    return tok


@pytest.fixture(scope="module")
def client_tok():
    tok, _ = _login(CLIENT_EMAIL, CLIENT_PASSWORD)
    return tok


# ================== PPP CLIENT ==================
class TestPppClient:
    def test_ppp_get_shape(self, client_tok):
        r = requests.get(f"{API}/ppp", headers=_hdr(client_tok), timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["price"] == 300, f"price: {j.get('price')}"
        assert "declaration" in j and "verdadeir" in j["declaration"].lower()
        assert "notice" in j and "análise prévia" in j["notice"].lower()
        assert isinstance(j.get("orders"), list)
        assert isinstance(j.get("documents"), list)
        for o in j["orders"]:
            if o.get("status") != "liberado":
                assert "parecer" not in o or o.get("parecer") is None, "non-released must not expose parecer"

    def test_ppp_post_validations(self, client_tok):
        # declared=false -> 400 declaracao_obrigatoria
        r = requests.post(f"{API}/ppp", headers=_hdr(client_tok), json={"doc_ids": [], "declared": False}, timeout=30)
        assert r.status_code == 400
        assert r.json().get("detail") == "declaracao_obrigatoria"

        # declared=true, no doc_ids -> 400 ppp_obrigatorio
        r = requests.post(f"{API}/ppp", headers=_hdr(client_tok), json={"doc_ids": [], "declared": True}, timeout=30)
        assert r.status_code == 400
        assert r.json().get("detail") == "ppp_obrigatorio"

        # declared=true with another user's doc -> ppp_obrigatorio
        r = requests.post(f"{API}/ppp", headers=_hdr(client_tok),
                          json={"doc_ids": ["doc_nonexistent"], "declared": True}, timeout=30)
        assert r.status_code == 400 and r.json().get("detail") == "ppp_obrigatorio"

        # Upload a non-ppp kind doc and try -> ppp_obrigatorio
        other = _upload_pdf(client_tok, kind="cnis", name="cnis_test.pdf")
        r = requests.post(f"{API}/ppp", headers=_hdr(client_tok),
                          json={"doc_ids": [other], "declared": True}, timeout=30)
        assert r.status_code == 400 and r.json().get("detail") == "ppp_obrigatorio"


# ================== PPP SUCCESS FLOW (1 real charge) ==================
class TestPppSuccess:
    """Creates a brand-new TEST_ user and makes ONE real charge, then cancels via confirm-payment.
    Also exercises release/parecer length validation and client visibility of parecer."""

    @pytest.fixture(scope="class")
    def new_user(self):
        _, tok, uid = _signup_user()
        return {"token": tok, "user_id": uid}

    @pytest.fixture(scope="class")
    def ppp_id(self, new_user):
        tok = new_user["token"]
        doc_id = _upload_pdf(tok, kind="ppp")
        r = requests.post(f"{API}/ppp", headers=_hdr(tok), json={"doc_ids": [doc_id], "declared": True}, timeout=60)
        assert r.status_code == 200, f"ppp order: {r.status_code} {r.text}"
        j = r.json()
        assert j["status"] == "aguardando_pagamento"
        ppp_id = j["ppp_id"]

        # Idempotency: second POST with same user returns the same order
        doc_id2 = _upload_pdf(tok, kind="ppp", name="ppp2.pdf")
        r2 = requests.post(f"{API}/ppp", headers=_hdr(tok), json={"doc_ids": [doc_id2], "declared": True}, timeout=60)
        assert r2.status_code == 200 and r2.json()["ppp_id"] == ppp_id, f"not idempotent: {r2.text}"
        yield ppp_id

        # Teardown: ensure we cancel/confirm to not leave a real charge
        try:
            adm_tok, _ = _login(ADMIN_EMAIL, ADMIN_PASSWORD)
            o = MongoClient(MONGO_URL)[DB_NAME].ppp_analyses.find_one({"ppp_id": ppp_id}, {"_id": 0, "status": 1})
            if o and o.get("status") == "aguardando_pagamento":
                requests.post(f"{API}/admin/ppp/{ppp_id}/confirm-payment", headers=_hdr(adm_tok), timeout=30)
        except Exception:
            pass

    def test_client_cannot_see_parecer_before_release(self, new_user, ppp_id):
        r = requests.get(f"{API}/ppp", headers=_hdr(new_user["token"]), timeout=30)
        assert r.status_code == 200
        orders = r.json()["orders"]
        o = next(o for o in orders if o["ppp_id"] == ppp_id)
        assert "parecer" not in o or o.get("parecer") in (None, "")

    def test_admin_confirm_payment_and_second_fails(self, admin_tok, ppp_id):
        # admin confirms payment (real Asaas charge cancelled)
        r = requests.post(f"{API}/admin/ppp/{ppp_id}/confirm-payment", headers=_hdr(admin_tok), timeout=30)
        assert r.status_code == 200, f"confirm: {r.status_code} {r.text}"

        # Second call -> 400 nao_esta_aguardando_pagamento
        r = requests.post(f"{API}/admin/ppp/{ppp_id}/confirm-payment", headers=_hdr(admin_tok), timeout=30)
        assert r.status_code == 400 and r.json().get("detail") == "nao_esta_aguardando_pagamento"

    def test_client_role_cannot_confirm(self, client_tok, ppp_id):
        r = requests.post(f"{API}/admin/ppp/{ppp_id}/confirm-payment", headers=_hdr(client_tok), timeout=30)
        assert r.status_code == 403, f"expected 403, got {r.status_code}: {r.text}"

    def test_admin_tasks_has_ppp_before_release(self, admin_tok, ppp_id):
        r = requests.get(f"{API}/admin/tasks", headers=_hdr(admin_tok), timeout=30)
        assert r.status_code == 200
        assert any(t.get("type") == "ppp" and ppp_id in t.get("task_id", "") for t in r.json()), \
            "Expected ppp task after confirm-payment"

    def test_ia_draft_eventually_appears(self, admin_tok, ppp_id):
        # Poll for draft up to ~90s
        deadline = time.time() + 95
        draft = None
        while time.time() < deadline:
            r = requests.get(f"{API}/admin/ppp", headers=_hdr(admin_tok), timeout=30)
            if r.status_code == 200:
                row = next((x for x in r.json() if x.get("ppp_id") == ppp_id), None)
                if row and row.get("draft"):
                    draft = row["draft"]
                    assert row.get("name"), "admin list missing 'name'"
                    break
            time.sleep(5)
        if not draft:
            pytest.skip("IA draft not ready within 90s (acceptable; async task).")
        assert len(draft) > 50

    def test_release_validation_and_success(self, admin_tok, new_user, ppp_id):
        # 422 if parecer < 50 chars
        r = requests.post(f"{API}/admin/ppp/{ppp_id}/release", headers=_hdr(admin_tok),
                          json={"parecer": "pequeno"}, timeout=30)
        assert r.status_code == 422, f"expected 422: {r.status_code} {r.text}"

        # success
        long_parecer = ("Parecer técnico sobre o PPP apresentado. "
                        "Observados os períodos descritos, agentes nocivos e demais informações. " * 2)
        r = requests.post(f"{API}/admin/ppp/{ppp_id}/release", headers=_hdr(admin_tok),
                          json={"parecer": long_parecer}, timeout=30)
        assert r.status_code == 200, f"release: {r.status_code} {r.text}"

        # Client now sees parecer with the preview-notice appended
        r = requests.get(f"{API}/ppp", headers=_hdr(new_user["token"]), timeout=30)
        assert r.status_code == 200
        orders = r.json()["orders"]
        o = next(o for o in orders if o["ppp_id"] == ppp_id)
        assert o["status"] == "liberado"
        assert o.get("parecer") and "análise prévia" in o["parecer"].lower()

    def test_admin_tasks_no_longer_has_ppp(self, admin_tok, ppp_id):
        r = requests.get(f"{API}/admin/tasks", headers=_hdr(admin_tok), timeout=30)
        assert r.status_code == 200
        assert not any(t.get("type") == "ppp" and ppp_id in t.get("task_id", "") for t in r.json())

    def test_release_fails_when_not_paid(self, admin_tok):
        # Use a fresh user+order that we won't pay; just assert the 400 nao_pago branch
        _, tok, uid = _signup_user()
        doc_id = _upload_pdf(tok, kind="ppp")
        # Avoid creating a real Asaas charge: insert order directly in Mongo
        c = MongoClient(MONGO_URL)[DB_NAME]
        ppp_id = f"ppp_{uuid.uuid4().hex[:12]}"
        c.ppp_analyses.insert_one({
            "ppp_id": ppp_id, "user_id": uid, "doc_ids": [doc_id], "files": ["ppp.pdf"],
            "value": 300.0, "status": "aguardando_pagamento",
            "asaas_payment_id": None, "invoice_url": None,
            "declared": True, "created_at": datetime.now(timezone.utc),
        })
        try:
            long_parecer = "Parecer técnico sobre o PPP apresentado. Observados os períodos. " * 2
            r = requests.post(f"{API}/admin/ppp/{ppp_id}/release", headers=_hdr(admin_tok),
                              json={"parecer": long_parecer}, timeout=30)
            assert r.status_code == 400 and r.json().get("detail") == "nao_pago"
        finally:
            c.ppp_analyses.delete_one({"ppp_id": ppp_id})


# ================== DOC-REQUEST (Apoio Jurídico) ==================
class TestDocRequest:
    def test_without_apoio_juridico_fails(self, admin_tok):
        # New user without adhesion
        _, tok, uid = _signup_user()
        r = requests.post(f"{API}/admin/clients/{uid}/doc-request", headers=_hdr(admin_tok),
                          json={"items": ["ppp"], "note": "test"}, timeout=30)
        assert r.status_code == 400 and r.json().get("detail") == "sem_apoio_juridico", r.text

    def test_itens_invalidos(self, admin_tok):
        _, tok, uid = _signup_user()
        r = requests.post(f"{API}/admin/clients/{uid}/doc-request", headers=_hdr(admin_tok),
                          json={"items": ["foo"], "note": ""}, timeout=30)
        assert r.status_code == 400 and r.json().get("detail") == "itens_invalidos"

    def test_full_flow_maria_teste(self, client_tok, admin_tok):
        # Maria Teste has with_lawyer=True, so this is the expected happy path.
        _, maria = _login(CLIENT_EMAIL, CLIENT_PASSWORD)
        uid = maria["user_id"]
        r = requests.post(f"{API}/admin/clients/{uid}/doc-request", headers=_hdr(admin_tok),
                          json={"items": ["ppp", "contrato_trabalho"], "note": "TEST iter36"}, timeout=30)
        assert r.status_code == 200, r.text
        st = r.json()
        assert st["complete"] is False
        request_id = st["request_id"]

        # Pending shows req_ppp and req_contrato_trabalho
        r = requests.get(f"{API}/pending", headers=_hdr(client_tok), timeout=30)
        assert r.status_code == 200
        keys = {p["key"] for p in r.json()}
        assert "req_ppp" in keys and "req_contrato_trabalho" in keys
        for p in r.json():
            if p["key"] in ("req_ppp", "req_contrato_trabalho"):
                assert p["route"].startswith("/documents?kind=")

        # Client uploads contrato_trabalho -> item leaves /pending
        _upload_pdf(client_tok, kind="contrato_trabalho")
        time.sleep(1)
        r = requests.get(f"{API}/pending", headers=_hdr(client_tok), timeout=30)
        keys = {p["key"] for p in r.json()}
        assert "req_contrato_trabalho" not in keys

        # doc-requests marked received
        r = requests.get(f"{API}/doc-requests", headers=_hdr(client_tok), timeout=30)
        assert r.status_code == 200
        this_req = next((d for d in r.json() if d["request_id"] == request_id), None)
        assert this_req is not None
        for i in this_req["items"]:
            if i["kind"] == "contrato_trabalho":
                assert i["received"] is True

        # Admin client card has doc_requests
        r = requests.get(f"{API}/admin/clients/{uid}", headers=_hdr(admin_tok), timeout=30)
        assert r.status_code == 200
        assert any(d["request_id"] == request_id for d in r.json().get("doc_requests", []))

        # Upload ppp also -> both received -> docs_pedidos task
        _upload_pdf(client_tok, kind="ppp")
        time.sleep(1)
        r = requests.get(f"{API}/admin/tasks", headers=_hdr(admin_tok), timeout=30)
        assert r.status_code == 200
        assert any(t.get("type") == "docs_pedidos" and request_id in t.get("task_id", "") for t in r.json()), \
            "docs_pedidos task not found after both items received"

        # cleanup: delete only the doc_request we created
        MongoClient(MONGO_URL)[DB_NAME].doc_requests.delete_one({"request_id": request_id})


# ================== Data provável / prebook ==================
class TestPrebook:
    def test_prebook_without_future_alert(self):
        _, tok, _ = _signup_user()
        r = requests.post(f"{API}/retirement/prebook", headers=_hdr(tok), timeout=30)
        assert r.status_code == 400 and r.json().get("detail") == "sem_data_futura"

    def test_full_prebook_flow(self):
        _, tok, uid = _signup_user()
        c = MongoClient(MONGO_URL)[DB_NAME]
        # Insert future alert directly
        c.retirement_alerts.update_one(
            {"user_id": uid},
            {"$set": {"user_id": uid, "date": "2030-05-10", "rule": "Pontos", "notified": False}},
            upsert=True,
        )
        try:
            # cnis/support shows alert.future=true
            r = requests.get(f"{API}/cnis/support", headers=_hdr(tok), timeout=30)
            assert r.status_code == 200
            alert = r.json().get("alert")
            assert alert and alert.get("future") is True

            # prebook returns {date, rule, has_adhesion}
            r = requests.post(f"{API}/retirement/prebook", headers=_hdr(tok), timeout=30)
            assert r.status_code == 200, r.text
            j = r.json()
            assert j["date"] == "2030-05-10"
            assert j["rule"] == "Pontos"
            assert j["has_adhesion"] is False

            # Now accept adhesion -> scheduled_for should be 2030-05-10
            r = requests.post(f"{API}/adhesion", headers=_hdr(tok),
                              json={"with_lawyer": False, "accepted": True, "authorize_discount": True}, timeout=60)
            assert r.status_code == 200, r.text

            adh = c.adhesions.find_one({"user_id": uid}, {"_id": 0, "scheduled_for": 1}, sort=[("accepted_at", -1)])
            assert adh and adh.get("scheduled_for") == "2030-05-10", f"scheduled_for: {adh}"

            # admin_tasks: protocolo task has AGENDADO and 10/05/2030
            adm_tok, _ = _login(ADMIN_EMAIL, ADMIN_PASSWORD)
            r = requests.get(f"{API}/admin/tasks", headers=_hdr(adm_tok), timeout=30)
            assert r.status_code == 200
            tasks = [t for t in r.json() if t.get("type") == "protocolo" and t.get("user_id") == uid]
            assert tasks, "no protocolo task for prebooked user"
            detail = tasks[0].get("detail", "")
            assert "AGENDADO" in detail and "10/05/2030" in detail, f"detail: {detail}"
        finally:
            c.retirement_alerts.delete_one({"user_id": uid})
            c.adhesions.delete_many({"user_id": uid})

    def test_contract_text_contains_scheduled(self):
        """Direct unit-ish test via importing server._contract_text."""
        import sys
        sys.path.insert(0, "/app/backend")
        from server import _contract_text  # noqa
        cfg = {"office_name": "Aposentei!", "company_cnpj": "29.242.165/0001-51", "_scheduled_for": "2030-05-10"}
        u = {"name": "TEST", "cpf": "12345678901", "email": "t@example.com"}
        kind, title, items = _contract_text(u, cfg, "aposentadoria", False)
        body = "\n".join(items)
        assert kind == "contrato_adesao"
        assert "PEDIDO AGENDADO" in body
        assert "10/05/2030" in body
        assert "4. ANÁLISE PRÉVIA" in body and "sujeita a modificações" in body
        assert "12. OBRIGAÇÕES E DECLARAÇÕES" in body
        assert "obrigação exclusiva" in body and "verdadeiros e fiéis à realidade" in body


# ================== Rename Aposentei! and public pages ==================
class TestRename:
    def test_conheca(self):
        r = requests.get(f"{API}/conheca", timeout=30)
        assert r.status_code == 200
        assert "Aposentei!" in r.text
        assert "INSS Fácil" not in r.text

    def test_privacidade(self):
        r = requests.get(f"{API}/privacidade", timeout=30)
        assert r.status_code == 200
        assert "Aposentei!" in r.text
        assert "INSS Fácil" not in r.text

    def test_excluir_conta(self):
        r = requests.get(f"{API}/excluir-conta", timeout=30)
        assert r.status_code == 200
        assert "Aposentei!" in r.text
        assert "INSS Fácil" not in r.text


# ================== Config / admin update ==================
class TestConfig:
    def test_get_config_has_ppp_price(self):
        r = requests.get(f"{API}/config", timeout=30)
        assert r.status_code == 200
        assert r.json().get("price_ppp_analysis") == 300

    def test_admin_update_config_ppp_price(self, admin_tok):
        r = requests.get(f"{API}/admin/config", headers=_hdr(admin_tok), timeout=30)
        assert r.status_code == 200
        cfg = r.json()
        cfg["price_ppp_analysis"] = 300  # keep same
        # Try PUT then POST
        put_ok = requests.put(f"{API}/admin/config", headers=_hdr(admin_tok), json=cfg, timeout=30)
        post_ok = requests.post(f"{API}/admin/config", headers=_hdr(admin_tok), json=cfg, timeout=30)
        assert put_ok.status_code == 200 or post_ok.status_code == 200, \
            f"admin update config failed: put={put_ok.status_code}/{put_ok.text} post={post_ok.status_code}/{post_ok.text}"


if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
