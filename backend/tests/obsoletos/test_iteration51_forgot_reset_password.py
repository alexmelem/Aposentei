# Iteration 51: esqueci minha senha — POST /api/auth/forgot e POST /api/auth/reset
import uuid
import time
from datetime import datetime, timedelta, timezone

import bcrypt
import pytest
import requests

pytestmark = pytest.mark.skip(reason='superado: /api/auth/forgot-password e reset-password saíram com a entrada única CPF + PIN (dez/2026); recuperação agora é só do PIN (test_iter137/144)')

from test_iteration48_laudo_cancel_refund_fee_reminder import BASE, DB, _env, _h

USERS, EMAILS = [], []


def _signup(pw="TEST_pass123"):
    em = f"test_{uuid.uuid4().hex[:8]}@example.com"
    r = requests.post(f"{BASE}/api/auth/signup", json={"email": em, "password": pw, "name": "TEST_Forgot"}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    USERS.append(j["user"]["user_id"])
    EMAILS.append(em)
    return em, j["user"]["user_id"], j["session_token"]


def _insert_code(em, uid, code="123456", attempts=0):
    now = datetime.now(timezone.utc)
    DB.password_resets.insert_one({"email": em, "user_id": uid, "code_hash": bcrypt.hashpw(code.encode(), bcrypt.gensalt()).decode(),
                                   "attempts": attempts, "used": False, "created_at": now + timedelta(seconds=5),
                                   "expires_at": now + timedelta(minutes=15), "TEST": True})


def _forgot(em):
    return requests.post(f"{BASE}/api/auth/forgot", json={"email": em}, timeout=60)


def _reset(em, code, pw="TEST_newpass1"):
    return requests.post(f"{BASE}/api/auth/reset", json={"email": em, "code": code, "password": pw}, timeout=30)


@pytest.fixture(scope="module", autouse=True)
def cleanup():
    yield
    for em in EMAILS:
        DB.password_resets.delete_many({"email": em})
    for uid in USERS:
        DB.users.delete_one({"user_id": uid})
        DB.user_sessions.delete_many({"user_id": uid})


# forgot: conta inexistente responde ok e não grava nada
def test_forgot_nonexistent_ok():
    em = f"test_nobody_{uuid.uuid4().hex[:8]}@example.com"
    r = _forgot(em)
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert DB.password_resets.count_documents({"email": em}) == 0


def test_forgot_invalid_email_422():
    assert requests.post(f"{BASE}/api/auth/forgot", json={"email": "nao-e-email"}, timeout=30).status_code == 422


# forgot: cria registro com bcrypt, 15 min, attempts 0, used False; e-mail 429 não quebra
def test_forgot_creates_record():
    em, uid, _ = _signup()
    t = time.time()
    r = _forgot(em)
    print(f"forgot took {time.time()-t:.2f}s")
    assert r.status_code == 200 and r.json() == {"ok": True}
    recs = list(DB.password_resets.find({"email": em}))
    assert len(recs) == 1
    rec = recs[0]
    assert rec["user_id"] == uid and rec["attempts"] == 0 and rec["used"] is False
    assert rec["code_hash"].startswith("$2")
    delta = (rec["expires_at"] - rec["created_at"]).total_seconds()
    assert 14 * 60 <= delta <= 15 * 60 + 5


# forgot: máximo 3 pedidos por 15 min
def test_forgot_rate_limit():
    em, _, _ = _signup()
    for _ in range(5):
        assert _forgot(em).json() == {"ok": True}
    assert DB.password_resets.count_documents({"email": em}) == 3


# forgot: conta demo e admin não geram código
@pytest.mark.parametrize("em", ["revisao@aposentei.com", "equipe@inssfacil.com"])
def test_forgot_demo_admin_no_code(em):
    before = DB.password_resets.count_documents({"email": em})
    assert _forgot(em).json() == {"ok": True}
    assert DB.password_resets.count_documents({"email": em}) == before


# reset: código errado -> 400 e incrementa attempts
def test_reset_wrong_code():
    em, uid, _ = _signup()
    _insert_code(em, uid, "123456")
    r = _reset(em, "654321")
    assert r.status_code == 400 and r.json()["detail"] == "codigo_invalido"
    assert DB.password_resets.find_one({"email": em})["attempts"] == 1


# reset: 5 tentativas erradas bloqueiam inclusive o código certo
def test_reset_lock_after_5():
    em, uid, _ = _signup()
    _insert_code(em, uid, "111222")
    for _ in range(5):
        assert _reset(em, "000000").status_code == 400
    r = _reset(em, "111222")
    assert r.status_code == 400 and r.json()["detail"] == "codigo_invalido"
    assert requests.post(f"{BASE}/api/auth/login", json={"email": em, "password": "TEST_pass123"}, timeout=30).status_code == 200


def test_reset_short_password_422():
    em, uid, _ = _signup()
    _insert_code(em, uid, "123456")
    assert _reset(em, "123456", "abc").status_code == 422
    assert DB.password_resets.find_one({"email": em})["used"] is False


def test_reset_no_record_400():
    em, _, _ = _signup()
    assert _reset(em, "123456").status_code == 400


def test_reset_expired_400():
    em, uid, _ = _signup()
    now = datetime.now(timezone.utc)
    DB.password_resets.insert_one({"email": em, "user_id": uid, "code_hash": bcrypt.hashpw(b"123456", bcrypt.gensalt()).decode(), "attempts": 0,
                                   "used": False, "created_at": now - timedelta(minutes=20), "expires_at": now - timedelta(minutes=5)})
    assert _reset(em, "123456").status_code == 400


# reset: sucesso troca a senha, marca used, apaga sessões; reuso -> 400
def test_reset_success_and_reuse():
    em, uid, old_tok = _signup()
    DB.user_sessions.insert_one({"user_id": uid, "session_token": f"TEST_sess_{uuid.uuid4().hex}",
                                 "expires_at": datetime.now(timezone.utc) + timedelta(days=1)})
    _insert_code(em, uid, "424242")
    r = _reset(em, "424242", "TEST_newpass1")
    assert r.status_code == 200 and r.json() == {"ok": True}
    rec = DB.password_resets.find_one({"email": em})
    assert rec["used"] is True and rec.get("used_at")
    assert DB.user_sessions.count_documents({"user_id": uid}) == 0
    assert requests.post(f"{BASE}/api/auth/login", json={"email": em, "password": "TEST_pass123"}, timeout=30).status_code == 401
    assert requests.post(f"{BASE}/api/auth/login", json={"email": em, "password": "TEST_newpass1"}, timeout=30).status_code == 200
    r2 = _reset(em, "424242", "TEST_other99")
    assert r2.status_code == 400 and r2.json()["detail"] == "codigo_invalido"
    # observação de segurança: o JWT antigo (emitido no signup) continua válido após a troca de senha?
    me = requests.get(f"{BASE}/api/auth/me", headers=_h(old_tok), timeout=30)
    print(f"OLD JWT after reset -> /api/auth/me status {me.status_code}")


# regressão: login cliente de teste continua funcionando
def test_login_test_client():
    r = requests.post(f"{BASE}/api/auth/login", json={"email": "teste@inssfacil.com", "password": "teste123"}, timeout=30)
    assert r.status_code == 200 and r.json()["user"]["email"] == "teste@inssfacil.com"
