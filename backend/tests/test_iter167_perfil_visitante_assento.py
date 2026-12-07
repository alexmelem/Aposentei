"""Iter167: perfil antes da tela inicial (POST /api/me/perfil-inicial) e taxa de usuário extra por plano (cobranca.montar_itens).
Cria só dados TEST_ e apaga por id."""
import os
import sys
import uuid

import pytest
import requests

sys.path.insert(0, "/app/backend")
from pymongo import MongoClient  # noqa: E402
import cobranca as COB  # noqa: E402

BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
E = {}


@pytest.fixture(scope="module", autouse=True)
def conta():
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it167_{SUF}@exemplo.com", "password": "Teste123!", "name": "TEST It167", "accept_terms": True}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"signup indisponível: {r.status_code} {r.text[:120]}")
    j = r.json()
    E["uid"], E["h"] = j["user"]["user_id"], {"Authorization": f"Bearer {j['session_token']}"}
    yield
    for c in ("user_sessions", "notifications"):
        DB[c].delete_many({"user_id": E["uid"]})
    DB.users.delete_one({"user_id": E["uid"]})


# ---- cobranca.montar_itens: usuário extra usa o preço do plano
@pytest.mark.parametrize("plano,valor", [("escritorio", 89.0), ("pro", 69.0), ("multi", 59.0)])
def test_assento_extra_por_plano(plano, valor):
    itens = COB.montar_itens(plano, "mensal", False, False, 2, 0)
    ass = [i for i in itens if i["codigo"] == "assento"]
    assert len(ass) == 2
    assert all(i["valor"] == valor for i in ass)
    assert ass[0]["descricao"].endswith(" 1") and ass[1]["descricao"].endswith(" 2")


def test_assento_extra_sem_plano_usa_taxa_padrao():
    itens = COB.montar_itens(None, "mensal", False, False, 1, 0)
    assert itens == [{"tipo": "taxa", "codigo": "assento", "descricao": "Usuário adicional 1", "valor": COB.TAXAS["assento"][1]}]


# ---- perfil inicial
def test_conta_nova_sem_perfil():
    r = requests.get(f"{BASE}/auth/me", headers=E["h"], timeout=30)
    assert r.status_code == 200
    assert r.json().get("perfil_inicial") in (None, "")


def test_perfil_invalido_422():
    r = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "hacker"}, headers=E["h"], timeout=30)
    assert r.status_code == 422


def test_perfil_sem_login_401():
    r = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "contabil"}, timeout=30)
    assert r.status_code in (401, 403)


def test_aplica_perfil_e_persiste():
    r = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "contabil"}, headers=E["h"], timeout=30)
    assert r.status_code == 200, r.text
    assert r.json() == {"ok": True, "perfil": "contabil"}
    me = requests.get(f"{BASE}/auth/me", headers=E["h"], timeout=30).json()
    assert me["perfil_inicial"] == "contabil"


def test_perfil_nao_troca_409():
    r = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=E["h"], timeout=30)
    assert r.status_code == 409
    assert r.json()["detail"]["codigo"] == "PF-01"
