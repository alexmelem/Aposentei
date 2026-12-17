# Iter330: retest das correções da iter329 — decimais (via API), idoso padrão, cenário "parar" sem salários, R$ BR, BP-03 datas futuras
import json
import os
import re
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
ST = json.load(open("/tmp/ui_iter327.json"))
H_CONS = {"Authorization": f"Bearer {ST['cons']['token']}"}
H_ESC = {"Authorization": f"Bearer {ST['esc']['token']}", "X-Office-Id": ST["esc"]["office_id"]}
ESC_CASE = ST["esc"]["case_id"]
PER = {"modo": "periodos", "nascimento": "1968-05-10", "sexo": "M",
       "periodos": [{"pid": "p1", "inicio": "1990-01-01", "fim": "2026-11-30", "empresa": "TEST_Empresa", "tipo": "comum"}]}
HOJE_BR = datetime.now(ZoneInfo("America/Sao_Paulo")).date()
FUT = (HOJE_BR + timedelta(days=40)).isoformat()


# ---- MEDIUM: caso BPC novo -> requisito de idade (idoso é o padrão)
def test_bpc_novo_idoso_padrao():
    r = requests.get(f"{API}/casos/{ESC_CASE}/bpc", headers=H_ESC, timeout=30)
    assert r.status_code == 200, r.text
    req = r.json()["avaliacao"]["requisitos"]
    assert req[0]["id"] == "idade" and req[0]["titulo"] == "Idade de 65 anos ou mais", req[0]
    assert req[0]["status"] == "informar"


# ---- LOW: BP-03 datas futuras
def test_bp03_nascimento_futuro():
    r = requests.put(f"{API}/casos/meu-caso/bpc", headers=H_CONS, json={"nascimento": FUT}, timeout=30)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "BP-03", r.text


def test_bp03_cadunico_futuro():
    r = requests.put(f"{API}/casos/meu-caso/bpc", headers=H_CONS, json={"cadunico": {"inscrito": True, "atualizado_em": FUT}}, timeout=30)
    assert r.status_code == 422 and r.json()["detail"]["codigo"] == "BP-03", r.text


def test_bp03_hoje_ok():
    r = requests.put(f"{API}/casos/meu-caso/bpc", headers=H_CONS, json={"nascimento": "1955-01-01", "cadunico": {"inscrito": True, "atualizado_em": HOJE_BR.isoformat()}}, timeout=30)
    assert r.status_code == 200, r.text


# ---- HIGH 1 (lado API) + LOW: decimais persistem e textos em R$ BR
def test_bpc_decimais_e_brl():
    b = {"nascimento": "1955-01-01", "condicao": "idoso", "cadunico": {"inscrito": True, "atualizado_em": "2026-06-01"},
         "gastos": [{"categoria": "remedio", "descricao": "TEST_insulina", "valor": 1234.56, "sus": False}],
         "familia": {"own_income": 0, "members": [{"name": "TEST_Esposa", "relation": "conjuge", "civil": "casado", "income": 1300.5}]}}
    r = requests.put(f"{API}/casos/meu-caso/bpc", headers=H_CONS, json=b, timeout=30)
    assert r.status_code == 200, r.text
    g = requests.get(f"{API}/casos/meu-caso/bpc", headers=H_CONS, timeout=30).json()
    assert g["familia_in"]["members"][0]["income"] == 1300.5
    assert g["dados"]["gastos"][0]["valor"] == 1234.56
    av = g["avaliacao"]
    txt = " ".join(x["texto"] for x in av["requisitos"]) + " " + av["relatorio_social"]
    print(av["relatorio_social"])
    assert "R$ 1.234,56" in txt and "R$ 1.300,50" in av["relatorio_social"]
    assert not re.search(r"R\$ \d+\.\d{2}\b", txt), txt  # nada em formato 648.40


def test_bpc_pdf_ok():
    r = requests.post(f"{API}/casos/meu-caso/bpc/relatorio-link", headers=H_CONS, timeout=30)
    p = requests.get(f"{API.rsplit('/api', 1)[0]}{r.json()['url']}", timeout=60)
    assert p.status_code == 200 and p.content[:4] == b"%PDF"
    open("/tmp/bpc_iter330.pdf", "wb").write(p.content)


# ---- MEDIUM: cenário "parar" sem salários mostra valores e 1ª aposentadoria
def test_parar_sem_salarios():
    r = requests.put(f"{API}/casos/{ESC_CASE}/periodos", headers=H_ESC, json=PER, timeout=60)
    assert r.status_code == 200, r.text
    d = requests.get(f"{API}/casos/{ESC_CASE}/planejamento", headers=H_ESC, timeout=90).json()
    assert d.get("sem_salarios") is True, d.get("sem_salarios")
    parar = d["resultados"][0]
    print([(g["regra"], g["data"], g["valor"]) for g in parar["regras"]])
    assert parar["categoria"] == "parar" and parar["regras"]
    assert parar["primeira"] is not None and parar["primeira"]["valor"] >= d["piso"]
    assert all(g["valor"] is None or g["valor"] >= d["piso"] for g in parar["regras"])
    assert parar["primeira"]["ordem"] == min(g["ordem"] for g in parar["regras"] if g["valor"])


# ---- Regressão: salvar cenário com decimais e PDF do planejamento
def test_plan_salario_decimal_e_pdf():
    cs = [{"id": "c1", "nome": "TEST_Ind", "categoria": "individual", "salario": 3000.75}]
    r = requests.put(f"{API}/casos/{ESC_CASE}/planejamento", headers=H_ESC, json={"cenarios": cs}, timeout=90)
    assert r.status_code == 200, r.text
    g = requests.get(f"{API}/casos/{ESC_CASE}/planejamento", headers=H_ESC, timeout=90).json()
    assert g["cenarios_cfg"][0]["salario"] == 3000.75 and g["resultados"][0]["base"] == 3000.75
    r = requests.post(f"{API}/casos/{ESC_CASE}/planejamento/relatorio-link", headers=H_ESC, timeout=30)
    p = requests.get(f"{API.rsplit('/api', 1)[0]}{r.json()['url']}", timeout=90)
    assert p.status_code == 200 and p.content[:4] == b"%PDF"
