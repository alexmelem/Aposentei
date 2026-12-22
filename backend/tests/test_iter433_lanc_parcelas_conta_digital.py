# iter433: Financeiro - lançamentos parcelados em lote (forma/pessoa/parcela) + Conta Digital resumo/documentos sem conta
import os
from datetime import date

import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
CREATED: list = []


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
    for lid in CREATED:  # limpa só o que criamos
        ss.patch(f"{BASE_URL}/api/office/gestao/lancamentos/{lid}", json={"remover": True})


def _fin(s, mes):
    r = s.get(f"{BASE_URL}/api/office/gestao/financeiro", params={"mes": mes})
    assert r.status_code == 200, r.text
    return {x["lanc_id"]: x for x in r.json()["lancamentos"]}


# Parcelado: valor total dividido 333.34/333.33/333.33, meses seguidos, (n/3)
def test_lote_total_dividido(s):
    body = {"tipo": "receber", "descricao": "TEST_parc_total", "valor": 1000, "vencimento": "2027-01-31", "parcelas": 3,
            "valor_e_total": True, "forma": "pix", "pessoa": "TEST_Fulano"}
    r = s.post(f"{BASE_URL}/api/office/gestao/lancamentos", json=body)
    assert r.status_code == 200, r.text
    d = r.json()
    ids = d["lanc_ids"]
    CREATED.extend(ids)
    assert len(ids) == 3 and d["lanc_id"] == ids[0] and d["grupo"].startswith("pc_")
    esperados = [("2027-01", "2027-01-31", 333.34), ("2027-02", "2027-02-28", 333.33), ("2027-03", "2027-03-31", 333.33)]
    for i, (mes, venc, val) in enumerate(esperados):
        x = _fin(s, mes)[ids[i]]
        assert x["valor"] == val
        assert x["vencimento"] == venc
        assert x["descricao"] == f"TEST_parc_total ({i + 1}/3)"
        assert x["forma"] == "pix" and x["pessoa"] == "TEST_Fulano"
        assert x["parcela"]["n"] == i + 1 and x["parcela"]["de"] == 3 and x["parcela"]["grupo"] == d["grupo"]


# Parcelado: valor por parcela (3 x valor)
def test_lote_valor_por_parcela(s):
    body = {"tipo": "pagar", "descricao": "TEST_parc_cada", "valor": 250.5, "vencimento": "2027-01-15", "parcelas": 3,
            "valor_e_total": False, "forma": "credito", "pessoa": "TEST_Loja"}
    r = s.post(f"{BASE_URL}/api/office/gestao/lancamentos", json=body)
    assert r.status_code == 200, r.text
    ids = r.json()["lanc_ids"]
    CREATED.extend(ids)
    for i, mes in enumerate(["2027-01", "2027-02", "2027-03"]):
        x = _fin(s, mes)[ids[i]]
        assert x["valor"] == 250.5 and x["vencimento"] == f"{mes}-15" and x["forma"] == "credito" and x["tipo"] == "pagar"


# forma inválida -> 422
def test_forma_invalida(s):
    r = s.post(f"{BASE_URL}/api/office/gestao/lancamentos", json={"tipo": "receber", "descricao": "TEST_bad", "valor": 10,
                                                                 "vencimento": "2027-01-10", "forma": "cheque"})
    assert r.status_code == 422


# parcelas fora do limite -> 422
@pytest.mark.parametrize("p", [0, 121])
def test_parcelas_limite(s, p):
    r = s.post(f"{BASE_URL}/api/office/gestao/lancamentos", json={"tipo": "receber", "descricao": "TEST_bad", "valor": 10,
                                                                 "vencimento": "2027-01-10", "parcelas": p})
    assert r.status_code == 422


# parcelas=1 mantém o comportamento antigo (só lanc_id, sem parcela, descrição intacta)
def test_parcela_unica(s):
    r = s.post(f"{BASE_URL}/api/office/gestao/lancamentos", json={"tipo": "receber", "descricao": "TEST_unica", "valor": 99.9,
                                                                 "vencimento": "2027-01-20", "forma": "boleto", "pessoa": "TEST_P"})
    assert r.status_code == 200, r.text
    d = r.json()
    assert set(d.keys()) == {"lanc_id"}
    CREATED.append(d["lanc_id"])
    x = _fin(s, "2027-01")[d["lanc_id"]]
    assert x["descricao"] == "TEST_unica" and x["valor"] == 99.9 and x["parcela"] is None and x["forma"] == "boleto" and x["pessoa"] == "TEST_P"


# vencimento dia 31 em fim de ano + 12 parcelas: meses curtos e virada do ano
def test_lote_dia31_virada(s):
    r = s.post(f"{BASE_URL}/api/office/gestao/lancamentos", json={"tipo": "receber", "descricao": "TEST_parc_31", "valor": 100,
                                                                 "vencimento": "2027-12-31", "parcelas": 3, "valor_e_total": True})
    assert r.status_code == 200, r.text
    ids = r.json()["lanc_ids"]
    CREATED.extend(ids)
    assert _fin(s, "2028-02")[ids[2]]["vencimento"] == "2028-02-29"  # bissexto
    assert _fin(s, "2028-01")[ids[1]]["vencimento"] == "2028-01-31"
    assert _fin(s, "2027-12")[ids[0]]["valor"] == 33.34


# borda: valor total menor que 1 centavo por parcela -> não deve dar 500 nem criar parcela parcial
def test_lote_valor_pequeno(s):
    r = s.post(f"{BASE_URL}/api/office/gestao/lancamentos", json={"tipo": "receber", "descricao": "TEST_parc_peq", "valor": 0.02,
                                                                 "vencimento": "2027-05-10", "parcelas": 3, "valor_e_total": True})
    if r.status_code == 200:
        CREATED.extend(r.json()["lanc_ids"])
    leftover = [x for x in _fin(s, "2027-05").values() if x["descricao"].startswith("TEST_parc_peq")]
    for x in leftover:
        if x["lanc_id"] not in CREATED:
            CREATED.append(x["lanc_id"])
    assert r.status_code in (400, 422), f"status {r.status_code}: {r.text[:200]} parciais={len(leftover)}"


# Conta Digital: resumo sem conta aberta
def test_cd_resumo_sem_conta(s):
    r = s.get(f"{BASE_URL}/api/office/conta-digital/resumo")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["aberta"] is False and isinstance(d["dono"], bool)


# Conta Digital: envio de documento sem conta -> 404 CD-09
def test_cd_documento_sem_conta(s):
    r = s.post(f"{BASE_URL}/api/office/conta-digital/documentos/grp_x",
               files={"file": ("a.pdf", b"%PDF-1.4 test", "application/pdf")}, headers={"Content-Type": None})
    assert r.status_code == 404, r.text
    assert r.json()["detail"]["codigo"] == "CD-09"


# sem login -> 401
def test_sem_login():
    assert requests.get(f"{BASE_URL}/api/office/conta-digital/resumo").status_code == 401
    assert requests.post(f"{BASE_URL}/api/office/gestao/lancamentos", json={}).status_code in (401, 422)
