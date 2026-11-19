# Iteration 40: AI answer report (Denunciar resposta) + admin task 'denuncia_ia' + gov-credentials gate support
import os
import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE_URL = (os.environ.get("EXPO_BACKEND_URL") or os.environ.get("EXPO_PUBLIC_BACKEND_URL")).rstrip("/")
CLIENT = {"email": "teste@inssfacil.com", "password": "teste123"}
ADMIN = {"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}
CREATED = []


def _login(c):
    r = requests.post(f"{BASE_URL}/api/auth/login", json=c, timeout=20)
    if r.status_code != 200:
        pytest.skip(f"login failed {c['email']}: {r.status_code}")
    return {"Authorization": f"Bearer {r.json()['session_token']}"}


@pytest.fixture(scope="module")
def client_h():
    return _login(CLIENT)


@pytest.fixture(scope="module")
def admin_h():
    h = _login(ADMIN)
    yield h
    # cleanup: mark tasks of our created reports as done (no delete endpoint exists)
    for rid in CREATED:
        requests.post(f"{BASE_URL}/api/admin/tasks/denuncia_ia:{rid}/done", headers=h, timeout=20)


# --- POST /api/ai/report
class TestAiReport:
    def test_no_auth_401(self):
        r = requests.post(f"{BASE_URL}/api/ai/report", json={"screen": "X", "content": "c", "motivo": "m"}, timeout=20)
        assert r.status_code == 401

    def test_screen_too_long_422(self, client_h):
        r = requests.post(f"{BASE_URL}/api/ai/report", headers=client_h, json={"screen": "S" * 61, "content": "c", "motivo": "m"}, timeout=20)
        assert r.status_code == 422

    def test_content_too_long_422(self, client_h):
        r = requests.post(f"{BASE_URL}/api/ai/report", headers=client_h, json={"screen": "S", "content": "c" * 4001}, timeout=20)
        assert r.status_code == 422

    def test_missing_screen_422(self, client_h):
        r = requests.post(f"{BASE_URL}/api/ai/report", headers=client_h, json={"content": "c"}, timeout=20)
        assert r.status_code == 422

    def test_create_ok(self, client_h):
        r = requests.post(f"{BASE_URL}/api/ai/report", headers=client_h,
                          json={"screen": "TEST_Minha análise", "content": "TEST_resposta automática", "motivo": "Informação errada: TEST_extra"}, timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert d["ok"] is True
        assert d["report_id"].startswith("air_")
        CREATED.append(d["report_id"])

    # --- GET /api/admin/tasks includes denuncia_ia
    def test_admin_task_present(self, admin_h):
        assert CREATED, "no report created"
        r = requests.get(f"{BASE_URL}/api/admin/tasks", headers=admin_h, timeout=30)
        assert r.status_code == 200, r.text
        data = r.json()
        tasks = data if isinstance(data, list) else data.get("tasks", data.get("items", []))
        t = [x for x in tasks if x.get("task_id") == f"denuncia_ia:{CREATED[0]}"]
        assert t, "denuncia_ia task not found"
        t = t[0]
        assert t["type"] == "denuncia_ia"
        assert t["label"] == "Analisar resposta denunciada pelo cliente"
        assert "TEST_Minha análise" in t["detail"] and "Informação errada" in t["detail"] and "TEST_resposta" in t["detail"]
        assert t["name"]

    def test_admin_tasks_forbidden_for_client(self, client_h):
        r = requests.get(f"{BASE_URL}/api/admin/tasks", headers=client_h, timeout=20)
        assert r.status_code == 403

    def test_task_done_removes(self, admin_h):
        rid = CREATED[0]
        r = requests.post(f"{BASE_URL}/api/admin/tasks/denuncia_ia:{rid}/done", headers=admin_h, timeout=20)
        assert r.status_code == 200
        r = requests.get(f"{BASE_URL}/api/admin/tasks", headers=admin_h, timeout=30)
        data = r.json()
        tasks = data if isinstance(data, list) else data.get("tasks", data.get("items", []))
        assert not [x for x in tasks if x.get("task_id") == f"denuncia_ia:{rid}"]


# --- gov-credentials state (used by gate on /govbr-account)
class TestGovCred:
    def test_get_status(self, client_h):
        r = requests.get(f"{BASE_URL}/api/gov-credentials", headers=client_h, timeout=20)
        assert r.status_code == 200
        assert "saved" in r.json()
