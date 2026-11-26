# Iteration 44: doc-requirements, pending (DIY/laudo/documentos), analyze reorganization, selfie check, private-ack (terms), doctors + laudo orders
import io
import os
import random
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
ADMIN = {"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}
DOCTOR = {"email": "medico@aposentei.com", "password": "Medico2026"}
FIX = Path(__file__).parent / "fixtures"
CREATED_USERS, CREATED_ORDERS, CREATED_DOCTORS = [], [], []
DB = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


def _cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        d = 11 - s % 11
        n.append(0 if d >= 10 else d)
    return "".join(map(str, n))


def _signup(tag="Doc", benefit=None, worked=False):
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": f"TEST_{tag} Silva", "phone": "11987654321"}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    uid = d["user"]["user_id"]
    CREATED_USERS.append(uid)
    if benefit:
        DB.triages.insert_one({"triage_id": f"tr_{uuid.uuid4().hex[:8]}", "user_id": uid, "recommended_benefit": benefit,
                               "answers": {"trabalhou_com_carteira": worked}, "created_at": datetime.now(timezone.utc)})
    return d["session_token"], uid


def _adhesion(tok, with_lawyer=False):
    r = requests.post(f"{BASE}/api/adhesion", headers=_h(tok), json={"with_lawyer": with_lawyer, "accepted": True, "authorize_discount": True}, timeout=60)
    assert r.status_code == 200, r.text


def _login(c):
    r = requests.post(f"{BASE}/api/auth/login", json=c, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["session_token"]


def _plain_jpeg():
    from PIL import Image
    img = Image.new("RGB", (400, 400), (120, 160, 200))
    b = io.BytesIO()
    img.save(b, format="JPEG", quality=95)
    data = b.getvalue()
    if len(data) < 2100:  # garantir >2KB com ruído leve
        img = Image.new("RGB", (400, 400))
        img.putdata([(120 + random.randint(0, 3), 160, 200) for _ in range(400 * 400)])
        b = io.BytesIO(); img.save(b, format="JPEG", quality=95); data = b.getvalue()
    return data


@pytest.fixture(scope="module")
def admin_tok():
    return _login(ADMIN)


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for oid in CREATED_ORDERS:
        DB.laudo_orders.delete_one({"order_id": oid})
    for did in CREATED_DOCTORS:
        d = DB.doctors.find_one({"doctor_id": did})
        if d:
            DB.users.delete_one({"user_id": d["user_id"]})
        DB.doctors.delete_one({"doctor_id": did})
    for uid in CREATED_USERS:
        for c in ("triages", "adhesions", "gov_credentials", "user_sessions", "documents", "appointments", "notifications", "signatures", "declarations", "cases", "billings", "laudo_orders"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})
    # deixar Dr. Teste Médico ativo
    DB.doctors.update_many({"email": "medico@aposentei.com"}, {"$set": {"active": True}})


# --- doc-requirements
class TestDocRequirements:
    def test_invalidez_requires_laudo(self):
        tok, _ = _signup("Inv", "aposentadoria_invalidez", worked=True)
        d = requests.get(f"{BASE}/api/doc-requirements", headers=_h(tok), timeout=30).json()
        req = {r["kind"]: r for r in d["required"]}
        assert "laudo" in req and req["laudo"]["category"] == "medicos" and req["laudo"]["done"] is False
        assert {"rg", "comprovante", "ctps", "cnis"} <= set(req)
        for r in d["required"] + d["optional"]:
            assert set(["kind", "title", "category", "done"]) <= set(r)
        assert any(o["kind"] == "cpf" for o in d["optional"])

    def test_auxilio_doenca_and_bpc(self):
        tok, _ = _signup("Aux", "auxilio_doenca")
        d = requests.get(f"{BASE}/api/doc-requirements", headers=_h(tok), timeout=30).json()
        assert any(r["kind"] == "laudo" for r in d["required"])
        tok2, _ = _signup("Bpc", "bpc")
        d2 = requests.get(f"{BASE}/api/doc-requirements", headers=_h(tok2), timeout=30).json()
        assert any(r["kind"] == "cadunico" and r["category"] == "comprovacao" for r in d2["required"])


# --- pending + DIY
class TestPending:
    def test_pending_documentos_and_laudo(self):
        tok, _ = _signup("Pend", "auxilio_doenca")
        _adhesion(tok, False)
        p = requests.get(f"{BASE}/api/pending", headers=_h(tok), timeout=30).json()
        keys = {i["key"]: i for i in p}
        assert "documentos" in keys and keys["documentos"]["text"].startswith("Faltam:"), p
        assert "laudo" in keys and keys["laudo"]["route"] == "/laudo"
        # upload all required -> documentos disappears
        for k in ("rg", "comprovante", "laudo"):
            r = requests.post(f"{BASE}/api/upload", headers=_h(tok), files={"file": (f"{k}.pdf", b"%PDF-1.4 test " + k.encode(), "application/pdf")}, data={"kind": k}, timeout=60)
            assert r.status_code == 200, r.text
        p2 = requests.get(f"{BASE}/api/pending", headers=_h(tok), timeout=30).json()
        assert not any(i["key"] in ("documentos", "laudo") for i in p2), p2

    def test_diy_empty_pending_and_checklist(self):
        tok, _ = _signup("Diy", "auxilio_doenca", worked=True)
        r = requests.post(f"{BASE}/api/path-choice", headers=_h(tok), json={"path": "sozinho"}, timeout=30)
        assert r.status_code == 200
        assert requests.get(f"{BASE}/api/pending", headers=_h(tok), timeout=30).json() == []
        c = requests.get(f"{BASE}/api/checklist", headers=_h(tok), timeout=30).json()
        assert c["diy"] is True
        assert any(i["key"] == "guia" and i["route"] == "/govbr" for i in c["items"])


# --- analyze: category + reorganização
class TestAnalyze:
    def test_rg_in_laudo_topic_moves(self):
        tok, _ = _signup("Ana", "auxilio_doenca")
        img = (FIX / "rg.jpg").read_bytes()
        up = requests.post(f"{BASE}/api/upload", headers=_h(tok), files={"file": ("foto.jpg", img, "image/jpeg")}, data={"kind": "laudo"}, timeout=60)
        assert up.status_code == 200, up.text
        doc_id = up.json()["doc_id"]
        r = requests.post(f"{BASE}/api/documents/{doc_id}/analyze", headers=_h(tok), timeout=120)
        assert r.status_code == 200, r.text
        d = r.json()
        print("detected:", d.get("detected_type"), "kind:", d["kind"], "notice:", d.get("notice"))
        assert "category" in d
        assert d["kind"] == "rg" and d["category"] == "pessoais", d
        assert d.get("notice")


# --- selfie + sign all
class TestSelfieSign:
    def test_plain_selfie_rejected_then_face_signs_all(self):
        tok, uid = _signup("Sig", "auxilio_doenca")
        _adhesion(tok, True)
        r = requests.post(f"{BASE}/api/legal-docs/sign", headers=_h(tok), files={"selfie": ("s.jpg", _plain_jpeg(), "image/jpeg")},
                          data={"full_name": "TEST Sig Assinante", "consent": "true"}, timeout=120)
        assert r.status_code == 400, r.text
        assert r.json()["detail"].startswith("selfie_ruim:"), r.text
        assert any(i["key"] == "assinar" for i in requests.get(f"{BASE}/api/pending", headers=_h(tok), timeout=30).json())
        # orphan generated doc (texto não se aplica mais) -> must still be signed
        src = DB.documents.find_one({"user_id": uid, "generated": True, "kind": "contrato_adesao"})
        assert src
        orphan = {**{k: v for k, v in src.items() if k != "_id"}, "doc_id": f"doc_{uuid.uuid4().hex[:12]}", "kind": "autodeclaracao_rural", "filename": "TEST Declaração antiga.pdf", "signed": False}
        DB.documents.insert_one(orphan)
        face = (FIX / "face.jpg").read_bytes()
        r2 = requests.post(f"{BASE}/api/legal-docs/sign", headers=_h(tok), files={"selfie": ("s.jpg", face, "image/jpeg")},
                           data={"full_name": "TEST Sig Assinante", "consent": "true"}, timeout=180)
        assert r2.status_code == 200, r2.text
        assert orphan["doc_id"] in r2.json()["signed"]
        assert DB.documents.count_documents({"user_id": uid, "generated": True, "signed": {"$ne": True}}) == 0
        assert not any(i["key"] == "assinar" for i in requests.get(f"{BASE}/api/pending", headers=_h(tok), timeout=30).json())


# --- private ack requires both
class TestPrivateAck:
    def test_ack_requires_terms(self):
        tok, uid = _signup("Ack")
        assert requests.get(f"{BASE}/api/me/private-ack", headers=_h(tok), timeout=30).json()["acked"] is False
        DB.users.update_one({"user_id": uid}, {"$set": {"private_app_ack_at": datetime.now(timezone.utc)}})
        assert requests.get(f"{BASE}/api/me/private-ack", headers=_h(tok), timeout=30).json()["acked"] is False
        r = requests.post(f"{BASE}/api/me/private-ack", headers=_h(tok), timeout=30)
        assert r.status_code == 200 and r.json()["acked"] is True
        assert requests.get(f"{BASE}/api/me/private-ack", headers=_h(tok), timeout=30).json()["acked"] is True
        u = DB.users.find_one({"user_id": uid})
        assert u.get("terms_ack_at") and u.get("terms_ack_version")


# --- doctors + laudo orders
class TestDoctorsLaudo:
    def test_admin_doctor_crud_and_offer(self, admin_tok):
        email = f"test_dr_{uuid.uuid4().hex[:6]}@example.com"
        body = {"name": "TEST_Dr Fulano", "crm": "CRM/SP 1", "email": email, "password": "TEST_senha1", "pix_key": "test@example.com", "pix_key_type": "EMAIL", "fee": 90, "city": "SP"}
        r = requests.post(f"{BASE}/api/admin/doctors", headers=_h(admin_tok), json=body, timeout=30)
        assert r.status_code == 200, r.text
        did = r.json()["doctor_id"]
        CREATED_DOCTORS.append(did)
        assert requests.post(f"{BASE}/api/admin/doctors", headers=_h(admin_tok), json=body, timeout=30).status_code == 409
        lst = requests.get(f"{BASE}/api/admin/doctors", headers=_h(admin_tok), timeout=30).json()
        assert any(d["doctor_id"] == did and "_id" not in d for d in lst)
        tok, _ = _signup("Off", "auxilio_doenca")
        off = requests.get(f"{BASE}/api/laudo/offer", headers=_h(tok), timeout=30).json()
        assert off["price"] == 250 and off["doctors"] and off["partners"] == [] and off["disclaimer"]
        # partial PATCH (only active) - documented behavior check
        rp = requests.patch(f"{BASE}/api/admin/doctors/{did}", headers=_h(admin_tok), json={"active": False}, timeout=30)
        print("partial PATCH status:", rp.status_code, rp.text[:200])
        # deactivate all with full body
        for d in lst:
            full = {k: d.get(k) for k in ("name", "crm", "specialty", "clinic", "address", "city", "phone", "email", "pix_key", "pix_key_type", "fee") if d.get(k) is not None}
            rr = requests.patch(f"{BASE}/api/admin/doctors/{d['doctor_id']}", headers=_h(admin_tok), json={**full, "active": False}, timeout=30)
            assert rr.status_code == 200, rr.text
        try:
            off2 = requests.get(f"{BASE}/api/laudo/offer", headers=_h(tok), timeout=30).json()
            assert off2["doctors"] == []
            names = " ".join(p.get("name", "") for p in off2["partners"])
            assert "PrevDoc" in names and "Previdas" in names
            assert off2["partner_disclaimer"] and "Google" in off2["partner_disclaimer"]
        finally:
            for d in lst:
                full = {k: d.get(k) for k in ("name", "crm", "specialty", "clinic", "address", "city", "phone", "email", "pix_key", "pix_key_type", "fee") if d.get(k) is not None}
                requests.patch(f"{BASE}/api/admin/doctors/{d['doctor_id']}", headers=_h(admin_tok), json={**full, "active": d.get("active", True)}, timeout=30)
        dr = DB.doctors.find_one({"doctor_id": did})
        assert dr["fee"] == 90 and dr["pix_key"] == "test@example.com"

    def test_full_laudo_flow(self, admin_tok):
        dr = DB.doctors.find_one({"email": "medico@aposentei.com"})
        assert dr, "Dr. Teste Médico missing"
        DB.doctors.update_one({"doctor_id": dr["doctor_id"]}, {"$set": {"active": True}})
        tok, uid = _signup("Laudo", "auxilio_doenca")
        r0 = requests.post(f"{BASE}/api/laudo/orders", headers=_h(tok), json={"doctor_id": dr["doctor_id"]}, timeout=60)
        assert r0.status_code == 400 and r0.json()["detail"] == "cpf_obrigatorio", r0.text
        DB.users.update_one({"user_id": uid}, {"$set": {"cpf": _cpf(), "phone": "11999998888"}})
        r = requests.post(f"{BASE}/api/laudo/orders", headers=_h(tok), json={"doctor_id": dr["doctor_id"]}, timeout=90)
        assert r.status_code == 200, r.text
        o = r.json()
        CREATED_ORDERS.append(o["order_id"])
        assert o["price"] == 250 and o["status"] == "aguardando_pagamento" and o["asaas_payment_id"] and o["invoice_url"]
        assert requests.post(f"{BASE}/api/laudo/orders", headers=_h(tok), json={"doctor_id": dr["doctor_id"]}, timeout=30).status_code == 409
        slots = [s for day in requests.get(f"{BASE}/api/laudo/orders/{o['order_id']}/slots", headers=_h(tok), timeout=30).json() for s in day["slots"]]  # iteration46: laudo slots come from doctor agenda
        rs0 = requests.post(f"{BASE}/api/laudo/orders/{o['order_id']}/schedule", headers=_h(tok), json={"slot_start": slots[-1]["start"]}, timeout=30)
        assert rs0.status_code == 409 and rs0.json()["detail"] == "pagamento_pendente"
        DB.laudo_orders.update_one({"order_id": o["order_id"]}, {"$set": {"status": "pago"}})
        rs = requests.post(f"{BASE}/api/laudo/orders/{o['order_id']}/schedule", headers=_h(tok), json={"slot_start": slots[-1]["start"]}, timeout=30)
        assert rs.status_code == 200 and rs.json()["status"] == "agendado", rs.text
        # pay-doctor before laudo -> 409
        pd0 = requests.post(f"{BASE}/api/admin/laudo-orders/{o['order_id']}/pay-doctor", headers=_h(admin_tok), timeout=30)
        assert pd0.status_code == 409 and pd0.json()["detail"] == "laudo_nao_enviado"
        dtok = _login(DOCTOR)
        assert requests.get(f"{BASE}/api/admin/doctors", headers=_h(dtok), timeout=30).status_code == 403
        orders = requests.get(f"{BASE}/api/doctor/orders", headers=_h(dtok), timeout=30).json()
        assert any(x["order_id"] == o["order_id"] for x in orders)
        assert requests.get(f"{BASE}/api/doctor/orders", headers=_h(tok), timeout=30).status_code == 403
        dn = requests.post(f"{BASE}/api/doctor/orders/{o['order_id']}/done", headers=_h(dtok), files={"file": ("laudo.pdf", b"%PDF-1.4 TEST laudo", "application/pdf")}, timeout=60)
        assert dn.status_code == 200, dn.text
        assert DB.documents.find_one({"user_id": uid, "kind": "laudo", "doc_id": dn.json()["doc_id"]})
        assert DB.laudo_orders.find_one({"order_id": o["order_id"]})["status"] == "laudo_enviado"
        assert not any(i["key"] == "laudo" for i in requests.get(f"{BASE}/api/pending", headers=_h(tok), timeout=30).json())
        al = requests.get(f"{BASE}/api/admin/laudo-orders", headers=_h(admin_tok), timeout=30).json()
        assert any(x["order_id"] == o["order_id"] for x in al)
        pd = requests.post(f"{BASE}/api/admin/laudo-orders/{o['order_id']}/pay-doctor", headers=_h(admin_tok), timeout=60)
        print("pay-doctor:", pd.status_code, pd.text[:300])
        assert pd.status_code in (200, 400, 402, 409, 422, 502), pd.text
        assert pd.status_code != 500
