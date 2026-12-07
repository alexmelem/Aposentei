# Iteration 64: phone at signup, PUT /auth/me/phone, personal-docs gate (legal docs / declarations), guia support, admin cfg.
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
CREATED = []  # (user_id)


def _login(email, pw):
    r = requests.post(f"{API}/auth/login", json={"email": email, "password": pw}, timeout=30)
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["session_token"]}, r.json()["user"]


@pytest.fixture(scope="module")
def admin_h():
    return _login("equipe@inssfacil.com", "EquipeINSS2026")[0]


@pytest.fixture(scope="module")
def client_h():
    return _login("teste@inssfacil.com", "teste123")


@pytest.fixture(scope="module")
def new_user(admin_h):
    email = f"TEST_it64_{uuid.uuid4().hex[:6]}@exemplo.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "teste123", "name": "TEST Iter64", "phone": "(91) 98806-5060"}, timeout=30)
    assert r.status_code == 200, r.text
    data = r.json()
    CREATED.append(data["user"]["user_id"])
    yield {"h": {"Authorization": "Bearer " + data["session_token"]}, "user": data["user"], "email": email}
    for uid in CREATED:
        d = requests.delete(f"{API}/admin/clients/{uid}", headers=admin_h, timeout=30)
        print("cleanup", uid, d.status_code)


# --- Signup phone validation
class TestSignupPhone:
    def test_signup_without_phone_422(self):
        r = requests.post(f"{API}/auth/signup", json={"email": f"TEST_np_{uuid.uuid4().hex[:6]}@exemplo.com", "password": "teste123", "name": "TEST NoPhone"})
        assert r.status_code == 422

    @pytest.mark.parametrize("bad", ["123", "", "(00) 98806-5060", "abcdefghijk", "919880650601234"])
    def test_signup_invalid_phone_400(self, bad):
        r = requests.post(f"{API}/auth/signup", json={"email": f"TEST_bp_{uuid.uuid4().hex[:6]}@exemplo.com", "password": "teste123", "name": "TEST Bad", "phone": bad})
        assert r.status_code == 400, r.text
        assert r.json()["detail"] == "telefone_invalido"

    def test_signup_valid_phone_normalized(self, new_user):
        assert new_user["user"]["phone"] == "91988065060"

    def test_me_has_phone(self, new_user):
        r = requests.get(f"{API}/auth/me", headers=new_user["h"])
        assert r.status_code == 200
        assert r.json()["phone"] == "91988065060"


# --- PUT /auth/me/phone
class TestSetPhone:
    def test_invalid_phone(self, new_user):
        r = requests.put(f"{API}/auth/me/phone", headers=new_user["h"], json={"phone": "12"})
        assert r.status_code == 400 and r.json()["detail"] == "telefone_invalido"

    def test_valid_phone_with_55(self, new_user):
        r = requests.put(f"{API}/auth/me/phone", headers=new_user["h"], json={"phone": "+55 (11) 3333-4444"})
        assert r.status_code == 200, r.text
        assert r.json()["phone"] == "1133334444"
        me = requests.get(f"{API}/auth/me", headers=new_user["h"]).json()
        assert me["phone"] == "1133334444"

    def test_unauth(self):
        r = requests.put(f"{API}/auth/me/phone", json={"phone": "91988065060"})
        assert r.status_code == 401


# --- Personal docs gate
class TestPersonalDocsGate:
    def test_status_missing_all(self, new_user):
        r = requests.get(f"{API}/personal-docs/status", headers=new_user["h"])
        assert r.status_code == 200
        d = r.json()
        assert d["ok"] is False
        assert d["missing"] == ["RG ou CNH", "CPF", "Comprovante de endereço"]

    def test_legal_status_blocked(self, new_user):
        d = requests.get(f"{API}/legal-docs/status", headers=new_user["h"]).json()
        assert d["blocked_missing"] == ["RG ou CNH", "CPF", "Comprovante de endereço"]
        assert d["documents"] == []

    def test_declarations_get_blocked(self, new_user):
        d = requests.get(f"{API}/declarations", headers=new_user["h"]).json()
        assert len(d["blocked_missing"]) == 3

    def test_declarations_post_blocked(self, new_user):
        r = requests.post(f"{API}/declarations", headers=new_user["h"], json={})
        assert r.status_code == 400
        assert r.json()["detail"].startswith("documentos_pessoais:")
        assert "RG ou CNH" in r.json()["detail"]

    def test_sign_blocked(self, new_user):
        r = requests.post(f"{API}/legal-docs/sign", headers=new_user["h"], data={"full_name": "TEST Iter64 Nome", "consent": "true"},
                          files={"selfie": ("s.jpg", b"\xff\xd8\xff" + b"0" * 3000, "image/jpeg")})
        assert r.status_code == 400 and r.json()["detail"].startswith("documentos_pessoais:")

    def test_cnh_covers_rg_and_cpf(self, new_user):
        r = requests.post(f"{API}/upload", headers=new_user["h"], data={"kind": "cnh"}, files={"file": ("cnh.jpg", b"\xff\xd8\xff" + b"1" * 3000, "image/jpeg")})
        assert r.status_code == 200, r.text
        d = requests.get(f"{API}/personal-docs/status", headers=new_user["h"]).json()
        assert d["missing"] == ["Comprovante de endereço"]

    def test_comprovante_unlocks(self, new_user):
        r = requests.post(f"{API}/upload", headers=new_user["h"], data={"kind": "comprovante"}, files={"file": ("c.jpg", b"\xff\xd8\xff" + b"2" * 3000, "image/jpeg")})
        assert r.status_code == 200, r.text
        d = requests.get(f"{API}/personal-docs/status", headers=new_user["h"]).json()
        assert d == {"ok": True, "missing": []}
        assert requests.get(f"{API}/legal-docs/status", headers=new_user["h"]).json()["blocked_missing"] == []
        r2 = requests.post(f"{API}/declarations", headers=new_user["h"], json={})
        assert not r2.json().get("detail", "").startswith("documentos_pessoais") if r2.status_code == 400 else True

    def test_seed_client_blocked(self, client_h):
        d = requests.get(f"{API}/personal-docs/status", headers=client_h[0]).json()
        print("teste@ missing:", d)
        assert "ok" in d and isinstance(d["missing"], list)


# --- Guia support (GET only; no real Asaas charge)
class TestGuia:
    def test_guia_status(self, new_user):
        r = requests.get(f"{API}/guia/support", headers=new_user["h"])
        assert r.status_code == 200
        d = r.json()
        assert d["support"] is None and d["has_cpf"] is False

    def test_guia_unauth(self):
        assert requests.get(f"{API}/guia/support").status_code == 401

    def test_admin_config_price_guia(self, admin_h):
        r = requests.get(f"{API}/admin/config", headers=admin_h)
        assert r.status_code == 200, r.text
        assert float(r.json().get("price_guia_support")) > 0

    def test_admin_client_detail_guia_field(self, admin_h, new_user):
        r = requests.get(f"{API}/admin/clients/{new_user['user']['user_id']}", headers=admin_h)
        assert r.status_code == 200, r.text
        assert "guia_support" in r.json() and r.json()["guia_support"] is None
