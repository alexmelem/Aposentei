# iter449: pasta do cliente (caso invisível), serviços do cliente (contratados/pendentes/realizados), cumprir do autopreenchimento e aba Documentos
# Rode serial: pytest -n 0 (usa o espaço Jurídico demo; limpa só o que cria)
import os
import uuid
import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
OF = "of_demo_escritorio"
PDF = b"%PDF-1.4\n1 0 obj<<>>endobj\ntrailer<<>>\n%%EOF\n" + uuid.uuid4().hex.encode()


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
    st = {"s": s, "tok": tok, "clients": [], "docs": []}
    yield st
    db = _db()
    for cid in st["clients"]:
        cases = [c["case_id"] for c in db.office_cases.find({"office_id": OF, "client_id": cid}, {"case_id": 1})]
        db.casos_periodos.delete_many({"caso_id": {"$in": cases}})
        db.office_cases.delete_many({"office_id": OF, "client_id": cid})
        db.servicos_cliente.delete_many({"office_id": OF, "client_id": cid})
        db.office_client_docs.delete_many({"office_id": OF, "client_id": cid})
        db.consumos.delete_many({"key": {"$regex": f"^svc:auto:{cid}:"}})  # iter450: limpa consumos do cumprir
        db.office_clients.delete_one({"office_id": OF, "client_id": cid, "name": {"$regex": "^TEST_"}})


def _cliente(ctx, nome="TEST_iter449"):
    r = ctx["s"].post(f"{API}/office/clients", json={"name": f"{nome}_{uuid.uuid4().hex[:5]}"})
    assert r.status_code == 200, r.text
    cid = r.json()["client_id"]
    ctx["clients"].append(cid)
    return cid


def _pasta(ctx, cid):
    r = ctx["s"].post(f"{API}/office/clientes/{cid}/pasta")
    assert r.status_code == 200, r.text
    return r.json()


def _saldo(ctx):
    return ctx["s"].get(f"{API}/espaco/servico/leitura-cnis/pagina").json().get("saldo")


class TestPasta:
    # pasta: cria caso invisível (pasta true) e reaproveita depois
    def test_pasta_cria_e_reaproveita(self, ctx):
        cid = _cliente(ctx)
        a = _pasta(ctx, cid)
        assert a["nova"] is True and a["case_id"].startswith("case_")
        doc = _db().office_cases.find_one({"case_id": a["case_id"]})
        assert doc["pasta"] is True and doc["client_id"] == cid and doc["deleted_at"] is None
        b = _pasta(ctx, cid)
        assert b == {"case_id": a["case_id"], "nova": False}

    def test_pasta_cliente_inexistente_404(self, ctx):
        assert ctx["s"].post(f"{API}/office/clientes/oc_nao_existe/pasta").status_code == 404

    def test_pasta_sem_auth_401(self):
        assert requests.post(f"{API}/office/clientes/oc_x/pasta").status_code in (401, 403)


class TestServicos:
    # serviços do cliente: novo cliente = 3 pendentes sugeridos
    def test_cliente_novo_3_pendentes(self, ctx):
        cid = _cliente(ctx)
        cs = _pasta(ctx, cid)["case_id"]
        d = ctx["s"].get(f"{API}/office/clientes/{cid}/servicos").json()
        assert d["contratados"] == [] and d["realizados"] == []
        assert len(d["pendentes"]) == 3 and all(p["slug"] and p["nome"] for p in d["pendentes"])
        assert d["caso_id"] == cs

    # usar com caso_id -> contratado
    def test_usar_com_caso_vira_contratado(self, ctx):
        cid = _cliente(ctx)
        cs = _pasta(ctx, cid)["case_id"]
        key = f"TEST_{uuid.uuid4().hex}"
        r = ctx["s"].post(f"{API}/espaco/servico/leitura-cnis/usar", json={"key": key, "caso_id": cs})
        assert r.status_code == 200, r.text
        rec = _db().servicos_cliente.find_one({"office_id": OF, "key": key}, {"_id": 0})
        assert rec and rec["status"] == "contratado" and rec["client_id"] == cid and rec["case_id"] == cs
        d = ctx["s"].get(f"{API}/office/clientes/{cid}/servicos").json()
        assert "leitura-cnis" in [x["slug"] for x in d["contratados"]]
        assert "leitura-cnis" not in [x["slug"] for x in d["pendentes"]]
        ctx["contratado"] = (cid, cs)


class TestCumprir:
    def test_tempo_sem_doc_409(self, ctx):
        cid = _cliente(ctx)
        cs = _pasta(ctx, cid)["case_id"]
        r = ctx["s"].post(f"{API}/office/casos/{cs}/cumprir", json={"origem": "tempo"})
        assert r.status_code == 409 and r.json()["detail"]["codigo"] == "SC-01"

    def test_origem_invalida_422_e_caso_404(self, ctx):
        assert ctx["s"].post(f"{API}/office/casos/cs_demo_escritorio/cumprir", json={"origem": "xx"}).status_code == 422
        assert ctx["s"].post(f"{API}/office/casos/case_nao_existe/cumprir", json={"origem": "media"}).status_code == 404

    # tempo sem PPP -> leitura-cnis (contratado vira realizado)
    def test_tempo_cnis_marca_leitura_cnis(self, ctx):
        cid, cs = ctx.get("contratado") or (None, None)
        if not cid:
            pytest.skip("sem contratado")
        _db().casos_periodos.insert_one({"chave": "TEST_iter449", "caso_id": cs, "docs_aplicados": ["cnis:TEST_x"]})
        r = ctx["s"].post(f"{API}/office/casos/{cs}/cumprir", json={"origem": "tempo"})
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["ok"] is True and j["slug"] == "leitura-cnis" and j.get("englobados") == []
        d = ctx["s"].get(f"{API}/office/clientes/{cid}/servicos").json()
        assert "leitura-cnis" in [x["slug"] for x in d["realizados"]]
        assert "leitura-cnis" not in [x["slug"] for x in d["contratados"]]
        assert _db().servicos_cliente.count_documents({"office_id": OF, "client_id": cid, "status": "contratado"}) == 0

    # tempo com PPP lido -> leitura-cnis-ppp; repetir -> ja true sem nova cobrança; media -> simulacao (engloba)
    def test_tempo_ppp_media_e_repeticao(self, ctx):
        cid = _cliente(ctx)
        cs = _pasta(ctx, cid)["case_id"]
        db = _db()
        did = f"ocd_TEST_{uuid.uuid4().hex[:8]}"
        db.office_client_docs.insert_one({"doc_id": did, "office_id": OF, "client_id": cid, "kind": "ppp", "filename": "TEST_ppp.pdf", "deleted_at": None, "leitura_tempo": {"periodos": []}})
        db.casos_periodos.insert_one({"chave": "TEST_iter449", "caso_id": cs, "docs_aplicados": [did, "cnis:TEST_x"]})  # iter450: media exige CNIS ou salários (SC-03)
        s0 = _saldo(ctx)
        r = ctx["s"].post(f"{API}/office/casos/{cs}/cumprir", json={"origem": "tempo"})
        assert r.status_code == 200, r.text
        j = r.json()
        assert j["slug"] == "leitura-cnis-ppp" and j["englobados"] == ["leitura-cnis"] and not j.get("ja")
        s1 = _saldo(ctx)
        print(f"saldo {s0} -> {s1}; creditos {j.get('creditos')}")
        r2 = ctx["s"].post(f"{API}/office/casos/{cs}/cumprir", json={"origem": "tempo"}).json()
        assert r2 == {"ok": True, "slug": "leitura-cnis-ppp", "ja": True}
        assert _saldo(ctx) == s1
        real = [x["slug"] for x in ctx["s"].get(f"{API}/office/clientes/{cid}/servicos").json()["realizados"]]
        assert "leitura-cnis-ppp" in real and "leitura-cnis" in real
        m = ctx["s"].post(f"{API}/office/casos/{cs}/cumprir", json={"origem": "media"}).json()
        assert m["slug"] == "simulacao-aposentadoria" and set(m["englobados"]) == {"leitura-cnis-ppp", "leitura-cnis"}
        m2 = ctx["s"].post(f"{API}/office/casos/{cs}/cumprir", json={"origem": "media"}).json()
        assert m2.get("ja") is True
        real = [x["slug"] for x in ctx["s"].get(f"{API}/office/clientes/{cid}/servicos").json()["realizados"]]
        assert {"simulacao-aposentadoria", "leitura-cnis-ppp", "leitura-cnis"} <= set(real)


class TestDocumentos:
    # aba Documentos: agrupado por cliente, url de download com ?token=
    def test_documentos_busca_e_download(self, ctx):
        cid = _cliente(ctx, "TEST_iter449docs")
        r = ctx["s"].post(f"{API}/office/clients/{cid}/docs", files={"file": ("TEST_doc449.pdf", PDF, "application/pdf")}, data={"kind": "cnis"})
        assert r.status_code == 200, r.text
        did = r.json()["doc_id"]
        d = ctx["s"].get(f"{API}/office/documentos", params={"q": "TEST_iter449docs"}).json()
        g = next((x for x in d["clientes"] if x["client_id"] == cid), None)
        assert g and g["cliente"].startswith("TEST_iter449docs")
        doc = next(x for x in g["docs"] if x["doc_id"] == did)
        assert doc["url"] == f"/office/clients/{cid}/docs/{did}" and doc["arquivo"] == "TEST_doc449.pdf" and doc["tipo"]
        assert d["total"] >= 1
        dl = requests.get(f"{API}{doc['url']}", params={"token": ctx["tok"]})
        assert dl.status_code == 200 and dl.content[:4] == b"%PDF"
        assert requests.get(f"{API}{doc['url']}").status_code in (401, 403)
        for q in ("test_iter449docs", "TEST_DOC449", "Cnis"):  # busca sem diferenciar maiúsculas e pelo tipo
            got = ctx["s"].get(f"{API}/office/documentos", params={"q": q}).json()
            assert any(x["doc_id"] == did for g_ in got["clientes"] for x in g_["docs"]), q
        vazio = ctx["s"].get(f"{API}/office/documentos", params={"q": "zzz_nada_449_xyz"}).json()
        assert vazio == {"clientes": [], "total": 0}

    def test_documentos_sem_q_lista_demo(self, ctx):
        d = ctx["s"].get(f"{API}/office/documentos").json()
        assert isinstance(d["clientes"], list) and d["total"] == sum(len(g["docs"]) for g in d["clientes"])
