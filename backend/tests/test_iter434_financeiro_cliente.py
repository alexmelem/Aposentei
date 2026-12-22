# iter434: Ficha do cliente > Financeiro (pendências, quitação + recibo PDF), Financeiro por forma e avisos da Conta Digital
import asyncio
import os
import uuid
from datetime import date, timedelta

import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
CID = "oc_demo_escritorio"
CREATED: list = []


def _db():
    load_dotenv('/app/backend/.env')
    from pymongo import MongoClient
    return MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


@pytest.fixture(scope="module")
def s():
    ss = requests.Session()
    r = ss.post(f"{BASE_URL}/api/auth/senha/entrar", json={"cpf": "52998224725", "senha": "Revisao2026"})
    if r.status_code != 200:
        pytest.skip(f"login demo falhou {r.status_code}")
    ss.headers.update({"Authorization": f"Bearer {r.json()['session_token']}"})
    r = ss.post(f"{BASE_URL}/api/espacos/ativo", json={"office_id": "of_demo_escritorio"})
    assert r.status_code == 200, r.text
    yield ss
    # limpeza: só o que criamos (hard delete por id) + quitações desses ids
    if CREATED:
        d = _db()
        d.gestao_lanc.delete_many({"office_id": "of_demo_escritorio", "lanc_id": {"$in": CREATED}})
        d.office_quitacoes.delete_many({"office_id": "of_demo_escritorio", "lanc_ids": {"$in": CREATED}})


def _novo(s, desc, valor, venc, forma="", pago=False, tipo="receber", cid=CID):
    body = {"tipo": tipo, "descricao": desc, "valor": valor, "vencimento": venc, "forma": forma, "pago": pago}
    if cid:
        body["client_id"] = cid
    r = s.post(f"{BASE_URL}/api/office/gestao/lancamentos", json=body)
    assert r.status_code == 200, r.text
    lid = r.json()["lanc_id"]
    CREATED.append(lid)
    return lid


def _fin(s):
    r = s.get(f"{BASE_URL}/api/office/clients/{CID}/financeiro")
    assert r.status_code == 200, r.text
    return r.json()


hoje = date.today()
ONTEM = (hoje - timedelta(days=5)).isoformat()
FUT = (hoje + timedelta(days=20)).isoformat()


# Financeiro do cliente: KPIs e situação
def test_financeiro_kpis(s):
    base = _fin(s)
    a = _novo(s, "TEST_fin_atrasada", 100.5, ONTEM)
    b = _novo(s, "TEST_fin_aberta", 200, FUT)
    d = _fin(s)
    assert d["cliente"]["nome"] == "Maria da Silva (exemplo)"
    lan = {x["lanc_id"]: x for x in d["lancamentos"]}
    assert lan[a]["situacao"] == "atrasado" and lan[b]["situacao"] == "aberto"
    assert round(d["em_aberto"] - base["em_aberto"], 2) == 300.5
    assert round(d["vencido"] - base["vencido"], 2) == 100.5
    assert d["pendencias"] - base["pendencias"] == 2


def test_financeiro_404_outro_cliente(s):
    r = s.get(f"{BASE_URL}/api/office/clients/oc_TEST_inexistente/financeiro")
    assert r.status_code == 404


def test_quitacao_sem_ids_422(s):
    r = s.post(f"{BASE_URL}/api/office/clients/{CID}/quitacao", json={"lanc_ids": []})
    assert r.status_code == 422
    assert r.json()["detail"]["codigo"] == "FN-08"


def test_quitacao_forma_invalida_422(s):
    r = s.post(f"{BASE_URL}/api/office/clients/{CID}/quitacao", json={"lanc_ids": ["x"], "forma": "cheque"})
    assert r.status_code == 422


# Quitação por ids: marca pago, baixa=quitacao, forma e recibo PDF
def test_quitacao_por_ids_e_pdf(s):
    lid = _novo(s, "TEST_quit_sel", 50, FUT)
    r = s.post(f"{BASE_URL}/api/office/clients/{CID}/quitacao", json={"lanc_ids": [lid], "forma": "pix"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["quitadas"] == 1 and j["recibo_url"].startswith("/api/quitacao/pdf/")
    x = {l["lanc_id"]: l for l in _fin(s)["lancamentos"]}[lid]
    assert x["situacao"] == "pago" and bool(x["pago_em"])
    assert x["baixa"] == "quitacao" and x["forma"] == "pix"
    p = requests.get(f"{BASE_URL}{j['recibo_url']}")
    assert p.status_code == 200
    assert p.headers["content-type"].startswith("application/pdf") and p.content[:4] == b"%PDF"
    q = _db().office_quitacoes.find_one({"office_id": "of_demo_escritorio", "lanc_ids": lid})
    assert q and q["client_id"] == CID
    # de novo: já pago -> 409 FN-09
    r = s.post(f"{BASE_URL}/api/office/clients/{CID}/quitacao", json={"lanc_ids": [lid]})
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "FN-09"


def test_quitacao_id_de_fora_409(s):
    r = s.post(f"{BASE_URL}/api/office/clients/{CID}/quitacao", json={"lanc_ids": ["lc_TEST_naoexiste"]})
    assert r.status_code == 409


def test_pdf_ticket_invalido_401(s):
    r = requests.get(f"{BASE_URL}/api/quitacao/pdf/abc.def.ghi")
    assert r.status_code == 401


# Quitação geral (todas) e depois 409
def test_quitacao_todas(s):
    _novo(s, "TEST_quit_todas1", 10, FUT)
    abertos = [l["lanc_id"] for l in _fin(s)["lancamentos"] if not l["pago_em"]]
    nao_test = [l for l in _fin(s)["lancamentos"] if not l["pago_em"] and not l["descricao"].startswith("TEST_")]
    if nao_test:
        pytest.skip("cliente demo tem contas reais em aberto; não quitar tudo")
    r = s.post(f"{BASE_URL}/api/office/clients/{CID}/quitacao", json={"todas": True, "forma": "dinheiro"})
    assert r.status_code == 200, r.text
    assert r.json()["quitadas"] == len(abertos)
    d = _fin(s)
    assert d["em_aberto"] == 0 and d["pendencias"] == 0
    r = s.post(f"{BASE_URL}/api/office/clients/{CID}/quitacao", json={"todas": True})
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "FN-09"


def test_recibo_link_pagas(s):
    r = s.post(f"{BASE_URL}/api/office/clients/{CID}/quitacao/recibo-link", json={})
    assert r.status_code == 200, r.text
    p = requests.get(f"{BASE_URL}{r.json()['recibo_url']}")
    assert p.status_code == 200 and p.content[:4] == b"%PDF"


# Gestão: por_forma do mês
def test_gestao_por_forma(s):
    _novo(s, "TEST_pf_cartao", 33.3, hoje.isoformat(), forma="credito", pago=True, cid=None)
    _novo(s, "TEST_pf_saida_pix", 12, hoje.isoformat(), forma="pix", pago=True, tipo="pagar", cid=None)
    r = s.get(f"{BASE_URL}/api/office/gestao/financeiro")
    assert r.status_code == 200
    pf = {x["forma"]: x for x in r.json()["por_forma"]}
    assert pf["credito"]["nome"] == "Cartão de crédito" and pf["credito"]["entradas"] >= 33.3
    assert pf["pix"]["saidas"] >= 12 and pf["pix"]["nome"] == "Pix"
    assert "dinheiro" in pf  # quitação "todas" com forma dinheiro
    v = list(r.json()["por_forma"])
    assert v == sorted(v, key=lambda t: -(t["entradas"] + t["saidas"]))


def test_sem_auth_401():
    r = requests.get(f"{BASE_URL}/api/office/clients/{CID}/financeiro")
    assert r.status_code in (401, 403)
