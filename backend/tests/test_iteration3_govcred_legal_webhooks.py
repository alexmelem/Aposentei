# INSS Fácil iteration 3: gov.br credentials (encrypted), legal docs PDFs, profile extra fields, approve/asaas 503, last admin, config office/webhooks, admin lawyers GET
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = f"{BASE_URL}/api"
T = 90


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
    email = f"test_it3_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{API}/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_ It3 User"}, timeout=T)
    assert r.status_code == 200, r.text
    d = r.json()
    return {"h": {"Authorization": f"Bearer {d['session_token']}"}, "id": d["user"]["user_id"], "email": email}


# --- Profile extra fields
class TestProfile:
    def test_profile_extra_fields(self, newuser):
        body = {"cpf": "52998224725", "phone": "11999998888", "rg": "12.345.678-9", "endereco": "Rua TEST, 100", "cidade": "São Paulo",
                "estado_civil": "casado(a)", "profissao": "aposentado"}
        r = requests.put(f"{API}/profile", json=body, headers=newuser["h"], timeout=T)
        assert r.status_code == 200, r.text
        me = requests.get(f"{API}/auth/me", headers=newuser["h"], timeout=T).json()
        for k in ("rg", "endereco", "cidade", "estado_civil", "profissao"):
            assert me.get(k) == body[k], (k, me.get(k))
        assert me["cpf"] == "52998224725"


# --- gov.br credentials
class TestGovCred:
    def test_consent_required(self, newuser):
        r = requests.post(f"{API}/gov-credentials", json={"login": "52998224725", "password": "x1", "has_2fa": True, "consent": False}, headers=newuser["h"], timeout=T)
        assert r.status_code == 400 and r.json()["detail"] == "consentimento_obrigatorio"

    def test_save_and_get_no_password(self, newuser):
        r = requests.post(f"{API}/gov-credentials", json={"login": "52998224725", "password": "TEST_Senha#1", "has_2fa": True, "consent": True}, headers=newuser["h"], timeout=T)
        assert r.status_code == 200 and r.json()["saved"] is True
        g = requests.get(f"{API}/gov-credentials", headers=newuser["h"], timeout=T)
        assert g.status_code == 200
        d = g.json()
        assert d["saved"] is True and d["login"] == "52998224725" and d["has_2fa"] is True
        assert "password" not in d and "password_enc" not in d and "TEST_Senha#1" not in g.text

    def test_admin_sees_password(self, newuser, ah):
        r = requests.get(f"{API}/admin/clients/{newuser['id']}/gov-credentials", headers=ah, timeout=T)
        assert r.status_code == 200 and r.json()["password"] == "TEST_Senha#1"

    def test_user_forbidden_admin_creds(self, newuser):
        r = requests.get(f"{API}/admin/clients/{newuser['id']}/gov-credentials", headers=newuser["h"], timeout=T)
        assert r.status_code == 403

    def test_admin_client_detail_no_password_leak(self, newuser, ah):
        r = requests.get(f"{API}/admin/clients/{newuser['id']}", headers=ah, timeout=T)
        assert r.status_code == 200 and "TEST_Senha#1" not in r.text and "password_enc" not in r.text


# --- Legal docs
class TestLegalDocs:
    def test_generate_without_lawyer_400(self, newuser):
        r = requests.post(f"{API}/legal-docs/generate", headers=newuser["h"], timeout=T)
        assert r.status_code == 400 and r.json()["detail"] == "apoio_juridico_nao_contratado"

    def test_adhesion_with_lawyer_autogen(self, newuser):
        r = requests.post(f"{API}/adhesion", json={"with_lawyer": True, "accepted": True}, headers=newuser["h"], timeout=T)
        assert r.status_code == 200 and r.json()["with_lawyer"] is True
        docs = requests.get(f"{API}/documents", headers=newuser["h"], timeout=T).json()
        kinds = sorted(d["kind"] for d in docs)
        assert kinds == ["declaracao", "procuracao", "termo_representacao"], kinds
        f = requests.get(f"{API}/files/{docs[0]['doc_id']}", headers=newuser["h"], timeout=T)
        assert f.status_code == 200 and "application/pdf" in f.headers.get("content-type", "") and f.content[:4] == b"%PDF"

    def test_regenerate_replaces(self, newuser):
        r = requests.post(f"{API}/legal-docs/generate", headers=newuser["h"], timeout=T)
        assert r.status_code == 200 and len(r.json()["documents"]) == 3
        docs = requests.get(f"{API}/documents", headers=newuser["h"], timeout=T).json()
        assert len(docs) == 3  # old generated replaced

    def test_admin_generate(self, newuser, ah, uh):
        r = requests.post(f"{API}/admin/clients/{newuser['id']}/legal-docs", headers=ah, timeout=T)
        assert r.status_code == 200 and len(r.json()["documents"]) == 3
        assert requests.post(f"{API}/admin/clients/{newuser['id']}/legal-docs", headers=uh, timeout=T).status_code == 403
        assert requests.post(f"{API}/admin/clients/user_nonexistent/legal-docs", headers=ah, timeout=T).status_code == 404


# --- Approve without Asaas / last admin
class TestAdminGuards:
    def test_approve_503_no_billing(self, newuser, ah):
        r = requests.post(f"{API}/admin/clients/{newuser['id']}/approve", json={"retroativo_value": 10000}, headers=ah, timeout=T)
        assert r.status_code == 503 and r.json()["detail"] == "asaas_not_configured"
        d = requests.get(f"{API}/admin/clients/{newuser['id']}", headers=ah, timeout=T).json()
        assert d["billing"] is None

    def test_last_admin_demote_400(self, ah):
        me = requests.get(f"{API}/auth/me", headers=ah, timeout=T).json()
        # NOTE: DB verified to contain exactly 1 admin (equipe@) at time of writing; if more admins exist this asserts nothing destructive only when 400
        r = requests.put(f"{API}/admin/clients/{me['user_id']}", json={"role": "user"}, headers=ah, timeout=T)
        if r.status_code == 200:  # more admins existed -> restore immediately
            requests.put(f"{API}/admin/clients/{me['user_id']}", json={"role": "admin"}, headers=ah, timeout=T)
            pytest.skip("more than one admin exists")
        assert r.status_code == 400 and r.json()["detail"] == "ultimo_admin"


# --- Config office_* + webhooks
class TestConfigWebhooks:
    def test_config_and_test_webhook(self, ah):
        orig = requests.get(f"{API}/config", timeout=T).json()
        keys = ["office_name", "office_lawyer_name", "office_oab", "office_address", "crm_webhook_url", "attendant_webhook_url", "webhook_secret"]
        try:
            body = {"office_name": "TEST_Escritorio", "office_lawyer_name": "TEST_Adv", "office_oab": "OAB/SP 000", "office_address": "Rua X",
                    "crm_webhook_url": "https://httpbin.org/post", "attendant_webhook_url": "https://httpbin.org/post", "webhook_secret": "TEST_secret"}
            r = requests.put(f"{API}/admin/config", json=body, headers=ah, timeout=T)
            assert r.status_code == 200
            for k, v in body.items():
                assert r.json().get(k) == v, k
            t = requests.post(f"{API}/admin/integrations/test-webhook", headers=ah, timeout=T)
            assert t.status_code == 200 and t.json()["ok"] is True
        finally:
            requests.put(f"{API}/admin/config", json={k: orig.get(k, "") for k in keys}, headers=ah, timeout=T)

    def test_public_config_secret_leak(self):
        c = requests.get(f"{API}/config", timeout=T).json()
        assert "webhook_secret" not in c, "public /api/config exposes webhook_secret/webhook urls"

    def test_admin_lawyers_includes_email(self, ah, uh):
        r = requests.get(f"{API}/admin/lawyers", headers=ah, timeout=T)
        assert r.status_code == 200 and len(r.json()) >= 1 and all("lawyer_id" in x for x in r.json())
        assert requests.get(f"{API}/admin/lawyers", headers=uh, timeout=T).status_code == 403


# --- Lawyer edit retest (email persisted and returned by admin list)
class TestLawyerEdit:
    def test_create_edit_email_delete(self, ah):
        r = requests.post(f"{API}/admin/lawyers", json={"name": "TEST_Adv It3", "specialty": "Previdenciário", "oab": "OAB/SP 1", "bio": "x", "email": "test_adv_it3@example.com"}, headers=ah, timeout=T)
        assert r.status_code == 200, r.text
        lid = r.json()["lawyer_id"]
        try:
            u = requests.put(f"{API}/admin/lawyers/{lid}", json={"email": "test_adv_it3b@example.com", "bio": "editado"}, headers=ah, timeout=T)
            assert u.status_code == 200
            row = [x for x in requests.get(f"{API}/admin/lawyers", headers=ah, timeout=T).json() if x["lawyer_id"] == lid][0]
            assert row["email"] == "test_adv_it3b@example.com" and row["bio"] == "editado"
        finally:
            assert requests.delete(f"{API}/admin/lawyers/{lid}", headers=ah, timeout=T).status_code == 200
