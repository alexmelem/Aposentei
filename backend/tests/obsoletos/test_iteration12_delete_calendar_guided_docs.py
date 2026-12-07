# Iteration 12: admin delete client, guided-plan legal docs (4 docs incl. PrevSempre), legal-docs/generate, meetings for calendar
import io
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
import requests
from pymongo import MongoClient

BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL") or [l.split("=", 1)[1].strip() for l in Path("/app/frontend/.env").read_text().splitlines() if l.startswith("EXPO_PUBLIC_BACKEND_URL=")][0]
BASE = BASE.rstrip("/")
env = {l.split("=", 1)[0]: l.split("=", 1)[1].strip().strip('"') for l in Path("/app/backend/.env").read_text().splitlines() if "=" in l}
db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
CONTACT = {"whatsapp": "11999990000", "cep": "01001000", "logradouro": "Praça da Sé", "numero": "1", "bairro": "Sé", "cidade": "São Paulo", "uf": "SP", "cpf": "52998224725"}
CREATED = []
KINDS = {"procuracao", "termo_representacao", "declaracao", "autorizacao_desconto"}


def H(t):
    return {"Authorization": f"Bearer {t}"}


def mk(tag, triage=True, plan=None):
    email = f"test_it12{tag.lower()}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": f"TEST_IT12 {tag} Silva"})
    assert r.status_code == 200, r.text
    d = r.json(); uid = d["user"]["user_id"]; tok = d["session_token"]
    CREATED.append(uid)
    db.users.update_one({"user_id": uid}, {"$set": CONTACT})
    if triage:
        db.triages.insert_one({"triage_id": f"tri_{uuid.uuid4().hex[:12]}", "user_id": uid, "answers": {"quiz_id": "qz_test"}, "qa": [],
                               "recommended_benefit": "auxilio_doenca", "ai_explanation": "TEST_", "created_at": datetime.now(timezone.utc)})
    if plan is not None:
        r = requests.post(f"{BASE}/api/adhesion", headers=H(tok), json={"with_lawyer": plan, "accepted": True, "authorize_discount": True})
        assert r.status_code == 200, r.text
    return tok, uid


@pytest.fixture(scope="module")
def admin():
    r = requests.post(f"{BASE}/api/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"})
    if r.status_code != 200:
        pytest.skip("admin login failed")
    d = r.json()
    yield d["session_token"], d["user"]["user_id"]
    for uid in CREATED:  # cleanup only what we created
        requests.delete(f"{BASE}/api/admin/clients/{uid}", headers=H(d["session_token"]))


def pdf_text(tok, doc_id):
    from pypdf import PdfReader
    r = requests.get(f"{BASE}/api/files/{doc_id}", headers=H(tok))
    assert r.status_code == 200
    return "\n".join(p.extract_text() for p in PdfReader(io.BytesIO(r.content)).pages)


# --- Guided plan legal docs
class TestGuidedDocs:
    def test_guided_adhesion_generates_4_docs(self, admin):
        tok, uid = mk("G", plan=False)
        st = requests.get(f"{BASE}/api/legal-docs/status", headers=H(tok)).json()
        kinds = [d["kind"] for d in st["documents"]]
        assert set(kinds) == KINDS and len(kinds) == 4, kinds
        proc = [d for d in st["documents"] if d["kind"] == "procuracao"][0]
        assert proc["filename"].lower() == "procuração para requerimento administrativo no inss.pdf", proc["filename"]
        txt = pdf_text(tok, proc["doc_id"])
        assert "REQUERIMENTO ADMINISTRATIVO" in txt and "ad judicia" not in txt
        pv = [d for d in st["documents"] if d["kind"] == "autorizacao_desconto"][0]
        assert "PREVSEMPRE" in pdf_text(tok, pv["doc_id"]).upper()
        TestGuidedDocs.tok, TestGuidedDocs.uid = tok, uid

    def test_generate_guided_no_duplicates(self, admin):
        r = requests.post(f"{BASE}/api/legal-docs/generate", headers=H(self.tok))
        assert r.status_code == 200, r.text
        assert {d["kind"] for d in r.json()["documents"]} == KINDS
        st = requests.get(f"{BASE}/api/legal-docs/status", headers=H(self.tok)).json()
        assert len(st["documents"]) == 4

    def test_sign_guided_keeps_guided_content(self, admin):
        from PIL import Image
        b = io.BytesIO(); Image.effect_noise((200, 250), 80).convert("RGB").save(b, "JPEG"); b.seek(0)
        r = requests.post(f"{BASE}/api/legal-docs/sign", headers=H(self.tok), files={"selfie": ("s.jpg", b, "image/jpeg")},
                          data={"full_name": "TEST_IT12 G Silva", "consent": "true"})
        assert r.status_code == 200, r.text
        assert len(r.json()["signed"]) == 4
        st = requests.get(f"{BASE}/api/legal-docs/status", headers=H(self.tok)).json()
        assert all(d["signed"] for d in st["documents"])
        proc = [d for d in st["documents"] if d["kind"] == "procuracao"][0]
        txt = pdf_text(self.tok, proc["doc_id"])
        assert "ASSINADO ELETRONICAMENTE" in txt
        # signed PDF must keep the guided-plan wording (not lawyer/ad judicia procuração)
        assert "REQUERIMENTO ADMINISTRATIVO" in txt and "ad judicia" not in txt, txt[:600]
        decl = [d for d in st["documents"] if d["kind"] == "declaracao"][0]
        assert "USO GUIADO" in pdf_text(self.tok, decl["doc_id"]).upper()

    def test_juridico_has_4_docs(self, admin):
        tok, _ = mk("J", plan=True)
        st = requests.get(f"{BASE}/api/legal-docs/status", headers=H(tok)).json()
        assert {d["kind"] for d in st["documents"]} == KINDS and len(st["documents"]) == 4

    def test_generate_without_plan_400(self, admin):
        tok, uid = mk("N", triage=False)
        r = requests.post(f"{BASE}/api/legal-docs/generate", headers=H(tok))
        assert r.status_code == 400 and r.json()["detail"] == "plano_nao_contratado"
        assert requests.get(f"{BASE}/api/legal-docs/status", headers=H(tok)).json()["documents"] == []
        TestGuidedDocs.ntok, TestGuidedDocs.nuid = tok, uid


# --- Meeting shows in admin requests (calendar source)
class TestMeeting:
    def test_create_meeting_and_admin_sees(self, admin):
        tok, uid = mk("M", plan=True)
        slots = requests.get(f"{BASE}/api/slots", headers=H(tok)).json()
        start = [s for d in slots for s in d["slots"]][0]["start"]
        r = requests.post(f"{BASE}/api/help-requests", headers=H(tok), json={"step": "TEST_calendario", "slot_start": start})
        assert r.status_code == 200, r.text
        rows = requests.get(f"{BASE}/api/admin/requests", headers=H(admin[0])).json()
        mine = [x for x in rows if x.get("user_id") == uid or (x.get("client") or {}).get("user_id") == uid]
        assert mine and mine[0]["scheduled_at"]
        TestMeeting.uid = uid


# --- Admin delete client
class TestAdminDelete:
    def test_non_admin_forbidden(self, admin):
        tok, uid = mk("X", triage=False)
        r = requests.delete(f"{BASE}/api/admin/clients/{TestMeeting.uid}", headers=H(tok))
        assert r.status_code == 403

    def test_cannot_delete_admin(self, admin):
        r = requests.delete(f"{BASE}/api/admin/clients/{admin[1]}", headers=H(admin[0]))
        assert r.status_code == 400 and r.json()["detail"] == "nao_pode_excluir_admin"

    def test_delete_purges_all(self, admin):
        uid = TestMeeting.uid
        assert db.appointments.count_documents({"user_id": uid}) >= 1 and db.documents.count_documents({"user_id": uid}) >= 4
        r = requests.delete(f"{BASE}/api/admin/clients/{uid}", headers=H(admin[0]))
        assert r.status_code == 200 and r.json()["ok"] is True
        for c in ("users", "documents", "adhesions", "triages", "billings", "notifications", "appointments", "user_sessions", "debit_auth"):
            assert db[c].count_documents({"user_id": uid}) == 0, c
        assert requests.get(f"{BASE}/api/admin/clients/{uid}", headers=H(admin[0])).status_code == 404
        clients = requests.get(f"{BASE}/api/admin/clients", headers=H(admin[0])).json()
        assert uid not in str(clients)

    def test_delete_again_404(self, admin):
        r = requests.delete(f"{BASE}/api/admin/clients/{TestMeeting.uid}", headers=H(admin[0]))
        assert r.status_code == 404

    def test_deleted_user_token_invalid(self, admin):
        uid = TestGuidedDocs.nuid
        assert requests.delete(f"{BASE}/api/admin/clients/{uid}", headers=H(admin[0])).status_code == 200
        assert requests.get(f"{BASE}/api/legal-docs/status", headers=H(TestGuidedDocs.ntok)).status_code == 401
