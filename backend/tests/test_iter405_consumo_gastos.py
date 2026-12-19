"""iter405: contas de consumo recorrentes (/office/fornecedores/contas-consumo) + gastos por categoria (/office/gastos). Requer /tmp/iter336.json."""
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(__file__))
from test_iter404_consumo_resumo_wa import conta_consumo  # noqa: E402

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE_URL = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
API = f"{BASE_URL}/api"
CFG = json.load(open('/tmp/iter336.json'))
OID = CFG['owner']['office_id']
OWN = {"Authorization": f"Bearer {CFG['owner']['token']}"}
APO = {"Authorization": f"Bearer {CFG['apoio']['token']}"}
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
CATS = ["fornecedores", "contas_consumo", "salarios", "impostos", "outras"]
LINHA = conta_consumo(15780)


def mais_um_mes(iso):
    import calendar
    a, m, d = int(iso[:4]), int(iso[5:7]), int(iso[8:10])
    a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return date(a, m, min(d, calendar.monthrange(a, m)[1])).isoformat()


@pytest.fixture(scope="module")
def forn():
    r = requests.post(f"{API}/office/fornecedores", headers=OWN, json={"nome": "TEST_Equatorial Luz", "documento": ""}, timeout=30)
    assert r.status_code == 200, r.text
    f = r.json()
    venc = (date.today() - timedelta(days=27)).isoformat()
    db.forn_pagamentos.insert_one({"office_id": OID, "pag_id": "fp_TEST405a", "forn_id": f["forn_id"], "fornecedor": f["nome"], "descricao": "Conta de consumo", "valor": 150.0,
                                   "vencimento": venc, "status": "pago", "pago_em": venc, "linha": LINHA, "consumo": True, "lanc_id": "lc_TEST405a", "forma": "BOLETO", "recorrente": False})
    db.gestao_lanc.insert_one({"office_id": OID, "lanc_id": "lc_TEST405a", "eid": "principal", "tipo": "pagar", "descricao": "TEST_Equatorial", "valor": 150.0, "categoria": "contas_consumo",
                               "pago_em": venc, "origem": "fornecedor", "removido_em": None, "vencimento": venc})
    db.gestao_lanc.insert_one({"office_id": OID, "lanc_id": "lc_TEST405b", "eid": "principal", "tipo": "pagar", "descricao": "TEST_Aluguel", "valor": 1000.0, "categoria": "aluguel",
                               "pago_em": date.today().isoformat(), "removido_em": None, "vencimento": date.today().isoformat()})
    return {**f, "venc": venc}


# contas-consumo: acesso
class TestContasConsumoAcesso:
    def test_apoio_403(self):
        assert requests.get(f"{API}/office/fornecedores/contas-consumo", headers=APO, timeout=30).status_code == 403

    def test_sem_auth_401(self):
        assert requests.get(f"{API}/office/fornecedores/contas-consumo", timeout=30).status_code in (401, 403)


# contas-consumo: estados aguardando_foto -> lancada (via POST pagamento real)
class TestContasConsumoFluxo:
    def test_aguardando_foto(self, forn):
        r = requests.get(f"{API}/office/fornecedores/contas-consumo", headers=OWN, timeout=30)
        assert r.status_code == 200, r.text
        cs = [c for c in r.json()["contas"] if c["forn_id"] == forn["forn_id"]]
        assert len(cs) == 1
        c = cs[0]
        for k in ("forn_id", "fornecedor", "ultima", "media", "proxima", "dias", "estado", "lancada"):
            assert k in c
        assert c["estado"] == "aguardando_foto" and c["lancada"] is None
        assert c["proxima"] == mais_um_mes(forn["venc"])
        assert c["ultima"]["valor"] == 150.0 and c["media"] == 150.0
        assert 0 <= c["dias"] <= 7

    def test_post_pagamento_consumo_e_lancada(self, forn):
        prox = mais_um_mes(forn["venc"])
        r = requests.post(f"{API}/office/fornecedores/{forn['forn_id']}/pagamentos", headers=OWN,
                          json={"descricao": "TEST_Conta de consumo", "valor": 157.80, "vencimento": prox, "forma": "BOLETO", "linha": LINHA}, timeout=30)
        assert r.status_code == 200, r.text
        p = r.json()
        assert p["consumo"] is True and p["linha"] == LINHA
        lanc = db.gestao_lanc.find_one({"lanc_id": p["lanc_id"]})
        assert lanc and lanc["categoria"] == "contas_consumo" and lanc["origem"] == "fornecedor"
        c = [c for c in requests.get(f"{API}/office/fornecedores/contas-consumo", headers=OWN, timeout=30).json()["contas"] if c["forn_id"] == forn["forn_id"]][0]
        assert c["estado"] == "lancada" and c["lancada"]["pag_id"] == p["pag_id"] and c["lancada"]["valor"] == 157.80
        # deixa o card em aguardando_foto para o teste de UI
        db.forn_pagamentos.update_one({"pag_id": p["pag_id"]}, {"$set": {"status": "cancelado"}})

    def test_boleto_47_nao_consumo(self, forn):
        r = requests.post(f"{API}/office/fornecedores/{forn['forn_id']}/pagamentos", headers=OWN,
                          json={"descricao": "TEST_x", "valor": 10, "vencimento": date.today().isoformat(), "forma": "BOLETO", "linha": "8" * 47}, timeout=30)
        assert r.status_code == 422  # linha inválida rejeitada


# gastos por categoria
class TestGastos:
    def test_estrutura_e_totais(self, forn):
        ano = date.today().year
        r = requests.get(f"{API}/office/gastos", headers=OWN, params={"ano": ano}, timeout=30)
        assert r.status_code == 200, r.text
        g = r.json()
        assert g["ano"] == ano and len(g["meses"]) == 12
        for i, m in enumerate(g["meses"]):
            assert m["mes"] == f"{ano}-{i + 1:02d}"
            assert all(isinstance(m[c], (int, float)) for c in CATS)
        assert set(g["totais"]) == set(CATS)
        for c in CATS:
            assert abs(g["totais"][c] - sum(m[c] for m in g["meses"])) < 0.01
        assert abs(g["total"] - sum(g["totais"].values())) < 0.01
        assert "media_mensal" in g
        # sem contagem dupla: contas_consumo do mês do vencimento antigo = 150, não 300
        if forn["venc"][:4] == str(ano):
            assert g["meses"][int(forn["venc"][5:7]) - 1]["contas_consumo"] == 150.0
        assert g["meses"][date.today().month - 1]["outras"] >= 1000.0

    @pytest.mark.parametrize("ano", [1999, 2101])
    def test_ano_fora_422(self, ano):
        assert requests.get(f"{API}/office/gastos", headers=OWN, params={"ano": ano}, timeout=30).status_code == 422

    def test_sem_ano_422(self):
        assert requests.get(f"{API}/office/gastos", headers=OWN, timeout=30).status_code == 422

    def test_apoio_403(self):
        assert requests.get(f"{API}/office/gastos", headers=APO, params={"ano": 2026}, timeout=30).status_code == 403

    def test_ano_vazio(self):
        g = requests.get(f"{API}/office/gastos", headers=OWN, params={"ano": 2030}, timeout=30).json()
        assert g["total"] == 0 and g["media_mensal"] == 0
