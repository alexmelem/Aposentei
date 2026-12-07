# Iteration 52: após POST /api/auth/reset, JWT antigo dá 401 e o novo (login) funciona
import time
import uuid

import pytest
import requests

from test_iteration48_laudo_cancel_refund_fee_reminder import BASE, DB
from test_iteration51_forgot_reset_password import _insert_code, _reset

USERS, EMAILS = [], []


def _signup(pw="TEST_pass123"):
    em = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": em, "password": pw, "name": "TEST_Reset52"}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    USERS.append(j["user"]["user_id"])
    EMAILS.append(em)
    return em, j["user"]["user_id"], j["session_token"]


def _me(tok):
    return requests.get(f"{BASE}/api/auth/me", headers={"Authorization": f"Bearer {tok}"}, timeout=30)


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for em in EMAILS:
        DB.password_resets.delete_many({"email": em})
    for uid in USERS:
        DB.users.delete_one({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})


# reset revoga tokens antigos (signup token + login token) e novo login funciona
def test_reset_invalidates_old_jwt():
    em, uid, signup_tok = _signup()
    r = requests.post(f"{BASE}/api/auth/login", json={"email": em, "password": "TEST_pass123"}, timeout=30)
    assert r.status_code == 200
    login_tok = r.json()["session_token"]
    assert _me(signup_tok).status_code == 200
    assert _me(login_tok).status_code == 200
    time.sleep(1.2)  # iat tem granularidade de segundo
    _insert_code(em, uid, "654321")
    r = _reset(em, "654321", "TEST_newpass52")
    assert r.status_code == 200 and r.json() == {"ok": True}
    u = DB.users.find_one({"user_id": uid})
    assert u.get("password_reset_at") is not None
    for t in (signup_tok, login_tok):
        rr = _me(t)
        assert rr.status_code == 401, rr.text
        assert rr.json().get("detail") == "invalid_token"
    # senha antiga não entra
    assert requests.post(f"{BASE}/api/auth/login", json={"email": em, "password": "TEST_pass123"}, timeout=30).status_code == 401
    r = requests.post(f"{BASE}/api/auth/login", json={"email": em, "password": "TEST_newpass52"}, timeout=30)
    assert r.status_code == 200
    new_tok = r.json()["session_token"]
    me = _me(new_tok)
    assert me.status_code == 200 and me.json()["email"] == em


# login imediatamente após o reset (mesmo segundo) também funciona
def test_new_token_immediately_after_reset():
    em, uid, _ = _signup()
    _insert_code(em, uid, "111222")
    assert _reset(em, "111222", "TEST_newpass53").status_code == 200
    r = requests.post(f"{BASE}/api/auth/login", json={"email": em, "password": "TEST_newpass53"}, timeout=30)
    assert r.status_code == 200
    assert _me(r.json()["session_token"]).status_code == 200


# token antigo emitido no mesmo segundo do reset (edge-case de granularidade)
def test_old_token_same_second_edge():
    em, uid, tok = _signup()
    _insert_code(em, uid, "333444")
    assert _reset(em, "333444", "TEST_newpass54").status_code == 200
    code = _me(tok).status_code
    print(f"same-second old token /me status: {code}")
    assert code == 401
