"""Iter310: Salários de contribuição por caso via URL pública (consumidor TEST_ de /tmp/ui302.json). Rode: python tests/ui_setup_iter302.py antes."""
import json
import os

import pytest
import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/')
U = f"{BASE}/api/casos/meu-caso"


@pytest.fixture(scope="module")
def s():
    tok = json.load(open("/tmp/ui302.json"))["token"]
    x = requests.Session()
    x.headers.update({"Authorization": f"Bearer {tok}", "Content-Type": "application/json"})
    x.put(f"{U}/salarios", json={"itens": [], "regra": "ec103"}, timeout=30)
    r = x.put(f"{U}/periodos", json={"periodos": [{"pid": "p1", "inicio": "2024-01-01", "fim": "2024-06-30", "empresa": "TEST_Alfa"},
                                                   {"pid": "p2", "inicio": "2024-03-01", "fim": "2024-03-31", "empresa": "TEST_Beta"}]}, timeout=30)
    assert r.status_code == 200, r.text
    yield x
    x.put(f"{U}/salarios", json={"itens": [], "regra": "ec103"}, timeout=30)
    x.put(f"{U}/periodos", json={"periodos": []}, timeout=30)


def it(sid, c, v, emp, vin=""):
    return {"sid": sid, "competencia": c, "valor": v, "empresa": emp, "vinculo": vin}


# Auth
def test_sem_token_401():
    assert requests.get(f"{U}/salarios", timeout=30).status_code == 401


# Colar MM/AAAA; valor
def test_colar(s):
    r = s.post(f"{U}/salarios/colar", json={"texto": "01/2024; 7.786,02\n02/2024\t1500\nlixo", "vinculo": "p1", "empresa": "TEST_Alfa"}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["colado"] == {"linhas": 2, "erros": [3]}
    assert sorted(x["valor"] for x in j["itens"]) == [1500.0, 7786.02]
    assert s.post(f"{U}/salarios/colar", json={"texto": "lixo"}, timeout=30).status_code == 422


# Dois vínculos na mesma competência: soma, teto, restituição; regra muda a média
def test_soma_teto_regra(s):
    itens = [it("a1", "03/2024", 5000, "TEST_Alfa", "p1"), it("b1", "03/2024", 5000, "TEST_Beta", "p2"), it("a2", "04/2024", 3000, "TEST_Alfa", "p1"),
             it("a3", "05/2018", 2000, "TEST_Alfa", "")]
    r = s.put(f"{U}/salarios", json={"itens": itens, "regra": "ec103"}, timeout=30)
    assert r.status_code == 200, r.text
    rs = r.json()["resumo"]
    l = {x["competencia"]: x for x in rs["linhas"]}
    assert l["03/2024"]["soma"] == 10000 and l["03/2024"]["acima"] and l["03/2024"]["vinculos"] == 2
    assert rs["restituivel"] > 0 and l["03/2024"]["considerado"] == l["03/2024"]["teto"]
    m100 = rs["media"]
    r2 = s.put(f"{U}/salarios", json={"itens": itens, "regra": "direito_adquirido"}, timeout=30).json()["resumo"]
    assert r2["media"] == 2000 and r2["media"] != m100
    r3 = s.put(f"{U}/salarios", json={"itens": itens, "regra": "rural"}, timeout=30).json()
    assert r3["regra"] == "rural" and r3["resumo"]["regra_texto"].startswith("Rural")
    assert s.get(f"{U}/salarios", timeout=30).json()["regra"] == "rural"  # persistiu


# Lote com reajuste e mínimo
def test_lote(s):
    r = s.post(f"{U}/salarios/lote", json={"de": "11/2022", "ate": "02/2023", "valor": 1000, "empresa": "TEST_Gama", "reajuste_pct": 10, "limitar_minimo": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["lote"]["competencias"] == 4 and [a["ano"] for a in j["lote"]["anos"]] == [2022, 2023]
    v = {x["competencia"]: x["valor"] for x in j["itens"] if x["empresa"] == "TEST_Gama"}
    assert v["11/2022"] == 1212.0 and v["01/2023"] >= 1302.0, v
    bad = s.post(f"{U}/salarios/lote", json={"de": "05/2024", "ate": "01/2024", "valor": 1000}, timeout=30)
    assert bad.status_code == 422 and bad.json()["detail"]["codigo"] == "SC-01"


# Lacunas + preencher mínimo: mês com salário lançado sem vínculo escolhido não pode ser duplicado
def test_lacunas_minimo_nao_duplica(s):
    s.put(f"{U}/salarios", json={"itens": [it("a1", "01/2024", 3000, "TEST_Alfa", "p1"), it("x1", "02/2024", 3000, "", "")], "regra": "ec103"}, timeout=30)
    j = s.get(f"{U}/salarios", timeout=30).json()
    assert j["lacunas"]["total"] >= 5
    p = s.post(f"{U}/salarios/preencher-minimo", timeout=30).json()
    soma = {x["competencia"]: x["soma"] for x in p["resumo"]["linhas"]}
    assert soma["03/2024"] > 1412 * 1.9  # p1 e p2 em 03/2024: dois mínimos
    assert soma["02/2024"] == 3000, f"02/2024 duplicou: {soma['02/2024']} (salário sem vínculo + mínimo)"


# Desconsiderar vínculo vale em salários e no tempo
def test_desconsiderar(s):
    j = s.put(f"{U}/salarios", json={"itens": [it("a1", "01/2024", 3000, "TEST_Alfa", "p1"), it("b1", "03/2024", 2000, "TEST_Beta", "p2")], "regra": "ec103"}, timeout=30).json()
    assert j["resumo"]["media"] == 2500
    j = s.post(f"{U}/salarios/desconsiderar-vinculo", json={"sid": "b1"}, timeout=30).json()
    assert j["resumo"]["media"] == 3000
    per = s.get(f"{U}/periodos", timeout=30).json()
    assert {p["pid"]: bool(p.get("desconsiderar")) for p in per["periodos"]} == {"p1": False, "p2": True}
    j = s.post(f"{U}/salarios/desconsiderar-vinculo", json={"sid": "b1", "desconsiderar": False}, timeout=30).json()
    assert j["resumo"]["media"] == 2500
    assert s.post(f"{U}/salarios/desconsiderar-vinculo", json={"sid": "zzz"}, timeout=30).status_code == 404


# Restaurar origem sem documento não deve apagar o que foi digitado
def test_restaurar_sem_documento(s):
    s.put(f"{U}/salarios", json={"itens": [it("a1", "01/2024", 3000, "TEST_Alfa", "p1")], "regra": "ec103"}, timeout=30)
    r = s.post(f"{U}/salarios/restaurar", timeout=30)  # iter311: sem documento -> 409 SC-06
    assert r.status_code == 409 and r.json()["detail"]["codigo"] == "SC-06", r.text
    assert len(s.get(f"{U}/salarios", timeout=30).json()["itens"]) == 1, "Restaurar origem apagou todos os salários digitados (consumidor sem CNIS)"


# Relatório PDF
def test_pdf(s):
    s.put(f"{U}/salarios", json={"itens": [it("a1", "01/2024", 3000, "TEST_Alfa", "p1")], "regra": "ec103"}, timeout=30)
    u = s.post(f"{U}/salarios/relatorio-link", timeout=30).json()["url"]
    r = requests.get(f"{BASE}{u}", timeout=60)
    assert r.status_code == 200 and r.content[:4] == b"%PDF"
    assert requests.get(f"{BASE}/api/salarios/pdf/xx", timeout=30).status_code == 401
