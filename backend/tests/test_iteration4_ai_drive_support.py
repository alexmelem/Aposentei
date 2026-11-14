# INSS Fácil iteration 4: AI test (Claude+GPT), quiz/voice AI, private config keys, drive folder parsing, google status, drive test, support chat (IA de atendimento), owner admin login
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
T = 120


def _login(email, pwd):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pwd}, timeout=T)
    if r.status_code != 200:
        pytest.skip(f"login failed {email} {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def ah():
    return _login("equipe@inssfacil.com", "EquipeINSS2026")


@pytest.fixture(scope="module")
def uh():
    return _login("teste@inssfacil.com", "teste123")


@pytest.fixture(scope="module")
def newuser():
    email = f"test_it4_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_ It4 User"}, timeout=T)
    assert r.status_code == 200, r.text
    d = r.json()
    return {"h": {"Authorization": f"Bearer {d['session_token']}"}, "id": d["user"]["user_id"]}


# --- Owner admin login
class TestOwnerAdmin:
    def test_owner_admin_login(self):
        r = requests.post(f"{API}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"}, timeout=T)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["user"]["role"] == "admin"
        assert d["session_token"]
        me = requests.get(f"{API}/admin/config", headers={"Authorization": f"Bearer {d['session_token']}"}, timeout=T)
        assert me.status_code == 200


# --- AI providers
class TestAI:
    def test_admin_ai_test_both_ok(self, ah):
        r = requests.post(f"{API}/admin/ai/test", headers=ah, timeout=T)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d.get("anthropic") == "ok", d
        assert d.get("openai") == "ok", d

    def test_admin_ai_test_non_admin_403(self, uh):
        r = requests.post(f"{API}/admin/ai/test", headers=uh, timeout=T)
        assert r.status_code == 403

    def test_quiz_start_and_answer(self, newuser):
        r = requests.post(f"{API}/ai/quiz/start", headers=newuser["h"], timeout=T)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["quiz_id"].startswith("qz_")
        assert d["step"].get("tipo")
        r2 = requests.post(f"{API}/ai/quiz/{d['quiz_id']}/answer", headers=newuser["h"], json={"answer": "sim"}, timeout=T)
        assert r2.status_code == 200, r2.text
        d2 = r2.json()
        assert d2["count"] == 1
        assert d2["step"].get("tipo")

    def test_voice_analyze_text(self, newuser):
        r = requests.post(f"{API}/voice/analyze", headers=newuser["h"], json={"text": "Sofri um acidente no trabalho e quebrei a perna, não consigo trabalhar há 3 meses"}, timeout=T)
        assert r.status_code == 200, r.text
        d = r.json()
        assert "benefit_key" in d and d["benefit_key"]
        assert d["transcricao"].startswith("Sofri")


# --- Config privacy & drive folder parsing
class TestConfig:
    def test_public_config_hides_private(self):
        r = requests.get(f"{API}/config", timeout=T)
        assert r.status_code == 200
        d = r.json()
        for k in ("webhook_secret", "crm_webhook_url", "attendant_webhook_url", "notify_email", "drive_folder_id"):
            assert k not in d, k
        assert "fee_self_pct" in d

    def test_drive_folder_link_parsed(self, ah):
        orig = requests.get(f"{API}/admin/config", headers=ah, timeout=T).json().get("drive_folder_id", "")
        try:
            r = requests.put(f"{API}/admin/config", headers=ah, json={"drive_folder_id": "https://drive.google.com/drive/folders/ABC_123-x?usp=sharing"}, timeout=T)
            assert r.status_code == 200, r.text
            assert r.json()["drive_folder_id"] == "ABC_123-x"
            g = requests.get(f"{API}/admin/config", headers=ah, timeout=T).json()
            assert g["drive_folder_id"] == "ABC_123-x"
            r2 = requests.put(f"{API}/admin/config", headers=ah, json={"drive_folder_id": " XYZ 9!"}, timeout=T)
            assert r2.json()["drive_folder_id"] == "XYZ9"
            assert "drive_folder_id" not in requests.get(f"{API}/config", timeout=T).json()
        finally:
            requests.put(f"{API}/admin/config", headers=ah, json={"drive_folder_id": orig}, timeout=T)


# --- Google / Drive
class TestDrive:
    def test_google_status_fields(self, ah):
        r = requests.get(f"{API}/admin/google/status", headers=ah, timeout=T)
        assert r.status_code == 200, r.text
        d = r.json()
        for k in ("drive_mode", "service_account_email", "drive_error"):
            assert k in d, k
        assert d["drive_mode"] is None

    def test_drive_test_not_configured(self, ah):
        r = requests.post(f"{API}/admin/drive/test", headers=ah, timeout=T)
        assert r.status_code == 400
        assert r.json()["detail"] == "drive_nao_configurado"

    def test_drive_test_non_admin(self, uh):
        r = requests.post(f"{API}/admin/drive/test", headers=uh, timeout=T)
        assert r.status_code == 403


# --- Support chat (IA de atendimento)
class TestSupport:
    def test_support_no_token_401(self):
        assert requests.get(f"{API}/support/chat", timeout=T).status_code == 401
        assert requests.post(f"{API}/support/chat", json={"text": "oi"}, timeout=T).status_code == 401

    def test_support_empty_text_422(self, newuser):
        r = requests.post(f"{API}/support/chat", headers=newuser["h"], json={"text": ""}, timeout=T)
        assert r.status_code == 422

    def test_support_chat_and_history(self, newuser, ah):
        h0 = requests.get(f"{API}/support/chat", headers=newuser["h"], timeout=T)
        assert h0.status_code == 200 and h0.json() == []
        r = requests.post(f"{API}/support/chat", headers=newuser["h"], json={"text": "Quais documentos preciso para o auxílio-doença?"}, timeout=T)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["user"]["sender"] == "user" and d["user"]["text"].startswith("Quais")
        assert d["reply"]["sender"] == "ai" and len(d["reply"]["text"]) > 5
        assert isinstance(d["reply"]["handoff"], bool)
        assert "[ADVOGADO]" not in d["reply"]["text"]
        assert "user_id" not in d["user"] and "user_id" not in d["reply"]
        h = requests.get(f"{API}/support/chat", headers=newuser["h"], timeout=T).json()
        assert [m["sender"] for m in h] == ["user", "ai"]
        assert "_id" not in h[0]
        a = requests.get(f"{API}/admin/clients/{newuser['id']}/support", headers=ah, timeout=T)
        assert a.status_code == 200
        assert len(a.json()) == 2

    def test_support_handoff(self, newuser):
        r = requests.post(f"{API}/support/chat", headers=newuser["h"], json={"text": "O INSS negou meu pedido e quero entrar com recurso. Quero falar com um advogado agora."}, timeout=T)
        assert r.status_code == 200, r.text
        assert r.json()["reply"]["handoff"] is True, r.json()

    def test_admin_support_non_admin_403(self, uh, newuser):
        r = requests.get(f"{API}/admin/clients/{newuser['id']}/support", headers=uh, timeout=T)
        assert r.status_code == 403
