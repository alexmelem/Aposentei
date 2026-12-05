import pytest
pytestmark = pytest.mark.skip(reason="superado: página /api/conheca e exclusão de conta (agora CPF + PIN) foram refeitas")
# Iteration 29: privacy page, landing page (store links), self account deletion + admin restore
import os
import uuid
import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/")
ADMIN = {"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}
CREATED = []


@pytest.fixture(scope="module")
def admin_h():
    r = requests.post(f"{BASE_URL}/api/auth/login", json=ADMIN, timeout=30)
    if r.status_code != 200:
        pytest.skip("admin login failed")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def cleanup(admin_h):
    yield
    for uid in CREATED:
        requests.delete(f"{BASE_URL}/api/admin/clients/{uid}", headers=admin_h, timeout=30)
    requests.put(f"{BASE_URL}/api/admin/config", json={"play_store_url": "", "app_store_url": ""}, headers=admin_h, timeout=30)


def _signup():
    email = f"test_iter29_{uuid.uuid4().hex[:8]}@example.com"
    pw = "Senha123!"
    r = requests.post(f"{BASE_URL}/api/auth/signup", json={"email": email, "password": pw, "name": "TEST_Iter29"}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED.append(d["user"]["user_id"])
    return email, pw, d["session_token"], d["user"]["user_id"]


# Public pages
class TestPublicPages:
    def test_privacy_html(self):
        r = requests.get(f"{BASE_URL}/api/privacidade", timeout=30)
        assert r.status_code == 200
        assert "text/html" in r.headers.get("content-type", "")
        assert "Política de Privacidade" in r.text and "LGPD" in r.text
        assert "Anthropic" in r.text and "OpenAI" in r.text and "Google" in r.text
        assert "Excluir minha conta" in r.text

    def test_landing_html_default_no_links(self, admin_h):
        requests.put(f"{BASE_URL}/api/admin/config", json={"play_store_url": "", "app_store_url": ""}, headers=admin_h, timeout=30)
        r = requests.get(f"{BASE_URL}/api/conheca", timeout=30)
        assert r.status_code == 200 and "text/html" in r.headers.get("content-type", "")
        assert "Em breve na Google Play e na App Store" in r.text
        assert "Usar agora pelo navegador" in r.text
        assert "Baixar no Google Play" not in r.text
        assert "/api/privacidade" in r.text


# Config validation for store links
class TestStoreConfig:
    def test_http_link_rejected(self, admin_h):
        r = requests.put(f"{BASE_URL}/api/admin/config", json={"play_store_url": "http://x"}, headers=admin_h, timeout=30)
        assert r.status_code == 400 and r.json().get("detail") == "link_invalido"
        r = requests.put(f"{BASE_URL}/api/admin/config", json={"app_store_url": "http://x"}, headers=admin_h, timeout=30)
        assert r.status_code == 400 and r.json().get("detail") == "link_invalido"

    def test_https_link_and_landing(self, admin_h):
        url = "https://play.google.com/store/apps/details?id=com.test.iter29"
        r = requests.put(f"{BASE_URL}/api/admin/config", json={"play_store_url": url}, headers=admin_h, timeout=30)
        assert r.status_code == 200, r.text
        g = requests.get(f"{BASE_URL}/api/admin/config", headers=admin_h, timeout=30).json()
        assert g.get("play_store_url") == url
        page = requests.get(f"{BASE_URL}/api/conheca", timeout=30).text
        assert "Baixar no Google Play" in page and "com.test.iter29" in page
        assert "Em breve" not in page
        assert "Baixar na App Store" not in page
        # reset
        r = requests.put(f"{BASE_URL}/api/admin/config", json={"play_store_url": "", "app_store_url": ""}, headers=admin_h, timeout=30)
        assert r.status_code == 200
        assert "Em breve na Google Play" in requests.get(f"{BASE_URL}/api/conheca", timeout=30).text

    def test_non_admin_cannot_put_config(self):
        _, _, tok, _ = _signup()
        r = requests.put(f"{BASE_URL}/api/admin/config", json={"play_store_url": "https://x.com"}, headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        assert r.status_code in (401, 403)


# Account deletion flow
class TestAccountDeletion:
    def test_unauth_delete(self):
        r = requests.post(f"{BASE_URL}/api/account/delete", json={"confirm": True}, timeout=30)
        assert r.status_code == 401

    def test_confirm_false(self):
        _, _, tok, _ = _signup()
        r = requests.post(f"{BASE_URL}/api/account/delete", json={"confirm": False}, headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        assert r.status_code == 400 and r.json()["detail"] == "confirmacao_obrigatoria"
        assert requests.get(f"{BASE_URL}/api/auth/me", headers={"Authorization": f"Bearer {tok}"}, timeout=30).status_code == 200

    def test_admin_cannot_delete_self(self, admin_h):
        r = requests.post(f"{BASE_URL}/api/account/delete", json={"confirm": True}, headers=admin_h, timeout=30)
        assert r.status_code == 400
        assert requests.get(f"{BASE_URL}/api/auth/me", headers=admin_h, timeout=30).status_code == 200

    def test_full_delete_restore_flow(self, admin_h):
        email, pw, tok, uid = _signup()
        h = {"Authorization": f"Bearer {tok}"}
        # second token from login (should also be blocked)
        tok2 = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw}, timeout=30).json()["session_token"]
        # gov credentials saved
        g = requests.post(f"{BASE_URL}/api/gov-credentials", json={"login": "12345678909", "password": "TEST_pw", "consent": True}, headers=h, timeout=30)
        print("gov-cred save:", g.status_code, g.text[:200])
        r = requests.post(f"{BASE_URL}/api/account/delete", json={"confirm": True}, headers=h, timeout=30)
        assert r.status_code == 200 and r.json() == {"ok": True}
        assert requests.get(f"{BASE_URL}/api/auth/me", headers=h, timeout=30).status_code == 401
        assert requests.get(f"{BASE_URL}/api/auth/me", headers={"Authorization": f"Bearer {tok2}"}, timeout=30).status_code == 401
        # login with right password -> same 401 as wrong password
        right = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw}, timeout=30)
        wrong = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": "wrongX1!"}, timeout=30)
        assert right.status_code == 401 and right.json()["detail"] == "invalid_credentials"
        assert wrong.status_code == 401 and wrong.json()["detail"] == right.json()["detail"]
        # admin task
        tasks = requests.get(f"{BASE_URL}/api/admin/tasks", headers=admin_h, timeout=30).json()
        t = [x for x in tasks if x["task_id"] == f"exclusao:{uid}"]
        assert len(t) == 1 and t[0]["type"] == "exclusao" and t[0]["name"] == "TEST_Iter29"
        # client detail
        d = requests.get(f"{BASE_URL}/api/admin/clients/{uid}", headers=admin_h, timeout=30).json()
        assert d["user"].get("deletion_requested_at")
        # restore
        rr = requests.post(f"{BASE_URL}/api/admin/clients/{uid}/restore-account", headers=admin_h, timeout=30)
        assert rr.status_code == 200 and rr.json()["ok"] is True
        d = requests.get(f"{BASE_URL}/api/admin/clients/{uid}", headers=admin_h, timeout=30).json()
        assert not d["user"].get("deletion_requested_at")
        tasks = requests.get(f"{BASE_URL}/api/admin/tasks", headers=admin_h, timeout=30).json()
        assert not [x for x in tasks if x["task_id"] == f"exclusao:{uid}"]
        lg = requests.post(f"{BASE_URL}/api/auth/login", json={"email": email, "password": pw}, timeout=30)
        assert lg.status_code == 200
        # deleted token stays revoked
        assert requests.get(f"{BASE_URL}/api/auth/me", headers=h, timeout=30).status_code == 401
        nh = {"Authorization": f"Bearer {lg.json()['session_token']}"}
        assert requests.get(f"{BASE_URL}/api/auth/me", headers=nh, timeout=30).status_code == 200
        gc = requests.get(f"{BASE_URL}/api/gov-credentials", headers=nh, timeout=30).json()
        assert gc["saved"] is False

    def test_restore_unknown_404(self, admin_h):
        r = requests.post(f"{BASE_URL}/api/admin/clients/user_doesnotexist/restore-account", headers=admin_h, timeout=30)
        assert r.status_code == 404

    def test_restore_requires_admin(self):
        _, _, tok, uid = _signup()
        r = requests.post(f"{BASE_URL}/api/admin/clients/{uid}/restore-account", headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        assert r.status_code in (401, 403)

    def test_definitive_delete_after_request(self, admin_h):
        email, pw, tok, uid = _signup()
        requests.post(f"{BASE_URL}/api/account/delete", json={"confirm": True}, headers={"Authorization": f"Bearer {tok}"}, timeout=30)
        r = requests.delete(f"{BASE_URL}/api/admin/clients/{uid}", headers=admin_h, timeout=30)
        assert r.status_code == 200
        CREATED.remove(uid)
        assert requests.get(f"{BASE_URL}/api/admin/clients/{uid}", headers=admin_h, timeout=30).status_code == 404
        tasks = requests.get(f"{BASE_URL}/api/admin/tasks", headers=admin_h, timeout=30).json()
        assert not [x for x in tasks if x["task_id"] == f"exclusao:{uid}"]
        # email freed for new signup
        r2 = requests.post(f"{BASE_URL}/api/auth/signup", json={"email": email, "password": pw, "name": "TEST_Iter29b"}, timeout=30)
        assert r2.status_code == 200
        CREATED.append(r2.json()["user"]["user_id"])
