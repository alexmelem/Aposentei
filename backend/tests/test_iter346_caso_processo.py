# Iter346: número do processo no caso (PUT /api/office/cases/{id}/processo, POST /api/office/cases com processo) e vínculo DJEN por caso.
# Requer: python ui_setup_iter341_djen.py setup (gera /tmp/iter341.json). Cria/apaga seus próprios dados TEST_.
import json
import os
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
NUM20 = "0010423-88.2024.5.02.0001"
NUM15 = "123456789012345"
PUB = "TEST_i346pub"


@pytest.fixture(scope="module")
def st():
    if not os.path.exists("/tmp/iter341.json"):
        pytest.skip("rode ui_setup_iter341_djen.py setup")
    return json.load(open("/tmp/iter341.json"))


@pytest.fixture(scope="module")
def h(st):
    return {"Authorization": f"Bearer {st['escritorio']['token']}", "X-Office-Id": st["escritorio"]["office_id"]}


@pytest.fixture(scope="module")
def h_outro(st):
    return {"Authorization": f"Bearer {st['contabil']['token']}", "X-Office-Id": st["contabil"]["office_id"]}


@pytest.fixture(scope="module")
def caso(h, st):
    r = requests.post(f"{API}/office/cases", headers=h, json={"title": "TEST_i346 Caso", "processo": ""}, timeout=30)
    assert r.status_code == 200, r.text
    cid = r.json()["case_id"]
    yield cid
    oid = st["escritorio"]["office_id"]
    db.office_cases.delete_one({"office_id": oid, "case_id": cid})
    db.case_events.delete_many({"case_id": cid})
    db.djen_publicacoes.delete_one({"office_id": oid, "id": PUB})


def _get(h, cid):
    return next((c for c in requests.get(f"{API}/office/cases", headers=h, timeout=30).json() if c["case_id"] == cid), None)


# Criação com processo
def test_create_with_processo(h, st):
    r = requests.post(f"{API}/office/cases", headers=h, json={"title": "TEST_i346 Com processo", "processo": f"  {NUM20}  "}, timeout=30)
    assert r.status_code == 200, r.text
    cid = r.json()["case_id"]
    try:
        c = _get(h, cid)
        assert c and c["processo"] == NUM20
    finally:
        db.office_cases.delete_one({"office_id": st["escritorio"]["office_id"], "case_id": cid})
        db.case_events.delete_many({"case_id": cid})


# Edição: 20 dígitos, 15 dígitos, vazio, inválido
def test_put_20_digitos(h, caso):
    r = requests.put(f"{API}/office/cases/{caso}/processo", headers=h, json={"processo": NUM20}, timeout=30)
    assert r.status_code == 200 and r.json() == {"ok": True, "processo": NUM20}
    assert _get(h, caso)["processo"] == NUM20


def test_put_15_digitos(h, caso):
    r = requests.put(f"{API}/office/cases/{caso}/processo", headers=h, json={"processo": NUM15}, timeout=30)
    assert r.status_code == 200 and r.json()["processo"] == NUM15
    assert _get(h, caso)["processo"] == NUM15


def test_put_invalido_422(h, caso):
    r = requests.put(f"{API}/office/cases/{caso}/processo", headers=h, json={"processo": "12345"}, timeout=30)
    assert r.status_code == 422
    assert "inválido" in r.json()["detail"]["texto"]
    assert _get(h, caso)["processo"] == NUM15  # não alterou


def test_put_muito_longo_422(h, caso):
    r = requests.put(f"{API}/office/cases/{caso}/processo", headers=h, json={"processo": "1" * 61}, timeout=30)
    assert r.status_code == 422


def test_put_vazio_limpa(h, caso):
    r = requests.put(f"{API}/office/cases/{caso}/processo", headers=h, json={"processo": "  "}, timeout=30)
    assert r.status_code == 200 and r.json()["processo"] == ""
    assert _get(h, caso)["processo"] == ""


# Isolamento entre escritórios / sem login
def test_put_outro_escritorio_404(h_outro, h, caso):
    r = requests.put(f"{API}/office/cases/{caso}/processo", headers=h_outro, json={"processo": NUM20}, timeout=30)
    assert r.status_code == 404
    assert _get(h, caso)["processo"] == ""


def test_put_inexistente_404(h):
    r = requests.put(f"{API}/office/cases/cs_naoexiste000/processo", headers=h, json={"processo": NUM20}, timeout=30)
    assert r.status_code == 404


def test_put_sem_login(caso):
    r = requests.put(f"{API}/office/cases/{caso}/processo", json={"processo": NUM20}, timeout=30)
    assert r.status_code in (401, 403)


# Vínculo DJEN: publicação com o mesmo número liga-se ao caso depois de salvar
def test_djen_vinculo_caso(h, st, caso):
    oid = st["escritorio"]["office_id"]
    hoje = datetime.now(timezone(timedelta(hours=-3))).date().isoformat()
    db.djen_publicacoes.update_one({"office_id": oid, "id": PUB}, {"$set": {"office_id": oid, "id": PUB, "processo": "0010423-88.2024.5.02.0001", "tribunal": "TRT2",
                                   "orgao": "1ª Vara", "tipo": "Intimação", "disponibilizacao": hoje, "texto": "TEST_ i346", "oab": "123456", "uf": "SP", "link": "", "hash": "",
                                   "em": datetime.now(timezone.utc), "prazo_criado": False}}, upsert=True)
    pubs = requests.get(f"{API}/office/djen/publicacoes", headers=h, timeout=30).json()
    lista = pubs if isinstance(pubs, list) else pubs.get("itens") or pubs.get("publicacoes") or []
    p = next(x for x in lista if x["id"] == PUB)
    assert not (p.get("vinculo") or {}).get("case_id") == caso  # ainda sem número
    assert requests.put(f"{API}/office/cases/{caso}/processo", headers=h, json={"processo": "00104238820245020001"}, timeout=30).status_code == 200
    pubs = requests.get(f"{API}/office/djen/publicacoes", headers=h, timeout=30).json()
    lista = pubs if isinstance(pubs, list) else pubs.get("itens") or pubs.get("publicacoes") or []
    p = next(x for x in lista if x["id"] == PUB)
    assert p["vinculo"]["case_id"] == caso
    assert p["vinculo"]["caso"] == "TEST_i346 Caso"
