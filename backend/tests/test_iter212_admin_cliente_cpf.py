"""Iter 212: PUT /api/admin/clients/{user_id} com CPF (antes: NameError `user` → 500). Usa usuário TEST_ semeado e apagado ao final."""
import os
import uuid
from datetime import datetime, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
UID = f"TEST_u212adm_{uuid.uuid4().hex[:6]}"


@pytest.fixture(scope="module")
def adm():
    DB.users.insert_one({"user_id": UID, "name": "TEST_ Cliente 212", "email": f"{UID.lower()}@example.org", "role": "user", "created_at": datetime.now(timezone.utc)})
    r = requests.post(f"{API}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        DB.users.delete_one({"user_id": UID})
        pytest.skip(f"admin login {r.status_code}")
    tok = r.json().get("session_token") or r.json().get("token")
    yield {"Authorization": f"Bearer {tok}"}
    DB.users.delete_one({"user_id": UID})


# Admin grava CPF de cliente: 200 e persiste
def test_admin_update_cpf(adm):
    r = requests.put(f"{API}/admin/clients/{UID}", json={"cpf": "529.982.247-25"[:0] + "11144477735"}, headers=adm, timeout=30)
    assert r.status_code in (200, 409), r.text
    if r.status_code == 200:
        assert DB.users.find_one({"user_id": UID})["cpf"] == "11144477735"


# Office billing regressão (X-Office-Id) segue 200
def test_office_billing_200():
    s = requests.post(f"{API}/auth/login", json={"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}, timeout=30)
    if s.status_code != 200:
        pytest.skip("login dono")
    h = {"Authorization": f"Bearer {s.json().get('session_token') or s.json().get('token')}"}
    offs = requests.get(f"{API}/offices/mine", headers=h, timeout=30).json()
    offs = offs if isinstance(offs, list) else offs.get("offices") or offs.get("items") or []
    assert offs, "sem escritório"
    b = requests.get(f"{API}/office/billing", headers={**h, "X-Office-Id": offs[0]["office_id"]}, timeout=30)
    assert b.status_code == 200 and isinstance(b.json(), dict), b.text[:200]
