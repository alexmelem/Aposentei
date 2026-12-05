# INSS Fácil backend regression tests (auth, triage, AI, voice, docs, lawyers, appointments, adhesion, chat)
import os
import uuid
import io
import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
EMAIL = "teste@inssfacil.com"
PWD = "teste123"


@pytest.fixture(scope="session")
def token():
    r = requests.post(f"{API}/auth/login", json={"email": EMAIL, "password": PWD}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {r.status_code} {r.text}")
    return r.json()["session_token"]


@pytest.fixture(scope="session")
def h(token):
    return {"Authorization": f"Bearer {token}"}


# ---- Auth
class TestAuth:
    def test_login_and_me(self, h):
        r = requests.get(f"{API}/auth/me", headers=h, timeout=30)
        assert r.status_code == 200
        assert r.json()["email"] == EMAIL

    def test_login_wrong_password(self):
        r = requests.post(f"{API}/auth/login", json={"email": EMAIL, "password": "errada"}, timeout=30)
        assert r.status_code == 401

    def test_me_no_token(self):
        assert requests.get(f"{API}/auth/me", timeout=30).status_code == 401

    def test_signup_dup_and_logout(self):
        email = f"test_{uuid.uuid4().hex[:8]}@example.com"
        r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "abc123", "name": "TEST_User"}, timeout=30)
        assert r.status_code == 200, r.text
        tok = r.json()["session_token"]
        assert r.json()["user"]["email"] == email
        r2 = requests.post(f"{API}/auth/signup", json={"email": email, "password": "abc123", "name": "TEST_User"}, timeout=30)
        assert r2.status_code in (400, 409)
        hh = {"Authorization": f"Bearer {tok}"}
        assert requests.post(f"{API}/auth/logout", headers=hh, timeout=30).status_code == 200
        # token should be invalid after logout
        me = requests.get(f"{API}/auth/me", headers=hh, timeout=30)
        print("me after logout:", me.status_code)
        assert me.status_code == 401, "JWT token still valid after logout"


# ---- Triage
class TestTriage:
    def test_pensao_morte(self, h):
        r = requests.post(f"{API}/triage", json={"familiar_faleceu": True, "idade": 50}, headers=h, timeout=30)
        assert r.status_code == 200
        assert r.json()["recommended_benefit"] == "pensao_morte"

    def test_aposentadoria_idade_and_latest(self, h):
        r = requests.post(f"{API}/triage", json={"idade": 66, "sexo": "M", "trabalhou_com_carteira": True, "anos_contribuicao": 20}, headers=h, timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["recommended_benefit"] == "aposentadoria_idade"
        assert d["benefit_name"] == "Aposentadoria por Idade"
        lt = requests.get(f"{API}/triage/latest", headers=h, timeout=30).json()
        assert lt["triage_id"] == d["triage_id"]

    def test_triage_analysis_sse(self, h):
        r = requests.post(f"{API}/ai/triage-analysis", headers=h, stream=True, timeout=120)
        assert r.status_code == 200
        body = ""
        for line in r.iter_lines(decode_unicode=True):
            if line:
                body += line + "\n"
            if "[DONE]" in (line or ""):
                break
        assert "[Erro" not in body, body[:500]
        assert len(body) > 200


# ---- Voice
class TestVoice:
    def test_analyze(self, h):
        r = requests.post(f"{API}/voice/analyze", json={"text": "Meu marido morreu mês passado e eu dependia dele"}, headers=h, timeout=120)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["benefit_key"] == "pensao_morte"
        assert isinstance(d["documentos_necessarios"], list) and len(d["documentos_necessarios"]) > 0

    def test_tts_and_transcribe(self, token):
        r = requests.get(f"{API}/voice/tts", params={"text": "Olá, eu quero me aposentar por idade.", "token": token}, timeout=120)
        assert r.status_code == 200
        assert r.headers["content-type"].startswith("audio/mpeg")
        assert len(r.content) > 2000
        hh = {"Authorization": f"Bearer {token}"}
        t = requests.post(f"{API}/voice/transcribe", files={"audio": ("rec.mp3", r.content, "audio/mpeg")}, headers=hh, timeout=120)
        assert t.status_code == 200, t.text
        assert "aposent" in t.json()["text"].lower()

    def test_transcribe_too_short(self, h):
        t = requests.post(f"{API}/voice/transcribe", files={"audio": ("rec.m4a", b"x" * 100, "audio/m4a")}, headers=h, timeout=30)
        assert t.status_code == 400


# ---- Documents
class TestDocuments:
    def test_upload_list_file_analyze(self, h):
        from PIL import Image, ImageDraw
        img = Image.new("RGB", (400, 200), "white")
        ImageDraw.Draw(img).text((10, 80), "LAUDO MEDICO - CID M54 - Paciente TEST", fill="black")
        buf = io.BytesIO(); img.save(buf, format="PNG")
        r = requests.post(f"{API}/upload", files={"file": ("TEST_laudo.png", buf.getvalue(), "image/png")}, data={"kind": "laudo"}, headers=h, timeout=120)
        assert r.status_code == 200, r.text
        doc = r.json()
        assert doc["kind"] == "laudo"
        ids = [d["doc_id"] for d in requests.get(f"{API}/documents", headers=h, timeout=30).json()]
        assert doc["doc_id"] in ids
        f = requests.get(f"{API}/files/{doc['doc_id']}", headers=h, timeout=60)
        assert f.status_code == 200 and len(f.content) == doc["size"]
        # owner check with another user
        other = requests.post(f"{API}/auth/signup", json={"email": f"test_{uuid.uuid4().hex[:8]}@example.com", "password": "abc123", "name": "TEST_Other"}, timeout=30).json()
        oh = {"Authorization": f"Bearer {other['session_token']}"}
        assert requests.get(f"{API}/files/{doc['doc_id']}", headers=oh, timeout=30).status_code == 404
        a = requests.post(f"{API}/documents/{doc['doc_id']}/analyze", headers=h, timeout=120)
        assert a.status_code == 200, a.text
        assert a.json()["analysis"]
        print("detected:", a.json()["detected_type"])


# ---- Lawyers/appointments/adhesion/chat
@pytest.mark.skip(reason="superado: o marketplace (diretório, consulta, adesão, chat) foi desligado em 03/12/2026 e responde 410")
class TestMarketplace:
    def test_lawyers(self, h):
        rows = requests.get(f"{API}/lawyers", headers=h, timeout=30).json()
        assert len(rows) >= 4
        r = requests.get(f"{API}/lawyers/lw_ana_silva", headers=h, timeout=30)
        assert r.json()["name"] == "Dra. Ana Silva"
        assert requests.get(f"{API}/lawyers/nope", headers=h, timeout=30).status_code == 404

    def test_appointment(self, h):
        r = requests.post(f"{API}/appointments", json={"lawyer_id": "lw_ana_silva", "scheduled_at": "2026-02-10T14:00:00Z", "topic": "TEST_consulta"}, headers=h, timeout=30)
        assert r.status_code == 200
        d = r.json()
        assert d["meet_link"].startswith("https://meet.google.com/")
        ids = [x["appointment_id"] for x in requests.get(f"{API}/appointments", headers=h, timeout=30).json()]
        assert d["appointment_id"] in ids
        assert requests.post(f"{API}/appointments", json={"lawyer_id": "nope", "scheduled_at": "2026-02-10T14:00:00Z", "topic": "x"}, headers=h, timeout=30).status_code == 404

    def test_adhesion(self, h):
        assert requests.post(f"{API}/adhesion", json={"with_lawyer": False, "accepted": False}, headers=h, timeout=30).status_code == 400
        r = requests.post(f"{API}/adhesion", json={"with_lawyer": False, "accepted": True}, headers=h, timeout=30).json()
        assert r["percentage"] == 15 and r["installments"] == 12
        r = requests.post(f"{API}/adhesion", json={"with_lawyer": True, "accepted": True}, headers=h, timeout=30).json()
        assert r["percentage"] == 30
        g = requests.get(f"{API}/adhesion", headers=h, timeout=30).json()
        assert g["adhesion_id"] == r["adhesion_id"]

    def test_chat(self, h):
        r = requests.post(f"{API}/chat", json={"lawyer_id": "lw_carlos_mendes", "text": "TEST_olá"}, headers=h, timeout=30)
        assert r.status_code == 200 and r.json()["sender"] == "user"
        msgs = requests.get(f"{API}/chat/lw_carlos_mendes", headers=h, timeout=30).json()
        assert any(m["text"] == "TEST_olá" for m in msgs)
        assert msgs[-1]["sender"] == "lawyer"
        threads = requests.get(f"{API}/chat", headers=h, timeout=30).json()
        assert any(t["lawyer_id"] == "lw_carlos_mendes" for t in threads)
