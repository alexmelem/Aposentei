# Iter239: compra externa (Apple External Purchase token) + Asaas regressão
import os
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')


@pytest.fixture(scope="module")
def db():
    c = MongoClient(os.environ.get('MONGO_URL'))
    yield c[os.environ.get('DB_NAME')]
    c.close()


@pytest.fixture(scope="module")
def token():
    r = requests.post(f"{BASE_URL}/api/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code} {r.text[:200]}")
    d = r.json()
    t = d.get("token") or d.get("session_token") or d.get("access_token")
    assert t, d
    return t


def H(t):
    return {"Authorization": f"Bearer {t}"}


# token da Apple gravado em apple_compra_externa
class TestCompraExterna:
    def test_grava_token(self, token, db):
        tk = "TEST_apple_token_iter239_abcdef"
        r = requests.post(f"{BASE_URL}/api/compra-externa/token", headers=H(token),
                          json={"token": tk, "tipo": "services", "url": "https://sandbox.asaas.com/i/TEST"}, timeout=30)
        assert r.status_code == 200, r.text
        assert r.json() == {"ok": True}
        doc = db.apple_compra_externa.find_one({"token": tk})
        try:
            assert doc is not None
            assert doc["tipo"] == "services"
            assert doc["url"] == "https://sandbox.asaas.com/i/TEST"
            assert doc["reportado"] is False
            assert doc.get("user_id")
        finally:
            db.apple_compra_externa.delete_many({"token": tk})
        assert db.apple_compra_externa.find_one({"token": tk}) is None

    def test_sem_login_401(self):
        r = requests.post(f"{BASE_URL}/api/compra-externa/token", json={"token": "TEST_xxxxxxxxxxxx", "tipo": "notice", "url": ""}, timeout=30)
        assert r.status_code in (401, 403)

    def test_token_curto_422(self, token):
        r = requests.post(f"{BASE_URL}/api/compra-externa/token", headers=H(token), json={"token": "abc"}, timeout=30)
        assert r.status_code == 422

    def test_url_longa_422(self, token):
        r = requests.post(f"{BASE_URL}/api/compra-externa/token", headers=H(token), json={"token": "TEST_yyyyyyyyyyyy", "url": "x" * 700}, timeout=30)
        assert r.status_code == 422


# regressão Asaas (planos do consumidor)
class TestAsaasRegressao:
    def test_ilimitado_planos(self, token):
        r = requests.get(f"{BASE_URL}/api/consumidor/ilimitado", headers=H(token), timeout=30)
        assert r.status_code == 200, r.text
        d = r.json()
        assert isinstance(d.get("planos"), list) and len(d["planos"]) >= 1
        p = d["planos"][0]
        assert {c["ciclo"] for c in p["ciclos"]} >= {"mensal", "semestral", "anual"}
