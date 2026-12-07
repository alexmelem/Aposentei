"""Iter 175: folha como adicional (R$ 100/mês), documentos Receita/contábil, envio ao cliente, folha recorrente e férias vencendo."""
import os
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_iter173_folha import BASE, _office, seed  # noqa: E402

S = {}


@pytest.fixture(scope="module", autouse=True)
def setup():
    S["c"] = _office("contabil")
    S["sem"] = _office("contabil")
    seed.db.subscriptions.update_one({"office_id": S["sem"]["oid"]}, {"$unset": {"folha": 1}})
    yield
    for o in (S["c"], S["sem"]):
        for col in ("folha_empresas", "folha_funcionarios", "folha_competencias", "folha_links", "subscriptions", "offices", "office_members", "credit_grants", "cobranca_avisos"):
            seed.db[col].delete_many({"office_id": o["oid"]})
        seed.db.users.delete_many({"user_id": o["uid"]})


def H(k="c"):
    return S[k]["h"]


def test_sem_adicional_402():
    r = requests.get(f"{BASE}/folha/painel", headers=H("sem"), timeout=30)
    assert r.status_code == 402 and r.json()["detail"] == "folha_adicional"


def test_catalogo_adicional():
    it = [x for x in requests.get(f"{BASE}/catalogo", params={"perfil": "contabil"}, timeout=30).json()["itens"] if x["slug"] == "folha-pagamento"][0]
    assert it["adicional_mensal"] == 100.0


def test_fluxo_completo():
    e = requests.post(f"{BASE}/folha/empresas", json={"razao": "TEST_ Padaria", "cnpj": "12345678000199", "regime": "geral", "rat_pct": 2}, headers=H(), timeout=30).json()
    S["eid"] = eid = e["empresa_id"]
    adm = (date.today() - timedelta(days=700)).isoformat()
    f = requests.post(f"{BASE}/folha/empresas/{eid}/funcionarios", json={"nome": "TEST_ Ana", "admissao": adm, "salario": 3000, "email": "ana_test@example.com"}, headers=H(), timeout=30).json()
    fid = f["func_id"]
    url = f"{BASE}/folha/empresas/{eid}/competencias/2026-10"
    assert requests.put(url, json={"lancamentos": {fid: {"he50": 5, "outros_descontos": 50, "outros_proventos": 100}}}, headers=H(), timeout=30).status_code == 200
    for st in ("conferida", "fechada"):
        assert requests.post(f"{url}/status", params={"status": st}, headers=H(), timeout=30).status_code == 200
    for t in ("receita", "contabil"):
        r = requests.get(f"{url}/pdf/{t}", params={"token": S["c"]["tok"]}, timeout=30)
        assert r.status_code == 200 and r.content[:4] == b"%PDF", t
    r = requests.get(f"{url}/pdf/contabil_csv", params={"token": S["c"]["tok"]}, timeout=30)
    assert r.status_code == 200 and "Conta débito" in r.text and "Salários a pagar" in r.text
    # folha recorrente: novembro abre com os fixos de outubro; variável (he50) só como sugestão
    n = requests.get(f"{BASE}/folha/empresas/{eid}/competencias/2026-11", headers=H(), timeout=30).json()
    assert n["lancamentos"][fid] == {"outros_proventos": 100, "outros_descontos": 50}, n["lancamentos"]
    assert n["sugestao"][fid]["he50"] == 5 and n["copiado_de"] == "2026-10"
    # envio sem e-mail da empresa
    r = requests.post(f"{url}/enviar", json={}, headers=H(), timeout=30)
    assert r.status_code == 400 and r.json()["detail"] == "empresa_sem_email"
    r = requests.post(f"{BASE}/folha/empresas/{eid}/competencias/2026-11/enviar", json={"email": "x@example.com"}, headers=H(), timeout=30)
    assert r.status_code == 409


def test_ferias_alerta():
    eid = S["eid"]
    adm = (date.today() - timedelta(days=700)).isoformat()  # 1º período vencido; limite em ~30 dias
    requests.post(f"{BASE}/folha/empresas/{eid}/funcionarios", json={"nome": "TEST_ Beto", "admissao": adm, "salario": 2500}, headers=H(), timeout=30)
    d = requests.get(f"{BASE}/folha/painel", headers=H(), timeout=30).json()
    nomes = [a["nome"] for a in d["ferias"]]
    assert "TEST_ Beto" in nomes and all(a["dias_para_limite"] <= 60 for a in d["ferias"])


def test_pedido_folha_exige_recorrente():
    seed.db.subscriptions.update_one({"office_id": S["sem"]["oid"]}, {"$set": {"ilimitado": False}})
    r = requests.post(f"{BASE}/office/billing/orders", json={"folha": True, "forma": "PIX"}, headers={**H("sem"), "X-Office-Id": S["sem"]["oid"]}, timeout=30)
    assert r.status_code == 400 and r.json()["detail"] == "folha_exige_recorrente", r.text
