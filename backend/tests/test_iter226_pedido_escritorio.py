# Iter226: serviço do escritório "requerimento-beneficio-cliente" (catálogo, trava, esquema do motor, prefill da ficha e cálculo).
import json, os, sys
import pytest, requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, "/app/backend")
sys.path.insert(0, "/app/backend/tests")
load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SLUG = "requerimento-beneficio-cliente"
from test_iter222_ficha_cliente import OWNER, _cnis_pdf, _up  # noqa: E402


@pytest.fixture(scope="module")
def s():
    ses = requests.Session()
    r = ses.post(f"{BASE_URL}/api/auth/login", json=OWNER, timeout=20)
    if r.status_code != 200:
        pytest.skip(f"login falhou {r.status_code}")
    ses.headers.update({"Authorization": f"Bearer {r.json().get('session_token') or r.json().get('token')}"})
    return ses


@pytest.fixture(scope="module")
def cid(s):
    r = s.post(f"{BASE_URL}/api/office/clients", json={"name": "TEST_Cliente Pedido iter226", "contact": "x", "situation": "novo"})
    assert r.status_code == 200, r.text
    c = r.json()["client_id"]
    assert _up(s, c, "cnis", _cnis_pdf(), "TEST_cnis.pdf", "application/pdf").status_code == 200
    assert s.post(f"{BASE_URL}/api/office/clients/{c}/cnis/ler", timeout=180).status_code == 200
    yield c
    DB.office_client_docs.delete_many({"client_id": c})
    DB.office_client_cnis.delete_many({"client_id": c})
    DB.office_clients.delete_one({"client_id": c})


# Catálogo: grupo, crédito e não duplicar o serviço do consumidor
class TestCatalogo:
    def test_catalogo_escritorio_grupo_e_credito(self):
        r = requests.get(f"{BASE_URL}/api/catalogo", params={"perfil": "escritorio"}, timeout=20)
        assert r.status_code == 200
        it = next((x for x in r.json()["itens"] if x["slug"] == SLUG), None)
        assert it and it["grupo"] == "Análise e simulação" and int(it["creditos"]) == 1 and "preco" not in json.dumps(list(it.keys()))
        g = next(g for g in r.json()["grupos"] if g["grupo"] == "Análise e simulação")
        assert SLUG in [x["slug"] for x in g["itens"]]

    def test_vitrine_consumidor_para_escritorio_sem_duplicado(self):
        r = requests.get(f"{BASE_URL}/api/catalogo", params={"perfil": "consumidor", "para": "escritorio"}, timeout=20)
        assert r.status_code == 200
        assert "requerimento-beneficio" not in [x["slug"] for x in r.json()["itens"]]


# Espaço do escritório: lista, página e esquema do motor
class TestEspaco:
    def test_servicos_lista(self, s):
        r = s.get(f"{BASE_URL}/api/espaco/servicos")
        assert r.status_code == 200
        it = next((x for x in r.json()["servicos"] if x["slug"] == SLUG), None)
        assert it is not None and it["pode"] is True, it

    def test_pagina(self, s):
        r = s.get(f"{BASE_URL}/api/espaco/servico/{SLUG}/pagina")
        assert r.status_code == 200, r.text
        j = r.json()
        print("pagina:", {k: j.get(k) for k in ("nome", "creditos", "saldo", "motor", "isento")})
        # motores entram em SEM_IA no server (liberado na assinatura): custo efetivo 0, embora o catálogo mostre 1 crédito
        assert j["motor"] is True and j["creditos"] in (0, 1) and j["trava"]["pode"] is True

    def test_esquema_beneficio(self, s):
        r = s.get(f"{BASE_URL}/api/motores/{SLUG}/esquema")
        assert r.status_code == 200, r.text
        campos = {c["id"]: c for c in r.json()["campos"]}
        assert "beneficio" in campos and {"tempo", "idade", "especial"} <= {o["v"] for o in campos["beneficio"]["opcoes"]}


# Ficha -> pedido: dados do CNIS e cálculo do motor (crédito)
class TestPedidoCliente:
    def test_calculo_dados(self, s, cid):
        r = s.get(f"{BASE_URL}/api/office/clients/{cid}/calculo-dados")
        assert r.status_code == 200, r.text
        d = r.json()["dados"]
        assert d.get("tempo_anos") and d.get("nascimento"), d

    def test_motor_calcula(self, s, cid):
        dados = s.get(f"{BASE_URL}/api/office/clients/{cid}/calculo-dados").json()["dados"]
        r = s.post(f"{BASE_URL}/api/office/motores/{SLUG}", json={"dados": {**dados, "beneficio": "tempo", "sexo": "f"}, "case_id": None}, timeout=60)
        print("motor:", r.status_code, r.text[:300])
        if r.status_code == 402:
            pytest.skip("escritório de teste sem créditos (402)")
        assert r.status_code == 200, r.text
        j = r.json()
        assert j.get("rid") and j.get("titulo")
        DB.motor_resultados.delete_one({"rid": j["rid"]}) if j.get("rid") else None
