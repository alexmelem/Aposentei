# Iteration 97: SaaS/marketplace texts, checklist without 'plano', Claude AI (no Gemini), admin Gemini own-key, fallback
import os
import io
import re
import time
import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"

CLIENT = ("teste@inssfacil.com", "teste123")
ADMIN = ("equipe@inssfacil.com", "EquipeINSS2026")
LAWYER = ("advogado@aposentei.com", "Advogado2026")


def _login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {email}: {r.status_code} {r.text[:120]}")
    d = r.json()
    tok = d.get("token") or d.get("access_token") or d.get("session_token")
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {tok}"})
    return s


@pytest.fixture(scope="module")
def client():
    return _login(*CLIENT)


@pytest.fixture(scope="module")
def admin():
    return _login(*ADMIN)


def _png_doc():
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (900, 560), "white")
    d = ImageDraw.Draw(img)
    lines = ["REPUBLICA FEDERATIVA DO BRASIL", "CARTEIRA DE IDENTIDADE", "NOME: TEST MARIA DA SILVA",
             "RG: 12.345.678-9   CPF: 529.982.247-25", "DATA DE NASCIMENTO: 10/05/1962", "FILIACAO: JOSE DA SILVA / ANA DA SILVA"]
    for i, t in enumerate(lines):
        d.text((40, 40 + i * 70), t, fill="black")
    b = io.BytesIO()
    img.save(b, "PNG")
    return b.getvalue()


# --- Checklist without 'plano' step when plans_closed
class TestChecklist:
    def test_checklist_no_plano(self, client):
        cfg = requests.get(f"{API}/config", timeout=20).json()
        r = client.get(f"{API}/checklist", timeout=30)
        assert r.status_code == 200, r.text
        keys = [i["key"] for i in r.json()["items"]]
        print("plans_closed", cfg.get("plans_closed"), "keys", keys, "ready", r.json().get("ready"))
        if cfg.get("plans_closed"):
            assert "plano" not in keys
            if not r.json().get("diy"):
                assert "documentos" in keys and "assinar" in keys

    def test_config_help_message(self):
        cfg = requests.get(f"{API}/config", timeout=20).json()
        hm = cfg.get("help_message") or ""
        print("help_message:", hm)
        assert "nossa equipe" not in hm.lower()
        assert "cadastrado" in hm.lower()


# --- MedChat juridico 403 sem_plano_juridico for client without lawyer
class TestJuridico:
    def test_legal_chat_403(self, client):
        r = client.get(f"{API}/legal-chat/me", timeout=20)
        print("legal-chat/me", r.status_code, r.text[:150])
        assert r.status_code in (200, 403)
        if r.status_code == 403:
            assert r.json()["detail"] == "sem_plano_juridico"


# --- AI: upload + analyze via Claude; support chat
class TestAI:
    def test_upload_analyze(self, client):
        files = {"file": ("TEST_rg.png", _png_doc(), "image/png")}
        r = client.post(f"{API}/upload", files=files, data={"kind": "rg"}, timeout=60)
        assert r.status_code == 200, r.text
        doc_id = r.json()["doc_id"]
        try:
            a = client.post(f"{API}/documents/{doc_id}/analyze", timeout=120)
            print("analyze", a.status_code, str(a.json().get("analysis"))[:300], a.json().get("detected_type"))
            assert a.status_code == 200
            assert a.json().get("analysis")
        finally:
            from pymongo import MongoClient
            load_dotenv("/app/backend/.env")
            m = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
            print("delete doc", m.documents.delete_one({"doc_id": doc_id}).deleted_count)

    def test_support_chat(self, client):
        r = client.post(f"{API}/support/chat", json={"text": "TEST_ Olá, como envio meus documentos?"}, timeout=90)
        print("support", r.status_code, r.text[:300])
        assert r.status_code == 200
        j = r.json()
        assert j.get("reply") is None or j["reply"].get("text")


# --- Admin Gemini own key
class TestGeminiKey:
    def test_get(self, admin):
        r = admin.get(f"{API}/admin/ai/gemini-key", timeout=20)
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["configured"] is False
        assert j["platform_model"] == "Claude Sonnet 5.5"

    def test_put_invalid(self, admin):
        r = admin.put(f"{API}/admin/ai/gemini-key", json={"api_key": "AIzaSyINVALID_TEST_KEY_0000000000000"}, timeout=60)
        print("put invalid", r.status_code, r.text[:200])
        assert r.status_code == 400
        assert "chave_invalida" in r.json().get("detail", "")
        g = admin.get(f"{API}/admin/ai/gemini-key", timeout=20).json()
        assert g["configured"] is False and not g.get("hint")

    def test_put_short(self, admin):
        r = admin.put(f"{API}/admin/ai/gemini-key", json={"api_key": "short"}, timeout=20)
        assert r.status_code == 422

    def test_client_forbidden(self, client):
        assert client.get(f"{API}/admin/ai/gemini-key", timeout=20).status_code == 403
        assert client.put(f"{API}/admin/ai/gemini-key", json={"api_key": "x" * 30}, timeout=20).status_code == 403
        assert client.delete(f"{API}/admin/ai/gemini-key", timeout=20).status_code == 403

    def test_delete(self, admin):
        r = admin.delete(f"{API}/admin/ai/gemini-key", timeout=20)
        assert r.status_code == 200 and r.json()["ok"] is True


# --- Public site pages
class TestSite:
    def test_privacidade(self):
        r = requests.get(f"{API}/privacidade", timeout=20)
        assert r.status_code == 200
        t = r.text
        for m in re.finditer(r"[Gg]emini", t):
            print("ctx:", t[max(0, m.start() - 80): m.start() + 80].replace("\n", " "))
        assert "somente se a equipe" in t

    def test_sitemap(self):
        r = requests.get(f"{API}/sitemap.xml", timeout=20)
        assert r.status_code == 200
        assert "<urlset" in r.text and "<loc>" in r.text
        print("sitemap locs:", re.findall(r"<loc>(.*?)</loc>", r.text))

    def test_conheca(self):
        r = requests.get(f"{API}/conheca", timeout=20)
        assert r.status_code == 200
        low = r.text.lower()
        for bad in ["só paga se o benefício sair", "planos", "parceiro"]:
            if bad in low:
                print("WARN conheca contains:", bad)
