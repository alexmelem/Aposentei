# Iteration 42: private-ack endpoints, retro_pct=20 (config/admin/contract), GZip responses, core-route regression.
import gzip
import json
import os
import sys
import uuid

import pytest
import requests

BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
ADMIN = {"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}
CLIENT = {"email": "teste@inssfacil.com", "password": "teste123"}
CREATED = []


def _login(creds):
    r = requests.post(f"{BASE_URL}/api/auth/login", json=creds, timeout=30)
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["session_token"]}


@pytest.fixture(scope="module")
def admin_h():
    return _login(ADMIN)


@pytest.fixture(scope="module")
def client_h():
    return _login(CLIENT)


@pytest.fixture(scope="module")
def new_user(admin_h):
    email = f"test_iter42_{uuid.uuid4().hex[:6]}@example.com"
    r = requests.post(f"{BASE_URL}/api/auth/signup", json={"email": email, "password": "teste123", "name": "TEST_ Iter42"}, timeout=30)
    assert r.status_code == 200, r.text
    d = r.json()
    CREATED.append(d["user"]["user_id"])
    yield {"h": {"Authorization": "Bearer " + d["session_token"]}, "user_id": d["user"]["user_id"], "email": email}
    requests.delete(f"{BASE_URL}/api/admin/clients/{d['user']['user_id']}", headers=admin_h, timeout=30)


# --- private-ack ---
class TestPrivateAck:
    def test_no_auth_401(self):
        assert requests.get(f"{BASE_URL}/api/me/private-ack", timeout=30).status_code == 401
        assert requests.post(f"{BASE_URL}/api/me/private-ack", timeout=30).status_code == 401

    def test_flow_new_user(self, new_user):
        r = requests.get(f"{BASE_URL}/api/me/private-ack", headers=new_user["h"], timeout=30)
        assert r.status_code == 200
        assert r.json()["acked"] is False
        p = requests.post(f"{BASE_URL}/api/me/private-ack", headers=new_user["h"], timeout=30)
        assert p.status_code == 200
        pd = p.json()
        assert pd["acked"] is True and pd.get("at")
        g = requests.get(f"{BASE_URL}/api/me/private-ack", headers=new_user["h"], timeout=30).json()
        assert g["acked"] is True and g.get("at")

    def test_persist_after_relogin(self, new_user):
        h = _login({"email": new_user["email"], "password": "teste123"})
        assert requests.get(f"{BASE_URL}/api/me/private-ack", headers=h, timeout=30).json()["acked"] is True


# --- retro_pct 20 ---
class TestRetro20:
    def test_public_config(self):
        r = requests.get(f"{BASE_URL}/api/config", timeout=30)
        assert r.status_code == 200
        assert float(r.json()["retro_pct"]) == 20

    def test_admin_config(self, admin_h):
        r = requests.get(f"{BASE_URL}/api/admin/config", headers=admin_h, timeout=30)
        assert r.status_code == 200
        assert float(r.json()["retro_pct"]) == 20

    def test_contract_text_mentions_20(self):
        sys.path.insert(0, "/app/backend")
        import server  # noqa: E402
        cfg = dict(server.DEFAULT_CONFIG) if hasattr(server, "DEFAULT_CONFIG") else {"retro_pct": 20}
        cfg["retro_pct"] = 20
        u = {"name": "TEST_ X", "cpf": "52998224725", "email": "x@x.com"}
        out = server._contract_text(u, cfg, "aposentadoria_idade", True)
        txt = json.dumps(out, ensure_ascii=False, default=str)
        assert "20% (por cento) sobre o valor retroativo" in txt
        assert "10% (por cento) sobre o valor retroativo" not in txt


# --- GZip + regression ---
class TestGzipAndRegression:
    @pytest.mark.parametrize("path", ["/api/conheca", "/api/config"])
    def test_gzip(self, path):
        r = requests.get(f"{BASE_URL}{path}", headers={"Accept-Encoding": "gzip"}, stream=True, timeout=30)
        assert r.status_code == 200
        enc = r.headers.get("Content-Encoding", "")
        raw = r.raw.read()
        print(path, "Content-Encoding:", enc, "len:", len(raw))
        assert "gzip" in enc
        assert len(gzip.decompress(raw)) > 0

    def test_no_gzip_when_not_requested(self):
        r = requests.get(f"{BASE_URL}/api/config", headers={"Accept-Encoding": "identity"}, timeout=30)
        assert r.status_code == 200
        assert "gzip" not in r.headers.get("Content-Encoding", "")
        assert "retro_pct" in r.json()

    def test_core_routes(self, client_h):
        me = requests.get(f"{BASE_URL}/api/auth/me", headers=client_h, timeout=30)
        assert me.status_code == 200 and me.json()["email"] == CLIENT["email"]
        ad = requests.get(f"{BASE_URL}/api/adhesion", headers=client_h, timeout=30)
        assert ad.status_code == 200
        docs = requests.get(f"{BASE_URL}/api/documents", headers=client_h, timeout=30)
        assert docs.status_code == 200 and isinstance(docs.json(), list)

    def test_login_bad_password(self):
        r = requests.post(f"{BASE_URL}/api/auth/login", json={"email": CLIENT["email"], "password": "wrong"}, timeout=30)
        assert r.status_code == 401
