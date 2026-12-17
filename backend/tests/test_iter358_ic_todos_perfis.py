# Iter358 backend: Integra Contador aberto a todos os perfis (sem 403 IC-01) + criação de espaço (POST /offices) usada pela auto-criação em /escritorio
import json
import os

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
S357 = "/tmp/iter357.json"


def _d():
    if not os.path.exists(S357):
        pytest.skip("rode ui_setup_iter357_servicos.py setup")
    return json.load(open(S357))


def _h(v):
    return {"Authorization": f"Bearer {v['token']}", "X-Office-Id": v["office_id"]}


# Integra Contador: GET liberado para escritorio/contabil/empresa
@pytest.mark.parametrize("kind", ["escritorio", "contabil", "empresa"])
def test_ic_get_all_kinds(kind):
    v = _d()[kind]
    r = requests.get(f"{BASE_URL}/api/office/integra-contador", headers=_h(v), timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    assert "IC-01" not in r.text
    assert isinstance(j, dict) and "requisitos" in j and "ativo" in j


# Integra Contador: PUT (dono) valida CNPJ e persiste
@pytest.mark.parametrize("kind", ["escritorio", "empresa"])
def test_ic_put_owner(kind):
    v = _d()[kind]
    bad = requests.put(f"{BASE_URL}/api/office/integra-contador", headers=_h(v), json={"cnpj_autor": "123"}, timeout=30)
    assert bad.status_code == 400 and "IC-02" in bad.text
    ok = requests.put(f"{BASE_URL}/api/office/integra-contador", headers=_h(v), json={"cnpj_autor": "11.222.333/0001-81", "confirmacoes": {"conta_serpro": True}}, timeout=30)
    assert ok.status_code == 200, ok.text
    g = requests.get(f"{BASE_URL}/api/office/integra-contador", headers=_h(v), timeout=30).json()
    assert "11222333000181" in json.dumps(g)


# Integra Contador: sem login -> 401
def test_ic_unauth():
    r = requests.get(f"{BASE_URL}/api/office/integra-contador", timeout=30)
    assert r.status_code in (401, 403)


# POST /offices: segunda chamada cria espaço duplicado? (guarda contra corrida da auto-criação)
def test_offices_duplicate_guard():
    v = _d()["contabil"]
    h = {"Authorization": f"Bearer {v['token']}"}
    before = requests.get(f"{BASE_URL}/api/offices/mine", headers=h, timeout=30).json()
    r = requests.post(f"{BASE_URL}/api/offices", headers=h, json={"name": "TEST_i357 dup", "kind": "contabil"}, timeout=30)
    after = requests.get(f"{BASE_URL}/api/offices/mine", headers=h, timeout=30).json()
    if r.status_code == 200:
        # registra para o clean
        extra = r.json()["office_id"]
        open("/tmp/iter358_extra_offices.txt", "a").write(extra + "\n")
    assert len(after) == len(before), f"POST /offices criou um 2º espaço do mesmo tipo para o mesmo dono ({len(before)} -> {len(after)})"
