"""Iteration 38: PPP letter + BPC group decl + sign nudge (3-day reminder).

Safety: NEVER calls POST /api/ppp (production Asaas) or admin payment routes.
Only safe endpoints: /api/ppp/letter (PDF only), signup/triage, declarations,
admin login + /api/admin/notifications/run-nudges, direct Mongo mutations.
"""
import io
import os
import time
import uuid
import pytest
import requests
from datetime import datetime, timedelta, timezone

def _load_env_val(path, key):
    try:
        for line in open(path):
            if line.startswith(key + "="):
                return line.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return None


BASE_URL = (os.environ.get("EXPO_PUBLIC_BACKEND_URL") or _load_env_val("/app/frontend/.env", "EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
API = f"{BASE_URL}/api"
CLIENT_EMAIL = "teste@inssfacil.com"
CLIENT_PASSWORD = "teste123"
ADMIN_EMAIL = "equipe@inssfacil.com"
ADMIN_PASSWORD = "EquipeINSS2026"


def _auth(session_token):
    return {"Authorization": f"Bearer {session_token}"}


@pytest.fixture(scope="module")
def client_token():
    r = requests.post(f"{API}/auth/login", json={"email": CLIENT_EMAIL, "password": CLIENT_PASSWORD}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()["session_token"]


@pytest.fixture(scope="module")
def mongo():
    from pymongo import MongoClient
    url = os.environ.get("MONGO_URL") or _load_env_val("/app/backend/.env", "MONGO_URL")
    db_name = os.environ.get("DB_NAME") or _load_env_val("/app/backend/.env", "DB_NAME")
    client = MongoClient(url)
    return client[db_name]


# ---- Section A: PPP letter ----
class TestPppLetter:
    def test_unauth_401(self):
        r = requests.post(f"{API}/ppp/letter", json={"empresa": "ACME LTDA"}, timeout=20)
        assert r.status_code in (401, 403), r.status_code

    def test_empresa_too_short_422(self, client_token):
        r = requests.post(f"{API}/ppp/letter", json={"empresa": "AB"}, headers=_auth(client_token), timeout=20)
        assert r.status_code == 422, r.text

    def test_generate_success_ex_employee_and_pdf(self, client_token):
        empresa = f"TEST_Empresa Metal SA {uuid.uuid4().hex[:6]}"
        body = {"empresa": empresa, "funcao": "soldador", "periodo": "03/1990 a 06/2004", "empregado_atual": False}
        r = requests.post(f"{API}/ppp/letter", json=body, headers=_auth(client_token), timeout=30)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["doc_id"].startswith("doc_")
        assert j["filename"].endswith(".pdf")
        assert "url" in j
        url = j["url"] if j["url"].startswith("http") else f"{BASE_URL}{j['url']}"

        # Wrong signature -> 403
        # swap last char of s param
        from urllib.parse import urlparse, parse_qs
        pr = urlparse(url)
        q = parse_qs(pr.query)
        s = q["s"][0]
        bad = s[:-1] + ("0" if s[-1] != "0" else "1")
        bad_url = url.replace(f"s={s}", f"s={bad}")
        rb = requests.get(bad_url, timeout=20)
        assert rb.status_code == 403, rb.status_code

        # Good GET -> 200, application/pdf, %PDF
        rg = requests.get(url, timeout=30)
        assert rg.status_code == 200, rg.status_code
        assert rg.headers.get("content-type", "").startswith("application/pdf")
        assert rg.content.startswith(b"%PDF"), rg.content[:20]

        # Extract text via pypdf
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(rg.content))
        text = "\n".join(p.extract_text() or "" for p in reader.pages)
        assert empresa in text, f"empresa missing: {text[:200]}"
        assert "Perfil Profissiográfico Previdenciário" in text
        assert "Lei nº 8.213" in text
        assert "ex-empregado(a)" in text
        assert "Recebido pela empresa em" in text
        # Client name + CPF present (from Maria Teste profile). Just check for CPF label.
        assert "CPF" in text

        # Appears in GET /api/documents with kind carta_ppp
        rd = requests.get(f"{API}/documents", headers=_auth(client_token), timeout=20)
        assert rd.status_code == 200
        docs = rd.json()
        assert any(d.get("doc_id") == j["doc_id"] and d.get("kind") == "carta_ppp" for d in docs), docs[:3]

    def test_generate_success_current_employee_wording(self, client_token):
        empresa = f"TEST_Fabrica Barulho {uuid.uuid4().hex[:6]}"
        body = {"empresa": empresa, "empregado_atual": True}
        r = requests.post(f"{API}/ppp/letter", json=body, headers=_auth(client_token), timeout=30)
        assert r.status_code == 200, r.text
        url = r.json()["url"]
        url = url if url.startswith("http") else f"{BASE_URL}{url}"
        rg = requests.get(url, timeout=30)
        assert rg.status_code == 200
        from pypdf import PdfReader
        text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(rg.content)).pages)
        assert "empregado(a) desta empresa" in text or ", empregado(a) " in text
        assert "ex-empregado(a)" not in text


# ---- Section B: BPC declarations ----
def _signup_bpc_user(mongo):
    """Create a fresh TEST_ user and triage -> bpc."""
    email = f"TEST_bpc_{uuid.uuid4().hex[:10]}@example.com"
    password = "Teste12345"
    r = requests.post(f"{API}/auth/signup", json={"name": "TEST_BPC User", "email": email, "password": password}, timeout=30)
    assert r.status_code == 200, r.text
    tok = r.json()["session_token"]
    # triage: elderly + low income -> bpc
    r2 = requests.post(f"{API}/triage", json={"idade": 67, "renda_familiar_baixa": True}, headers=_auth(tok), timeout=30)
    assert r2.status_code == 200, r2.text
    assert r2.json().get("recommended_benefit") == "bpc", r2.json()
    user_id = r.json()["user"]["user_id"]
    return tok, user_id, email


class TestBpcDeclarations:
    def test_needed_grupo_familiar(self, mongo):
        tok, uid, _ = _signup_bpc_user(mongo)
        r = requests.get(f"{API}/declarations", headers=_auth(tok), timeout=20)
        assert r.status_code == 200, r.text
        assert r.json().get("needed") == ["grupo_familiar"], r.json()

    def test_empty_body_400(self, mongo):
        tok, _, _ = _signup_bpc_user(mongo)
        r = requests.post(f"{API}/declarations", json={}, headers=_auth(tok), timeout=20)
        assert r.status_code == 400, r.text
        assert r.json().get("detail") == "faltam_respostas"

    def test_short_name_422(self, mongo):
        tok, _, _ = _signup_bpc_user(mongo)
        body = {"grupo_familiar": {"renda_propria": 0, "membros": [{"nome": "AB", "parentesco": "filho", "nascimento": "", "renda": 0}]}}
        r = requests.post(f"{API}/declarations", json=body, headers=_auth(tok), timeout=20)
        assert r.status_code == 422, r.text

    def test_negative_income_422(self, mongo):
        tok, _, _ = _signup_bpc_user(mongo)
        body = {"grupo_familiar": {"renda_propria": 0, "membros": [{"nome": "Fulano Silva", "parentesco": "filho", "renda": -1}]}}
        r = requests.post(f"{API}/declarations", json=body, headers=_auth(tok), timeout=20)
        assert r.status_code == 422, r.text

    def test_too_many_members_422(self, mongo):
        tok, _, _ = _signup_bpc_user(mongo)
        ms = [{"nome": f"Pessoa Numero {i}", "parentesco": "filho", "renda": 0} for i in range(16)]
        body = {"grupo_familiar": {"renda_propria": 0, "membros": ms}}
        r = requests.post(f"{API}/declarations", json=body, headers=_auth(tok), timeout=20)
        assert r.status_code == 422, r.text

    def test_success_generates_pdfs_with_math(self, mongo):
        tok, uid, _ = _signup_bpc_user(mongo)
        body = {"grupo_familiar": {"renda_propria": 500, "membros": [
            {"nome": "Joao Silva Teste", "parentesco": "filho", "renda": 1000},
            {"nome": "Maria Silva Teste", "parentesco": "esposa", "renda": 0},
        ]}}
        r = requests.post(f"{API}/declarations", json=body, headers=_auth(tok), timeout=60)
        assert r.status_code == 200, r.text
        docs = r.json().get("documents", [])
        kinds = sorted(d["kind"] for d in docs)
        assert "termo_responsabilidade" in kinds
        assert "declaracao_grupo_familiar" in kinds

        grupo = next(d for d in docs if d["kind"] == "declaracao_grupo_familiar")
        # Fetch PDF
        rp = requests.get(f"{API}/files/{grupo['doc_id']}", headers=_auth(tok), timeout=30)
        assert rp.status_code == 200, rp.status_code
        from pypdf import PdfReader
        text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(rp.content)).pages)
        assert "Joao Silva Teste" in text
        assert "Maria Silva Teste" in text
        assert "Renda mensal total" in text
        assert "Renda mensal por pessoa" in text
        # total = 500 + 1000 + 0 = 1500 ; members+1 = 3 ; per capita = 500.00
        assert "1.500" in text or "1500,00" in text
        assert "500,00" in text

        # legal-docs/status includes them
        rs = requests.get(f"{API}/legal-docs/status", headers=_auth(tok), timeout=20)
        assert rs.status_code == 200
        kinds_status = {d["kind"] for d in rs.json().get("documents", [])}
        assert "declaracao_grupo_familiar" in kinds_status
        assert "termo_responsabilidade" in kinds_status

    def test_success_no_members_says_alone(self, mongo):
        tok, uid, _ = _signup_bpc_user(mongo)
        body = {"grupo_familiar": {"renda_propria": 0, "membros": []}}
        r = requests.post(f"{API}/declarations", json=body, headers=_auth(tok), timeout=60)
        assert r.status_code == 200, r.text
        grupo = next(d for d in r.json()["documents"] if d["kind"] == "declaracao_grupo_familiar")
        rp = requests.get(f"{API}/files/{grupo['doc_id']}", headers=_auth(tok), timeout=30)
        from pypdf import PdfReader
        text = "\n".join(p.extract_text() or "" for p in PdfReader(io.BytesIO(rp.content)).pages)
        assert "composto somente por mim" in text


# ---- Section C: Pending flow with adhesion + declarations ----
class TestBpcPendingFlow:
    def test_pending_shows_declaracoes_then_assinar(self, mongo):
        tok, uid, _ = _signup_bpc_user(mongo)
        # Adhere first (no lawyer)
        r = requests.post(f"{API}/adhesion", json={"with_lawyer": False, "accepted": True, "authorize_discount": True}, headers=_auth(tok), timeout=30)
        assert r.status_code == 200, r.text
        # Pending -> expects 'declaracoes' before declarations are answered
        r = requests.get(f"{API}/pending", headers=_auth(tok), timeout=20)
        assert r.status_code == 200
        pending = r.json()
        assert "declaracoes" in str(pending), pending

        # Answer declarations
        body = {"grupo_familiar": {"renda_propria": 0, "membros": []}}
        rs = requests.post(f"{API}/declarations", json=body, headers=_auth(tok), timeout=60)
        assert rs.status_code == 200

        # Now pending -> expects 'assinar'
        r2 = requests.get(f"{API}/pending", headers=_auth(tok), timeout=20)
        assert r2.status_code == 200
        pending2 = r2.json()
        assert "assinar" in str(pending2), pending2


# ---- Section D: Sign reminder nudges ----
class TestSignReminderNudge:
    def _admin_token(self):
        r = requests.post(f"{API}/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}, timeout=30)
        assert r.status_code == 200, r.text
        return r.json()["session_token"]

    def test_full_nudge_cycle(self, mongo):
        tok, uid, _ = _signup_bpc_user(mongo)
        # Adhere -> generates unsigned decls (if we also run declarations)
        r = requests.post(f"{API}/adhesion", json={"with_lawyer": False, "accepted": True, "authorize_discount": True}, headers=_auth(tok), timeout=30)
        assert r.status_code == 200
        # Also generate the declarations now so there are docs waiting signature
        rs = requests.post(f"{API}/declarations", json={"grupo_familiar": {"renda_propria": 0, "membros": []}}, headers=_auth(tok), timeout=60)
        assert rs.status_code == 200

        admin_tok = self._admin_token()

        # (1) <3 days old -> no reminder
        r1 = requests.post(f"{API}/admin/notifications/run-nudges", headers=_auth(admin_tok), timeout=30)
        assert r1.status_code == 200, r1.text
        assert r1.json().get("ok") is True
        # The new user's docs shouldn't trigger yet
        u_before = mongo.users.find_one({"user_id": uid}, {"sign_reminder": 1})
        assert (u_before or {}).get("sign_reminder") is None

        # (2) age docs by 4 days -> run -> reminder sent
        four_days_ago = datetime.now(timezone.utc) - timedelta(days=4)
        mongo.documents.update_many(
            {"user_id": uid, "generated": True, "signed": {"$ne": True}},
            {"$set": {"created_at": four_days_ago}},
        )
        r2 = requests.post(f"{API}/admin/notifications/run-nudges", headers=_auth(admin_tok), timeout=30)
        assert r2.status_code == 200
        assert r2.json().get("sign_reminders", 0) >= 1, r2.json()

        u = mongo.users.find_one({"user_id": uid}, {"sign_reminder": 1})
        assert u.get("sign_reminder"), u
        assert u["sign_reminder"].get("count") == 1
        assert u["sign_reminder"].get("at") is not None

        # notification exists with required title
        rn = requests.get(f"{API}/notifications", headers=_auth(tok), timeout=20)
        assert rn.status_code == 200
        notes = rn.json() if isinstance(rn.json(), list) else rn.json().get("items") or rn.json().get("notifications") or []
        titles = [n.get("title", "") for n in notes]
        assert any("Falta a sua assinatura" in t for t in titles), titles

        # (3) immediate second run -> no new reminder (7-day cooldown)
        r3 = requests.post(f"{API}/admin/notifications/run-nudges", headers=_auth(admin_tok), timeout=30)
        u2 = mongo.users.find_one({"user_id": uid}, {"sign_reminder": 1})
        assert u2["sign_reminder"]["count"] == 1

        # (4) move at back 8 days -> run -> count becomes 2
        mongo.users.update_one({"user_id": uid}, {"$set": {"sign_reminder.at": datetime.now(timezone.utc) - timedelta(days=8)}})
        r4 = requests.post(f"{API}/admin/notifications/run-nudges", headers=_auth(admin_tok), timeout=30)
        u3 = mongo.users.find_one({"user_id": uid}, {"sign_reminder": 1})
        assert u3["sign_reminder"]["count"] == 2

        # (5) again 8 days -> count becomes 3
        mongo.users.update_one({"user_id": uid}, {"$set": {"sign_reminder.at": datetime.now(timezone.utc) - timedelta(days=8)}})
        r5 = requests.post(f"{API}/admin/notifications/run-nudges", headers=_auth(admin_tok), timeout=30)
        u4 = mongo.users.find_one({"user_id": uid}, {"sign_reminder": 1})
        assert u4["sign_reminder"]["count"] == 3

        # (6) again 8 days -> should NOT exceed 3
        mongo.users.update_one({"user_id": uid}, {"$set": {"sign_reminder.at": datetime.now(timezone.utc) - timedelta(days=8)}})
        r6 = requests.post(f"{API}/admin/notifications/run-nudges", headers=_auth(admin_tok), timeout=30)
        u5 = mongo.users.find_one({"user_id": uid}, {"sign_reminder": 1})
        assert u5["sign_reminder"]["count"] == 3

    def test_no_adhesion_no_reminder(self, mongo):
        tok, uid, _ = _signup_bpc_user(mongo)
        # Answer decls directly (generates docs) BUT no adhesion
        rs = requests.post(f"{API}/declarations", json={"grupo_familiar": {"renda_propria": 0, "membros": []}}, headers=_auth(tok), timeout=60)
        assert rs.status_code == 200
        four_days_ago = datetime.now(timezone.utc) - timedelta(days=4)
        mongo.documents.update_many(
            {"user_id": uid, "generated": True, "signed": {"$ne": True}},
            {"$set": {"created_at": four_days_ago}},
        )
        admin_tok = self._admin_token()
        r = requests.post(f"{API}/admin/notifications/run-nudges", headers=_auth(admin_tok), timeout=30)
        assert r.status_code == 200
        u = mongo.users.find_one({"user_id": uid}, {"sign_reminder": 1})
        assert (u or {}).get("sign_reminder") is None
