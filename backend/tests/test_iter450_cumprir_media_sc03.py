# iter450: cumprir origem=media exige dados (CNIS aplicado ou salários) -> 409 SC-03; com dados registra; pasta silenciosa reaproveitada
# Rode serial: pytest -n 0 -p no:randomly (espaço Jurídico demo; limpa só o que cria)
import os
import uuid
import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
OF = "of_demo_escritorio"


def _db():
    from pymongo import MongoClient
    load_dotenv('/app/backend/.env')
    return MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


@pytest.fixture(scope="module")
def ctx():
    r = requests.post(f"{API}/auth/senha/entrar", json={"cpf": "52998224725", "senha": "Revisao2026"})
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code}")
    tok = r.json().get("session_token") or r.json().get("token")
    s = requests.Session()
    s.headers.update({"Authorization": f"Bearer {tok}"})
    assert s.post(f"{API}/espacos/ativo", json={"office_id": OF}).status_code == 200
    st = {"s": s, "tok": tok, "clients": []}
    yield st
    db = _db()
    for cid in st["clients"]:
        cases = [c["case_id"] for c in db.office_cases.find({"office_id": OF, "client_id": cid}, {"case_id": 1})]
        db.casos_periodos.delete_many({"caso_id": {"$in": cases}})
        db.casos_salarios.delete_many({"caso_id": {"$in": cases}, "chave": "TEST_iter450"})
        db.office_cases.delete_many({"office_id": OF, "client_id": cid})
        db.servicos_cliente.delete_many({"office_id": OF, "client_id": cid})
        db.office_client_docs.delete_many({"office_id": OF, "client_id": cid})
        db.consumos.delete_many({"key": {"$regex": f"^svc:auto:{cid}:"}})
        db.office_clients.delete_one({"office_id": OF, "client_id": cid, "name": {"$regex": "^TEST_"}})


def _cliente_pasta(ctx):
    r = ctx["s"].post(f"{API}/office/clients", json={"name": f"TEST_iter450_{uuid.uuid4().hex[:5]}"})
    assert r.status_code == 200, r.text
    cid = r.json()["client_id"]
    ctx["clients"].append(cid)
    p = ctx["s"].post(f"{API}/office/clientes/{cid}/pasta")
    assert p.status_code == 200, p.text
    return cid, p.json()["case_id"]


class TestCumprirMedia:
    # sem CNIS e sem salários -> 409 SC-03, nada registrado nem cobrado
    def test_media_sem_dados_409(self, ctx):
        cid, cs = _cliente_pasta(ctx)
        r = ctx["s"].post(f"{API}/office/casos/{cs}/cumprir", json={"origem": "media"})
        assert r.status_code == 409, r.text
        assert r.json()["detail"]["codigo"] == "SC-03"
        assert _db().servicos_cliente.count_documents({"office_id": OF, "client_id": cid}) == 0
        assert _db().consumos.count_documents({"key": {"$regex": f"^svc:auto:{cid}:"}}) == 0

    # só PPP aplicado (sem cnis:) e sem salários -> ainda 409
    def test_media_so_ppp_409(self, ctx):
        cid, cs = _cliente_pasta(ctx)
        _db().casos_periodos.insert_one({"chave": "TEST_iter450", "caso_id": cs, "docs_aplicados": ["ocd_TEST_ppp"]})
        r = ctx["s"].post(f"{API}/office/casos/{cs}/cumprir", json={"origem": "media"})
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "SC-03"

    # com salários lançados -> 200 simulacao-aposentadoria registrada; repetir -> ja
    def test_media_com_salarios_ok(self, ctx):
        cid, cs = _cliente_pasta(ctx)
        _db().casos_salarios.insert_one({"chave": "TEST_iter450", "caso_id": cs, "itens": [{"competencia": "2020-01", "valor": 2000.0}]})
        r = ctx["s"].post(f"{API}/office/casos/{cs}/cumprir", json={"origem": "media"})
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["ok"] is True and j["slug"] == "simulacao-aposentadoria" and j.get("nome")
        real = [x["slug"] for x in ctx["s"].get(f"{API}/office/clientes/{cid}/servicos").json()["realizados"]]
        assert "simulacao-aposentadoria" in real
        r2 = ctx["s"].post(f"{API}/office/casos/{cs}/cumprir", json={"origem": "media"}).json()
        assert r2.get("ja") is True

    # com CNIS aplicado (sem salários) -> 200
    def test_media_com_cnis_ok(self, ctx):
        cid, cs = _cliente_pasta(ctx)
        _db().casos_periodos.insert_one({"chave": "TEST_iter450", "caso_id": cs, "docs_aplicados": ["cnis:TEST_x"]})
        r = ctx["s"].post(f"{API}/office/casos/{cs}/cumprir", json={"origem": "media"})
        assert r.status_code == 200, r.text
        assert r.json()["slug"] == "simulacao-aposentadoria"

    # salários vazios (itens []) não contam como dados -> 409
    def test_media_salarios_vazios_409(self, ctx):
        cid, cs = _cliente_pasta(ctx)
        _db().casos_salarios.insert_one({"chave": "TEST_iter450", "caso_id": cs, "itens": []})
        r = ctx["s"].post(f"{API}/office/casos/{cs}/cumprir", json={"origem": "media"})
        assert r.status_code == 409


class TestPastaSilenciosa:
    # pasta cria caso pasta:true, idempotente; listagem de casos mostra o caso
    def test_pasta_idempotente(self, ctx):
        cid, cs = _cliente_pasta(ctx)
        again = ctx["s"].post(f"{API}/office/clientes/{cid}/pasta").json()
        assert again == {"case_id": cs, "nova": False}
        doc = _db().office_cases.find_one({"case_id": cs}, {"_id": 0, "pasta": 1})
        assert doc["pasta"] is True
        cases = ctx["s"].get(f"{API}/office/cases").json()
        assert any(c["case_id"] == cs for c in cases)
