# Cobrança dos clientes cadastrados (dez/2026): /api/office/cobrancas* e webhook da conta própria.
# Requer: python3 tests/ui_setup_iter336_apoio.py setup (tokens em /tmp/iter336.json). Nada chega ao Asaas de produção.
import json
import os
import sys
from datetime import date, timedelta

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE_URL = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/")
API = BASE_URL + "/api"
mdb = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

try:
    ST = json.load(open("/tmp/iter336.json"))
except Exception:
    ST = None

AMANHA = (date.today() + timedelta(days=2)).isoformat()


def H(k):
    return {"Authorization": f"Bearer {ST[k]['token']}"}


@pytest.fixture(scope="module")
def ctx():
    if not ST:
        pytest.skip("rode ui_setup_iter336_apoio.py setup")
    oid = ST["owner"]["office_id"]
    com = requests.post(f"{API}/office/clients", headers=H("owner"), json={"name": "TEST_Cob Com CPF", "cpf": "52998224725"}, timeout=30)
    sem = requests.post(f"{API}/office/clients", headers=H("owner"), json={"name": "TEST_Cob Sem CPF"}, timeout=30)
    assert com.status_code == 200 and sem.status_code == 200, (com.text, sem.text)
    d = {"oid": oid, "com": com.json()["client_id"], "sem": sem.json()["client_id"]}
    # POST /office/clients não aceita cpf; grava direto no cliente TEST_ criado aqui
    mdb.office_clients.update_one({"office_id": oid, "client_id": d["com"]}, {"$set": {"cpf": "52998224725"}})
    yield d
    mdb.offices.update_one({"office_id": oid}, {"$unset": {"fin_asaas": ""}})
    mdb.baas_transacoes.delete_many({"office_id": oid})
    mdb.cob_assinaturas.delete_many({"office_id": oid})


def body(cid, **kw):
    b = {"client_id": cid, "conta": "propria", "tipo": "avulsa", "forma": "PIX", "valor": 50, "vencimento": AMANHA, "parcelas": 1, "descricao": "TEST_", "cpfCnpj": ""}
    b.update(kw)
    return b


def cod(r):
    d = r.json().get("detail")
    return d.get("codigo") if isinstance(d, dict) else d


# opções: auth e papel
def test_opcoes_sem_login():
    assert requests.get(f"{API}/office/cobrancas/opcoes", timeout=30).status_code == 401


def test_opcoes_apoio_403(ctx):
    assert requests.get(f"{API}/office/cobrancas/opcoes", headers=H("apoio"), timeout=30).status_code == 403


def test_opcoes_dono_sem_contas(ctx):
    r = requests.get(f"{API}/office/cobrancas/opcoes", headers=H("owner"), timeout=30)
    assert r.status_code == 200
    j = r.json()
    assert j["digital"] is False and j["propria"] is False and j["propria_sandbox"] is False
    assert isinstance(j["taxa_pct"], (int, float))


# criação: validações
def test_criar_apoio_403(ctx):
    assert requests.post(f"{API}/office/cobrancas", headers=H("apoio"), json=body(ctx["com"]), timeout=30).status_code == 403


def test_criar_cliente_outro_escritorio_cb03(ctx):
    r = requests.post(f"{API}/office/cobrancas", headers=H("owner"), json=body(ST["outro"]["client_id"]), timeout=30)
    assert r.status_code == 404 and cod(r) == "CB-03"


def test_criar_cliente_inexistente_cb03(ctx):
    r = requests.post(f"{API}/office/cobrancas", headers=H("owner"), json=body("oc_naoexiste123"), timeout=30)
    assert r.status_code == 404 and cod(r) == "CB-03"


def test_vencimento_passado_cd12(ctx):
    r = requests.post(f"{API}/office/cobrancas", headers=H("owner"), json=body(ctx["com"], vencimento=(date.today() - timedelta(days=2)).isoformat()), timeout=30)
    assert r.status_code == 422 and cod(r) == "CD-12"


def test_parcelada_parcelas_menor_2_cb04(ctx):
    r = requests.post(f"{API}/office/cobrancas", headers=H("owner"), json=body(ctx["com"], tipo="parcelada", parcelas=1, valor=100), timeout=30)
    assert r.status_code == 422 and cod(r) == "CB-04"


def test_parcelada_parcela_menor_5_cb04(ctx):
    r = requests.post(f"{API}/office/cobrancas", headers=H("owner"), json=body(ctx["com"], tipo="parcelada", parcelas=3, valor=12), timeout=30)
    assert r.status_code == 422 and cod(r) == "CB-04"


def test_valor_menor_5_pydantic(ctx):
    r = requests.post(f"{API}/office/cobrancas", headers=H("owner"), json=body(ctx["com"], valor=4.99), timeout=30)
    assert r.status_code == 422


def test_cliente_sem_cpf_cd18(ctx):
    r = requests.post(f"{API}/office/cobrancas", headers=H("owner"), json=body(ctx["sem"]), timeout=30)
    assert r.status_code == 422 and cod(r) == "CD-18"


def test_propria_sem_conta_cb01(ctx):
    r = requests.post(f"{API}/office/cobrancas", headers=H("owner"), json=body(ctx["com"], conta="propria"), timeout=30)
    assert r.status_code == 404 and cod(r) == "CB-01"


def test_digital_sem_conta_cd09(ctx):
    r = requests.post(f"{API}/office/cobrancas", headers=H("owner"), json=body(ctx["com"], conta="digital"), timeout=30)
    assert r.status_code == 404 and cod(r) == "CD-09"


def test_sem_cpf_mas_doc_informado_passa_validacao(ctx):
    r = requests.post(f"{API}/office/cobrancas", headers=H("owner"), json=body(ctx["sem"], cpfCnpj="529.982.247-25"), timeout=30)
    assert r.status_code == 404 and cod(r) == "CB-01"


# listagem e cancelamentos
def test_listar_dono_vazio(ctx):
    r = requests.get(f"{API}/office/cobrancas", headers=H("owner"), params={"client_id": ctx["com"]}, timeout=30)
    assert r.status_code == 200 and r.json() == {"cobrancas": [], "assinaturas": []}


def test_listar_cliente_outro_escritorio_404(ctx):
    r = requests.get(f"{API}/office/cobrancas", headers=H("owner"), params={"client_id": ST["outro"]["client_id"]}, timeout=30)
    assert r.status_code == 404


def test_cancelar_inexistente_404(ctx):
    assert requests.delete(f"{API}/office/cobrancas/pay_naoexiste", headers=H("owner"), timeout=30).status_code == 404


def test_cancelar_assinatura_inexistente_cb06(ctx):
    r = requests.delete(f"{API}/office/cobrancas/assinaturas/as_naoexiste", headers=H("owner"), timeout=30)
    assert r.status_code == 404 and cod(r) == "CB-06"


# webhook da conta própria
def test_webhook_propria_sem_token_401(ctx):
    r = requests.post(f"{API}/baas/webhooks/propria/{ctx['oid']}", json={"event": "PAYMENT_RECEIVED", "payment": {"id": "pay_x"}}, timeout=30)
    assert r.status_code == 401


def test_webhook_propria_token_errado_401(ctx):
    sys.path.insert(0, "/app/backend")
    import hashlib
    mdb.offices.update_one({"office_id": ctx["oid"]}, {"$set": {"fin_asaas.wh_hash": hashlib.sha256(b"certo").hexdigest(), "fin_asaas.ambiente": "sandbox"}})
    r = requests.post(f"{API}/baas/webhooks/propria/{ctx['oid']}", headers={"asaas-access-token": "errado"}, json={"event": "PAYMENT_RECEIVED", "payment": {"id": "pay_x"}}, timeout=30)
    assert r.status_code == 401
    ok = requests.post(f"{API}/baas/webhooks/propria/{ctx['oid']}", headers={"asaas-access-token": "certo"}, json={"event": "PAYMENT_RECEIVED", "payment": {"id": "pay_TEST_naoexiste"}}, timeout=30)
    assert ok.status_code == 200 and ok.json().get("received") is True
    mdb.offices.update_one({"office_id": ctx["oid"]}, {"$unset": {"fin_asaas": ""}})


def test_webhook_escritorio_inexistente_401():
    r = requests.post(f"{API}/baas/webhooks/propria/of_naoexiste", headers={"asaas-access-token": "x"}, json={}, timeout=30)
    assert r.status_code == 401
