"""Iteration 39 backend tests — GET /api/checklist + GET /api/admin/signatures + rename."""
import os
import io
import time
import uuid
import struct
import zlib
import pytest
import requests
from datetime import datetime, timedelta, timezone
from pathlib import Path
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[2]


def _load_env():
    envs = {}
    for p in [ROOT / "backend" / ".env", ROOT / "frontend" / ".env"]:
        if p.exists():
            for line in p.read_text().splitlines():
                if "=" in line and not line.strip().startswith("#"):
                    k, v = line.split("=", 1)
                    envs[k.strip()] = v.strip().strip('"')
    return envs


ENV = _load_env()
BASE_URL = (ENV.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL") or "").rstrip("/")
MONGO_URL = ENV.get("MONGO_URL") or os.environ.get("MONGO_URL")
DB_NAME = ENV.get("DB_NAME") or "test_database"
ADMIN_EMAIL = ENV.get("ADMIN_EMAIL") or "equipe@inssfacil.com"
ADMIN_PASSWORD = ENV.get("ADMIN_PASSWORD") or "EquipeINSS2026"

assert BASE_URL, "EXPO_PUBLIC_BACKEND_URL missing"
assert MONGO_URL, "MONGO_URL missing"


# -------- helpers --------
def _jpeg(size=3000):
    """Return a real JPEG blob (PIL-decodable) with size >= size bytes."""
    from PIL import Image
    img = Image.new("RGB", (200, 200), (120, 160, 220))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=90)
    data = buf.getvalue()
    if len(data) < size:
        # Pad via a larger image if needed (JPEG min for 200x200 solid is ~2.5KB)
        img = Image.new("RGB", (400, 400), (120, 160, 220))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=95)
        data = buf.getvalue()
    return data


def _signup(email_prefix):
    email = f"TEST_{email_prefix}_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE_URL}/api/auth/signup", json={"name": "TEST User", "email": email, "password": "TestPass123!"}, timeout=30)
    r.raise_for_status()
    data = r.json()
    return email, data["session_token"], data["user"]["user_id"]


def _login(email, password):
    r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": password}, timeout=30)
    r.raise_for_status()
    return r.json()["session_token"]


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def mongo():
    cli = MongoClient(MONGO_URL)
    yield cli[DB_NAME]
    cli.close()


@pytest.fixture(scope="module")
def admin_tok():
    return _login(ADMIN_EMAIL, ADMIN_PASSWORD)


# --------------------- GET /api/checklist ---------------------
class TestChecklistUnauthenticated:
    def test_401_without_login(self):
        r = requests.get(f"{BASE_URL}/api/checklist", timeout=15)
        assert r.status_code == 401, r.text


class TestChecklistFreshUser:
    def test_fresh_user_only_triagem_contato_plano(self):
        _, tok, uid = _signup("chk_fresh")
        try:
            r = requests.get(f"{BASE_URL}/api/checklist", headers=_h(tok), timeout=30)
            assert r.status_code == 200, r.text
            data = r.json()
            keys = [i["key"] for i in data["items"]]
            assert keys == ["triagem", "contato", "plano"], keys
            for i in data["items"]:
                assert i["done"] is False, i
            assert data["total"] == 3
            assert data["pending"] == 3
            assert data["done"] == 0
            assert data["done"] + data["pending"] == data["total"]
            assert data["ready"] is False
            # no docs/gov/declaracoes/assinar
            assert "documentos" not in keys
            assert "gov" not in keys
            assert "declaracoes" not in keys
            assert "assinar" not in keys
        finally:
            requests.post(f"{BASE_URL}/api/auth/logout", headers=_h(tok), timeout=10)


class TestChecklistAfterTriageAndAdhesion:
    def test_after_triage_and_adhesion_shows_docs_gov_assinar(self, mongo):
        _, tok, uid = _signup("chk_adh")
        try:
            # triagem (BPC: baixa renda + 65+)
            r = requests.post(f"{BASE_URL}/api/triage", headers=_h(tok),
                              json={"idade": 67, "renda_familiar_baixa": True}, timeout=30)
            assert r.status_code == 200, r.text
            rec = r.json().get("recommended_benefit")
            assert rec == "bpc", rec
            # adesão
            r = requests.post(f"{BASE_URL}/api/adhesion", headers=_h(tok),
                              json={"with_lawyer": False, "accepted": True, "authorize_discount": True}, timeout=30)
            assert r.status_code == 200, r.text
            # checklist
            r = requests.get(f"{BASE_URL}/api/checklist", headers=_h(tok), timeout=30)
            assert r.status_code == 200, r.text
            data = r.json()
            keys = [i["key"] for i in data["items"]]
            for req in ("triagem", "contato", "plano", "documentos", "gov", "assinar"):
                assert req in keys, f"missing {req} in {keys}"
            # BPC must require 'grupo_familiar' declaration
            assert "declaracoes" in keys, keys
            # extras from /pending (BPC -> cadunico)
            assert "cadunico" in keys, keys
            # totals consistent
            assert data["total"] == len(data["items"])
            pend_count = sum(1 for i in data["items"] if not i["done"])
            assert data["pending"] == pend_count
            assert data["done"] + data["pending"] == data["total"]
            # not ready yet
            assert data["ready"] is False
            # triagem/plano done=true, documentos false, assinar false
            by_key = {i["key"]: i for i in data["items"]}
            assert by_key["triagem"]["done"] is True
            assert by_key["plano"]["done"] is True
            assert by_key["documentos"]["done"] is False
            assert by_key["gov"]["done"] is False
            assert by_key["declaracoes"]["done"] is False
            assert by_key["cadunico"]["done"] is False
            # routes present
            assert by_key["documentos"]["route"] == "/documents"
            assert by_key["declaracoes"]["route"] == "/declarations"
            # benefit_name reflects BPC
            assert "BPC" in (data["benefit_name"] or "") or "Benefício" in (data["benefit_name"] or "")
        finally:
            requests.post(f"{BASE_URL}/api/auth/logout", headers=_h(tok), timeout=10)


class TestChecklistPensaoCertidaoCasamento:
    def test_pensao_morte_lists_certidao_casamento_extra(self):
        _, tok, uid = _signup("chk_pm")
        try:
            r = requests.post(f"{BASE_URL}/api/triage", headers=_h(tok),
                              json={"familiar_faleceu": True}, timeout=30)
            assert r.status_code == 200
            assert r.json().get("recommended_benefit") == "pensao_morte"
            r = requests.post(f"{BASE_URL}/api/adhesion", headers=_h(tok),
                              json={"with_lawyer": False, "accepted": True, "authorize_discount": True}, timeout=30)
            assert r.status_code == 200
            r = requests.get(f"{BASE_URL}/api/checklist", headers=_h(tok), timeout=30)
            assert r.status_code == 200
            keys = [i["key"] for i in r.json()["items"]]
            # certidao_casamento is an extra pending item for pensao_morte
            assert "certidao_casamento" in keys, keys
            # declaracoes required (uniao for pensao_morte)
            assert "declaracoes" in keys, keys
        finally:
            requests.post(f"{BASE_URL}/api/auth/logout", headers=_h(tok), timeout=10)


# --------------------- GET /api/admin/signatures ---------------------
class TestAdminSignatures403:
    def test_403_for_client(self):
        _, tok, _ = _signup("adm_cli")
        try:
            r = requests.get(f"{BASE_URL}/api/admin/signatures", headers=_h(tok), timeout=15)
            assert r.status_code == 403, r.text
        finally:
            requests.post(f"{BASE_URL}/api/auth/logout", headers=_h(tok), timeout=10)


class TestAdminSignaturesLifecycle:
    """Create a user, generate sign docs via /api/adhesion, confirm presence in admin list,
    sign them via /legal-docs/sign, confirm absence; backdate created_at 5 days -> days==5."""

    def test_full_cycle(self, mongo, admin_tok):
        email, tok, uid = _signup("adm_sig")
        try:
            # triage → adhesion → sign docs are auto-generated
            r = requests.post(f"{BASE_URL}/api/triage", headers=_h(tok),
                              json={"idade": 67, "renda_familiar_baixa": True}, timeout=30)
            assert r.status_code == 200
            r = requests.post(f"{BASE_URL}/api/adhesion", headers=_h(tok),
                              json={"with_lawyer": False, "accepted": True, "authorize_discount": True}, timeout=30)
            assert r.status_code == 200

            # Ensure user has a phone so admin_signatures row includes phone
            mongo.users.update_one({"user_id": uid}, {"$set": {"phone": "(11) 99999-0001", "name": "TEST Sig User"}})

            # Add legal-docs/declarations to be signable
            # Fill declarations first for BPC (grupo_familiar)
            r = requests.post(f"{BASE_URL}/api/declarations", headers=_h(tok),
                              json={"grupo_familiar": {"renda_mensal": 1500, "membros": []}}, timeout=30)
            assert r.status_code in (200, 201), r.text

            # Admin list must contain this user
            r = requests.get(f"{BASE_URL}/api/admin/signatures", headers=_h(admin_tok), timeout=30)
            assert r.status_code == 200, r.text
            rows = r.json()
            assert isinstance(rows, list)
            me = next((x for x in rows if x.get("user_id") == uid), None)
            assert me is not None, "user not in admin signatures list"
            assert me["name"] == "TEST Sig User"
            assert me["phone"] == "(11) 99999-0001"
            assert me["count"] >= 1
            assert isinstance(me["documents"], list) and len(me["documents"]) >= 1
            assert "days" in me and me["days"] >= 0
            assert me["reminders"] == 0
            assert me["active"] is True

            # Sort order: days desc
            days_series = [r["days"] for r in rows]
            assert days_series == sorted(days_series, reverse=True), days_series

            # Backdate the oldest generated+unsigned doc to 5 days ago → days==5
            five_days_ago = datetime.now(timezone.utc) - timedelta(days=5, hours=1)
            upd = mongo.documents.update_many(
                {"user_id": uid, "generated": True, "signed": {"$ne": True}},
                {"$set": {"created_at": five_days_ago}},
            )
            assert upd.modified_count >= 1

            r = requests.get(f"{BASE_URL}/api/admin/signatures", headers=_h(admin_tok), timeout=30)
            assert r.status_code == 200
            me2 = next((x for x in r.json() if x.get("user_id") == uid), None)
            assert me2 is not None
            assert me2["days"] == 5, me2["days"]

            # Now sign all docs via /legal-docs/sign
            selfie = _jpeg(4000)
            files = {"selfie": ("selfie.jpg", selfie, "image/jpeg")}
            data = {"full_name": "TEST Sig User Teste", "consent": "true"}
            r = requests.post(f"{BASE_URL}/api/legal-docs/sign", headers=_h(tok), files=files, data=data, timeout=60)
            assert r.status_code == 200, r.text
            signed = r.json().get("signed") or []
            assert len(signed) >= 1

            # User must now be absent from admin list
            r = requests.get(f"{BASE_URL}/api/admin/signatures", headers=_h(admin_tok), timeout=30)
            assert r.status_code == 200
            uids = [x.get("user_id") for x in r.json()]
            assert uid not in uids, "user should be gone from admin list after signing"

        finally:
            # Cleanup: remove created documents, triages, adhesions, declarations for this user
            try:
                mongo.documents.delete_many({"user_id": uid})
                mongo.triages.delete_many({"user_id": uid})
                mongo.adhesions.delete_many({"user_id": uid})
                mongo.users.delete_one({"user_id": uid})
                mongo.user_sessions.delete_many({"user_id": uid})
            except Exception:
                pass


# --------------------- Nome: nenhuma menção a "INSS Fácil" nas páginas públicas ---------------------
class TestRenamePublicPages:
    @pytest.mark.parametrize("path", ["/api/conheca", "/api/privacidade", "/api/excluir-conta"])
    def test_no_inss_facil(self, path):
        r = requests.get(f"{BASE_URL}{path}", timeout=30)
        assert r.status_code == 200, r.text
        body = r.text
        # Accept 'Aposentei!' or legal company name, but never 'INSS Fácil'
        assert "INSS Fácil" not in body, f"'INSS Fácil' found in {path}"
        assert "INSS Facil" not in body, f"'INSS Facil' found in {path}"
