# Iteration 9: post-analysis path choice (app|sozinho) + process_video_url config
import os
import uuid
import pytest
import requests
from pathlib import Path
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
CREATED_USERS = []


def _h(tok):
    return {"Authorization": f"Bearer {tok}"}


def _signup():
    email = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_Path"}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED_USERS.append(d["user"]["user_id"])
    return d["session_token"], d["user"]["user_id"]


@pytest.fixture(scope="module")
def admin_tok():
    r = requests.post(f"{BASE}/api/auth/login", json=ADMIN, timeout=30)
    if r.status_code != 200:
        pytest.skip("admin login failed")
    return r.json()["session_token"]


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    db = MongoClient(_env("MONGO_URL"))[_env("DB_NAME")]
    for uid in CREATED_USERS:
        for c in ("triages", "adhesions", "user_sessions", "documents"):
            db[c].delete_many({"user_id": uid})
        db.users.delete_one({"user_id": uid})


# --- path choice
class TestPathChoice:
    def test_no_token_401(self):
        r = requests.post(f"{BASE}/api/path-choice", json={"path": "app"}, timeout=30)
        assert r.status_code == 401

    def test_invalid_400(self):
        tok, _ = _signup()
        r = requests.post(f"{BASE}/api/path-choice", headers=_h(tok), json={"path": "xyz"}, timeout=30)
        assert r.status_code == 400
        assert r.json().get("detail") == "opcao_invalida"

    def test_missing_body_422(self):
        tok, _ = _signup()
        r = requests.post(f"{BASE}/api/path-choice", headers=_h(tok), json={}, timeout=30)
        assert r.status_code == 422

    def test_app_choice_in_admin_summary(self, admin_tok):
        tok, uid = _signup()
        r = requests.post(f"{BASE}/api/path-choice", headers=_h(tok), json={"path": "app"}, timeout=30)
        assert r.status_code == 200 and r.json() == {"ok": True, "path": "app"}
        d = requests.get(f"{BASE}/api/admin/clients/{uid}", headers=_h(admin_tok), timeout=30).json()
        assert "Escolha após a análise: continuar com a ajuda do app" in d["summary"]
        assert d["user"]["path_choice"] == "app"

    def test_sozinho_then_switch(self, admin_tok):
        tok, uid = _signup()
        r = requests.post(f"{BASE}/api/path-choice", headers=_h(tok), json={"path": "sozinho"}, timeout=30)
        assert r.status_code == 200 and r.json()["path"] == "sozinho"
        d = requests.get(f"{BASE}/api/admin/clients/{uid}", headers=_h(admin_tok), timeout=30).json()
        assert "Escolha após a análise: continuar sozinho no Meu INSS" in d["summary"]
        requests.post(f"{BASE}/api/path-choice", headers=_h(tok), json={"path": "app"}, timeout=30)
        d = requests.get(f"{BASE}/api/admin/clients/{uid}", headers=_h(admin_tok), timeout=30).json()
        assert "continuar com a ajuda do app" in d["summary"]

    def test_no_choice_no_line(self, admin_tok):
        _, uid = _signup()
        d = requests.get(f"{BASE}/api/admin/clients/{uid}", headers=_h(admin_tok), timeout=30).json()
        assert "Escolha após a análise" not in d["summary"]


# --- process video config
class TestVideoConfig:
    def test_public_config_has_video(self):
        d = requests.get(f"{BASE}/api/config", timeout=30).json()
        assert "process_video_url" in d
        assert d["process_video_url"] == ""

    def test_admin_put_video_and_reset(self, admin_tok):
        url = "https://youtu.be/dQw4w9WgXcQ"
        r = requests.put(f"{BASE}/api/admin/config", headers=_h(admin_tok), json={"process_video_url": url}, timeout=30)
        try:
            assert r.status_code == 200 and r.json()["process_video_url"] == url
            assert requests.get(f"{BASE}/api/config", timeout=30).json()["process_video_url"] == url
        finally:
            r2 = requests.put(f"{BASE}/api/admin/config", headers=_h(admin_tok), json={"process_video_url": ""}, timeout=30)
            assert r2.status_code == 200 and r2.json()["process_video_url"] == ""

    def test_put_config_requires_admin(self):
        tok, _ = _signup()
        r = requests.put(f"{BASE}/api/admin/config", headers=_h(tok), json={"process_video_url": "x"}, timeout=30)
        assert r.status_code in (401, 403)
