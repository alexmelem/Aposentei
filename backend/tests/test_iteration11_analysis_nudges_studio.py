# Iteration 11: triage history, nudge calls (run-nudges), AI Studio drafts (generate/publish/discard)
import uuid
from datetime import timedelta, datetime, timezone
from pathlib import Path

import pytest
import requests
from pymongo import MongoClient


def _base():
    for line in Path("/app/frontend/.env").read_text().splitlines():
        if line.startswith("EXPO_BACKEND_URL=") or line.startswith("EXPO_PUBLIC_BACKEND_URL="):
            return line.split("=", 1)[1].strip().strip('"').rstrip("/")


def _env(key):
    for line in Path("/app/backend/.env").read_text().splitlines():
        if line.startswith(key + "="):
            return line.split("=", 1)[1].strip().strip('"')


BASE = _base()
ADMIN = {"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}
DB = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]
CREATED_USERS, CREATED_DRAFTS = [], []
CFG_KEYS = ("welcome_title", "welcome_text", "help_message", "quiz_guidance")


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


def _signup():
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_Iter11"}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED_USERS.append(d["user"]["user_id"])
    return d["session_token"], d["user"]["user_id"]


def _positive_triage(tok):
    r = requests.post(f"{BASE}/api/triage", headers=_h(tok), json={"familiar_faleceu": True}, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def _age_triages(uid, days=3):
    DB.triages.update_many({"user_id": uid}, {"$set": {"created_at": datetime.now(timezone.utc) - timedelta(days=days)}})


@pytest.fixture(scope="module")
def admin_tok():
    r = requests.post(f"{BASE}/api/auth/login", json=ADMIN, timeout=30)
    if r.status_code != 200:
        pytest.skip("admin login failed")
    return r.json()["session_token"]


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    cfg = DB.app_settings.find_one({"key": "config"}, {"_id": 0}) or {}
    orig = {k: cfg.get(k) for k in CFG_KEYS if k in cfg}
    yield
    if orig:
        DB.app_settings.update_one({"key": "config"}, {"$set": orig})
    for did in CREATED_DRAFTS:
        DB.ai_drafts.delete_one({"draft_id": did})
    for uid in CREATED_USERS:
        for c in ("triages", "adhesions", "user_sessions", "documents", "cases", "billings", "notifications", "legal_docs", "quizzes"):
            DB[c].delete_many({"user_id": uid})
        DB.billing_locks.delete_many({"_id": {"$regex": f"^{uid}:"}})
        DB.users.delete_one({"user_id": uid})


# Triage history
class TestTriageHistory:
    def test_history_own_with_benefit_name(self):
        tok, uid = _signup()
        assert requests.get(f"{BASE}/api/triage/history", headers=_h(tok), timeout=30).json() == []
        _positive_triage(tok)
        requests.post(f"{BASE}/api/triage", headers=_h(tok), json={"idade": 20}, timeout=30)
        rows = requests.get(f"{BASE}/api/triage/history", headers=_h(tok), timeout=30).json()
        assert len(rows) == 2
        assert all("_id" not in r and "ai_result" not in r for r in rows)
        pos = [r for r in rows if r["positive"]]
        assert len(pos) >= 1 and pos[0]["recommended_benefit"] == "pensao_morte" and pos[0]["benefit_name"]
        # isolation: another user sees nothing
        tok2, _ = _signup()
        assert requests.get(f"{BASE}/api/triage/history", headers=_h(tok2), timeout=30).json() == []

    def test_history_requires_auth(self):
        assert requests.get(f"{BASE}/api/triage/history", timeout=30).status_code == 401


# Nudges
class TestNudges:
    def test_non_admin_403(self):
        tok, _ = _signup()
        assert requests.post(f"{BASE}/api/admin/notifications/run-nudges", headers=_h(tok), timeout=30).status_code == 403

    def test_nudge_flow(self, admin_tok):
        tok, uid = _signup()
        _positive_triage(tok)
        # fresh triage (<2 days) -> no nudge
        assert requests.post(f"{BASE}/api/admin/notifications/run-nudges", headers=_h(admin_tok), timeout=60).json()["ok"] is True
        n = lambda: [x for x in requests.get(f"{BASE}/api/notifications", headers=_h(tok), timeout=30).json() if x.get("kind") == "nudge"]
        assert n() == []
        _age_triages(uid)
        requests.post(f"{BASE}/api/admin/notifications/run-nudges", headers=_h(admin_tok), timeout=60)
        assert len(n()) == 1
        # interval 4 days -> no second nudge immediately
        requests.post(f"{BASE}/api/admin/notifications/run-nudges", headers=_h(admin_tok), timeout=60)
        assert len(n()) == 1
        # simulate interval passed twice more -> max 3
        for expected in (2, 3, 3):
            DB.users.update_one({"user_id": uid}, {"$set": {"nudge_at": datetime.now(timezone.utc) - timedelta(days=5)}})
            requests.post(f"{BASE}/api/admin/notifications/run-nudges", headers=_h(admin_tok), timeout=60)
            assert len(n()) == expected
        assert DB.users.find_one({"user_id": uid})["nudge_count"] == 3

    def test_with_adhesion_no_nudge(self, admin_tok):
        tok, uid = _signup()
        _positive_triage(tok)
        r = requests.post(f"{BASE}/api/adhesion", headers=_h(tok), json={"with_lawyer": False, "accepted": True, "authorize_discount": True}, timeout=60)
        assert r.status_code == 200, r.text
        _age_triages(uid)
        requests.post(f"{BASE}/api/admin/notifications/run-nudges", headers=_h(admin_tok), timeout=60)
        notes = requests.get(f"{BASE}/api/notifications", headers=_h(tok), timeout=30).json()
        assert not [x for x in notes if x.get("kind") == "nudge"]

    def test_negative_triage_no_nudge(self, admin_tok):
        tok, uid = _signup()
        requests.post(f"{BASE}/api/triage", headers=_h(tok), json={"idade": 20}, timeout=30)
        _age_triages(uid)
        requests.post(f"{BASE}/api/admin/notifications/run-nudges", headers=_h(admin_tok), timeout=60)
        notes = requests.get(f"{BASE}/api/notifications", headers=_h(tok), timeout=30).json()
        assert not [x for x in notes if x.get("kind") == "nudge"]


# AI Studio
class TestAiStudio:
    def _gen(self, admin_tok, kind, instr):
        r = requests.post(f"{BASE}/api/admin/ai-studio/generate", headers=_h(admin_tok), json={"kind": kind, "instruction": instr}, timeout=120)
        assert r.status_code == 200, r.text
        d = r.json()
        CREATED_DRAFTS.append(d["draft_id"])
        assert d["status"] == "rascunho" and d["kind"] == kind and isinstance(d["output"], dict) and "_id" not in d
        return d

    def test_non_admin_403(self):
        tok, _ = _signup()
        assert requests.post(f"{BASE}/api/admin/ai-studio/generate", headers=_h(tok), json={"kind": "textos", "instruction": "TEST_x abc"}, timeout=30).status_code == 403
        assert requests.get(f"{BASE}/api/admin/ai-studio/drafts", headers=_h(tok), timeout=30).status_code == 403

    def test_invalid_kind_400(self, admin_tok):
        r = requests.post(f"{BASE}/api/admin/ai-studio/generate", headers=_h(admin_tok), json={"kind": "xyz", "instruction": "TEST_abc"}, timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "tipo_invalido"

    def test_textos_publish_updates_config(self, admin_tok):
        d = self._gen(admin_tok, "textos", "TEST_ deixe o texto de boas-vindas mais animado")
        assert d["output"].get("welcome_title")
        ids = [x["draft_id"] for x in requests.get(f"{BASE}/api/admin/ai-studio/drafts", headers=_h(admin_tok), timeout=30).json()]
        assert d["draft_id"] in ids
        r = requests.post(f"{BASE}/api/admin/ai-studio/drafts/{d['draft_id']}/publicar", headers=_h(admin_tok), timeout=30)
        assert r.status_code == 200 and r.json()["status"] == "publicado"
        cfg = requests.get(f"{BASE}/api/config", timeout=30).json()
        assert cfg["welcome_title"] == str(d["output"]["welcome_title"])[:300]
        r2 = requests.post(f"{BASE}/api/admin/ai-studio/drafts/{d['draft_id']}/publicar", headers=_h(admin_tok), timeout=30)
        assert r2.status_code == 409

    def test_perguntas_publish_private(self, admin_tok):
        d = self._gen(admin_tok, "perguntas", "TEST_ reforce perguntas sobre carência no auxílio-doença")
        assert d["output"].get("orientacoes")
        assert requests.post(f"{BASE}/api/admin/ai-studio/drafts/{d['draft_id']}/publicar", headers=_h(admin_tok), timeout=30).json()["status"] == "publicado"
        adm = requests.get(f"{BASE}/api/admin/config", headers=_h(admin_tok), timeout=30).json()
        assert str(d["output"]["orientacoes"])[:50] in adm["quiz_guidance"]
        assert "quiz_guidance" not in requests.get(f"{BASE}/api/config", timeout=30).json()

    def test_melhoria_approve_and_discard(self, admin_tok):
        d = self._gen(admin_tok, "melhoria", "TEST_ adicionar botão de compartilhar resultado no WhatsApp")
        assert d["output"].get("prompt") and d["output"].get("como_aplicar")
        assert requests.post(f"{BASE}/api/admin/ai-studio/drafts/{d['draft_id']}/publicar", headers=_h(admin_tok), timeout=30).json()["status"] == "aprovado"
        assert requests.post(f"{BASE}/api/admin/ai-studio/drafts/{d['draft_id']}/descartar", headers=_h(admin_tok), timeout=30).status_code == 409
        # discard a fresh draft: insert directly to avoid another LLM call
        did = f"drf_test{uuid.uuid4().hex[:6]}"
        DB.ai_drafts.insert_one({"draft_id": did, "kind": "textos", "instruction": "TEST_", "output": {"welcome_title": "x"}, "status": "rascunho", "by": "test", "created_at": datetime.now(timezone.utc)})
        CREATED_DRAFTS.append(did)
        r = requests.post(f"{BASE}/api/admin/ai-studio/drafts/{did}/descartar", headers=_h(admin_tok), timeout=30)
        assert r.status_code == 200 and r.json()["status"] == "descartado"
        assert requests.post(f"{BASE}/api/admin/ai-studio/drafts/{did}/foo", headers=_h(admin_tok), timeout=30).status_code == 400
        assert requests.post(f"{BASE}/api/admin/ai-studio/drafts/drf_nope/publicar", headers=_h(admin_tok), timeout=30).status_code == 404
