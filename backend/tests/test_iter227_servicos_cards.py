"""Iter227: GET /api/espaco/servicos returns descricao, creditos, grupo per service (cards UI)."""
import os
import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
OWNER = {"email": "test_owner_desat@exemplo.com", "password": "Teste123!"}


@pytest.fixture(scope="module")
def s():
    r = requests.post(f"{BASE}/auth/login", json=OWNER, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login failed {r.status_code} {r.text[:200]}")
    ses = requests.Session()
    ses.headers["Authorization"] = f"Bearer {r.json()['session_token']}"
    return ses


@pytest.fixture(scope="module")
def data(s):
    r = s.get(f"{BASE}/espaco/servicos", timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


# Catalog shape
def test_kind_and_list(data):
    assert data["kind"] == "escritorio"
    assert isinstance(data["servicos"], list) and len(data["servicos"]) > 0


def test_fields_present(data):
    for x in data["servicos"]:
        for k in ("slug", "nome", "ordem", "descricao", "creditos", "grupo", "pode"):
            assert k in x, (k, x["slug"])
        assert "_id" not in x


def test_descricao_grupo_filled(data):
    sem = [x["slug"] for x in data["servicos"] if not x.get("descricao") or not x.get("grupo")]
    assert not sem, f"services without descricao/grupo: {sem}"


def test_creditos_type(data):
    for x in data["servicos"]:
        assert x["creditos"] is None or isinstance(x["creditos"], int), x


def test_requerimento_listed(data):
    slugs = [x["slug"] for x in data["servicos"]]
    assert "requerimento-beneficio-cliente" in slugs
    it = next(x for x in data["servicos"] if x["slug"] == "requerimento-beneficio-cliente")
    assert it["pode"] is True


def test_grupo_analise(data):
    assert "Análise e simulação" in {x["grupo"] for x in data["servicos"]}


def test_unique_slugs(data):
    slugs = [x["slug"] for x in data["servicos"]]
    assert len(slugs) == len(set(slugs))


# Unauthenticated
def test_requires_auth():
    assert requests.get(f"{BASE}/espaco/servicos", timeout=30).status_code in (401, 403)
