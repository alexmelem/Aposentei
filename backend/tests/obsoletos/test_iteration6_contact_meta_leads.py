# Iteration 6: contact data (profile/CEP), source tracking, Meta (Facebook login/webhook), admin leads/marketing
import os
import uuid
import pytest
import requests


def _base():
    url = os.environ.get("EXPO_PUBLIC_BACKEND_URL") or os.environ.get("EXPO_BACKEND_URL")
    if not url:
        with open("/app/frontend/.env") as f:
            for line in f:
                if line.startswith("EXPO_PUBLIC_BACKEND_URL="):
                    url = line.split("=", 1)[1].strip().strip('"')
    return url.rstrip("/")


BASE_URL = _base()
API = f"{BASE_URL}/api"
ADMIN = {"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}
CLIENT = {"email": "teste@inssfacil.com", "password": "teste123"}


def _login(creds):
    r = requests.post(f"{API}/auth/login", json=creds, timeout=20)
    if r.status_code != 200:
        pytest.skip(f"login failed {creds['email']}: {r.status_code}")
    return r.json()


def H(tok):
    return {"Authorization": f"Bearer {tok}"}


@pytest.fixture(scope="module")
def admin_token():
    return _login(ADMIN)["session_token"]


@pytest.fixture(scope="module")
def client_login():
    return _login(CLIENT)


@pytest.fixture(scope="module")
def new_user():
    email = f"test_iter6_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_Iter6 User", "source": "Instagram"}, timeout=20)
    assert r.status_code == 200, r.text
    return {"email": email, **r.json()}


# --- Signup with source
class TestSignupSource:
    def test_signup_source_and_contact_flag(self, new_user):
        u = new_user["user"]
        assert u["source"] == "instagram"
        assert u["contact_complete"] is False
        assert "session_token" in new_user

    def test_me_contact_complete_false(self, new_user):
        r = requests.get(f"{API}/auth/me", headers=H(new_user["session_token"]), timeout=20)
        assert r.status_code == 200
        assert r.json()["contact_complete"] is False
        assert r.json()["source"] == "instagram"


# --- CEP lookup (ViaCEP)
class TestCep:
    def test_cep_valid(self, new_user):
        r = requests.get(f"{API}/cep/01310100", headers=H(new_user["session_token"]), timeout=20)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["logradouro"] == "Avenida Paulista"
        assert d["uf"] == "SP" and d["cidade"] == "São Paulo"

    def test_cep_invalid_400(self, new_user):
        r = requests.get(f"{API}/cep/123", headers=H(new_user["session_token"]), timeout=20)
        assert r.status_code == 400

    def test_cep_not_found_404(self, new_user):
        r = requests.get(f"{API}/cep/99999999", headers=H(new_user["session_token"]), timeout=20)
        assert r.status_code == 404

    def test_cep_requires_auth(self):
        r = requests.get(f"{API}/cep/01310100", timeout=20)
        assert r.status_code == 401


# --- Profile contact
class TestProfileContact:
    def test_invalid_whatsapp(self, new_user):
        r = requests.put(f"{API}/profile", json={"whatsapp": "123"}, headers=H(new_user["session_token"]), timeout=20)
        assert r.status_code == 400 and r.json()["detail"] == "whatsapp_invalido"

    def test_invalid_cep(self, new_user):
        r = requests.put(f"{API}/profile", json={"cep": "1234"}, headers=H(new_user["session_token"]), timeout=20)
        assert r.status_code == 400 and r.json()["detail"] == "cep_invalido"

    def test_complete_contact(self, new_user):
        body = {"whatsapp": "(11) 98765-4321", "cep": "01310-100", "logradouro": "Avenida Paulista", "numero": "1000",
                "bairro": "Bela Vista", "cidade": "São Paulo", "uf": "sp", "best_time": "Manhã (8h às 12h)"}
        r = requests.put(f"{API}/profile", json=body, headers=H(new_user["session_token"]), timeout=20)
        assert r.status_code == 200, r.text
        u = r.json()
        assert u["contact_complete"] is True
        assert u["whatsapp"] == "11987654321" and u["cep"] == "01310100" and u["uf"] == "SP"
        assert u["endereco"] == "Avenida Paulista, 1000, Bela Vista, São Paulo/SP, CEP 01310-100"

    def test_me_and_login_contact_true(self, new_user):
        r = requests.get(f"{API}/auth/me", headers=H(new_user["session_token"]), timeout=20)
        assert r.json()["contact_complete"] is True
        lr = requests.post(f"{API}/auth/login", json={"email": new_user["email"], "password": "teste123"}, timeout=20)
        assert lr.status_code == 200 and lr.json()["user"]["contact_complete"] is True

    def test_existing_client_login_has_flag(self, client_login):
        assert "contact_complete" in client_login["user"]


# --- Meta / Facebook
class TestMeta:
    def test_providers(self):
        r = requests.get(f"{API}/auth/providers", timeout=20)
        assert r.status_code == 200 and r.json() == {"facebook": False}

    def test_fb_start_503(self):
        r = requests.get(f"{API}/auth/facebook/start", params={"return_to": f"{BASE_URL}/"}, allow_redirects=False, timeout=20)
        assert r.status_code == 503

    def test_fb_exchange_invalid(self):
        r = requests.post(f"{API}/auth/facebook/exchange", json={"ticket": "nope"}, timeout=20)
        assert r.status_code == 401

    def test_webhook_verify(self, admin_token):
        m = requests.get(f"{API}/admin/marketing", headers=H(admin_token), timeout=20).json()
        ok = requests.get(f"{API}/webhooks/meta", params={"hub.mode": "subscribe", "hub.verify_token": m["verify_token"], "hub.challenge": "12345"}, timeout=20)
        assert ok.status_code == 200 and ok.text == "12345"
        bad = requests.get(f"{API}/webhooks/meta", params={"hub.mode": "subscribe", "hub.verify_token": "wrong", "hub.challenge": "1"}, timeout=20)
        assert bad.status_code == 403

    def test_webhook_post_no_sig(self):
        r = requests.post(f"{API}/webhooks/meta", json={"object": "page", "entry": []}, timeout=20)
        assert r.status_code == 403


# --- Admin marketing / leads / clients
class TestAdmin:
    def test_marketing(self, admin_token):
        r = requests.get(f"{API}/admin/marketing", headers=H(admin_token), timeout=20)
        assert r.status_code == 200
        d = r.json()
        srcs = [l["source"] for l in d["links"]]
        assert {"instagram", "facebook", "whatsapp", "anuncio"} <= set(srcs)
        assert all("?origem=" in l["url"] and l["url"].startswith("https://") for l in d["links"])
        assert d["facebook_login"] is False and d["lead_ads"] is False
        assert d["webhook_url"].endswith("/api/webhooks/meta")

    def test_leads(self, admin_token, new_user):
        r = requests.get(f"{API}/admin/leads", headers=H(admin_token), timeout=20)
        assert r.status_code == 200
        d = r.json()
        assert isinstance(d["leads"], list)
        assert set(d["statuses"]) == {"novo", "contatado", "virou_cliente", "descartado"}
        assert d["clients_by_source"].get("instagram", 0) >= 1

    def test_lead_put_404(self, admin_token):
        r = requests.put(f"{API}/admin/leads/lead_doesnotexist", json={"status": "contatado"}, headers=H(admin_token), timeout=20)
        assert r.status_code == 404

    def test_lead_put_bad_status(self, admin_token):
        r = requests.put(f"{API}/admin/leads/lead_x", json={"status": "zzz"}, headers=H(admin_token), timeout=20)
        assert r.status_code == 400

    def test_non_admin_403(self, client_login):
        t = client_login["session_token"]
        for p in ("/admin/leads", "/admin/marketing"):
            assert requests.get(f"{API}{p}", headers=H(t), timeout=20).status_code == 403

    def test_clients_include_source_whatsapp(self, admin_token, new_user):
        r = requests.get(f"{API}/admin/clients", headers=H(admin_token), timeout=30)
        assert r.status_code == 200
        row = next((c for c in r.json() if c["email"] == new_user["email"]), None)
        assert row is not None
        assert row["source"] == "instagram" and row["whatsapp"] == "11987654321"
