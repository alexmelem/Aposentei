"""Iter197 (API pública): /conheca retirada (301), páginas legais, sitemap; restituição acima do teto (exigências),
planejamento (PPP digital, vínculo fora do CNIS), conferência de enquadramento (reforma/dividendos), isenção IR (Lei 15.270/2025).
Usa a conta admin (equipe) que dispensa pagamento; apaga só os motor_resultados/lembretes criados (por rid)."""
import os
import re

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
E = {"rids": []}
NORMA = re.compile(r"\((?:[^)]*?)(Lei|LC|EC|Decreto|CTN|IN |Res\.|Portaria|art\.)", re.I)


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    if r.status_code != 200:
        pytest.skip(f"login admin falhou {r.status_code}")
    E["h"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    yield
    for rid in E["rids"]:
        DB.motor_resultados.delete_one({"rid": rid})
        DB.lembretes_planejamento.delete_one({"rid": rid})


def rodar(slug, dados):
    r = requests.post(f"{BASE}/motores/{slug}", json={"dados": dados}, headers=E["h"], timeout=60)
    assert r.status_code == 200, r.text[:300]
    j = r.json()
    if j.get("rid"):
        E["rids"].append(j["rid"])
    return j


def esq(slug):
    r = requests.get(f"{BASE}/motores/{slug}/esquema", headers=E["h"], timeout=30)
    assert r.status_code == 200, r.text[:300]
    return r.json()


# ---- Conheça retirada / páginas legais / sitemap
def test_conheca_redirect():
    r = requests.get(f"{BASE}/conheca", allow_redirects=False, timeout=30)
    assert r.status_code == 301 and r.headers["location"].endswith("/api/web/")
    r = requests.get(f"{BASE}/conheca?ref=abc", allow_redirects=False, timeout=30)
    assert r.status_code == 301 and r.headers["location"].endswith("/api/web/?ref=abc")
    r = requests.get(f"{BASE}/conheca?ref=<script>x", allow_redirects=False, timeout=30)
    assert r.status_code == 301 and "<" not in r.headers["location"]


@pytest.mark.parametrize("p", ["termos", "privacidade", "isencao", "excluir-conta", "web/"])
def test_paginas_legais(p):
    r = requests.get(f"{BASE}/{p}", timeout=30)
    assert r.status_code == 200 and "text/html" in r.headers.get("content-type", "")


def test_sitemap_sem_conheca():
    r = requests.get(f"{BASE}/sitemap.xml", timeout=30)
    assert r.status_code == 200 and "/api/conheca" not in r.text and "/api/web/" in r.text


# ---- Restituição acima do teto
LIN_TETO = [{"competencia": "01/2026", "tipo": "empregado", "vinculo": "A", "remuneracao": "8000", "descontado": "900"},
            {"competencia": "01/2026", "tipo": "empregado", "vinculo": "B", "remuneracao": "5000", "descontado": "500"}]


def test_teto_esquema():
    e = esq("restituicao-teto")
    ids = [c["id"] for c in e["campos"]]
    assert ids == ["situacao_receita", "prazo_exigencia"]
    pz = e["campos"][1]
    assert pz["se"] == {"situacao_receita": ["malha", "intimacao"]}
    assert [o["v"] for o in e["campos"][0]["opcoes"]] == ["normal", "malha", "intimacao"]


def test_teto_intimacao():
    r = rodar("restituicao-teto", {"situacao_receita": "intimacao", "prazo_exigencia": "12/12/2026", "linhas": LIN_TETO})
    b = next(b for b in r["blocos"] if b["titulo"] == "Exigências da Receita e retificações")
    assert b["itens"][0]["rotulo"] == "Situação" and "Intimação" in b["itens"][0]["valor"]
    assert any("Retificar a DIRPF" == i["rotulo"] for i in b["itens"])
    assert "Exigência da Receita" in r["achados"][0]["texto"]
    assert any("DIRPF" in p["texto"] for p in r["roteiro"]) and any("e-CAC" in p["texto"] for p in r["roteiro"])


def test_teto_normal_sem_situacao():
    r = rodar("restituicao-teto", {"situacao_receita": "normal", "prazo_exigencia": "12/12/2026", "linhas": LIN_TETO})
    b = next(b for b in r["blocos"] if b["titulo"] == "Exigências da Receita e retificações")
    assert b["itens"][0]["rotulo"] != "Situação"
    assert "Exigência da Receita" not in r["achados"][0]["texto"]


def test_teto_cada_passo_cita_norma():
    r = rodar("restituicao-teto", {"situacao_receita": "malha", "linhas": LIN_TETO})
    sem = [p["texto"][:60] for p in r["roteiro"] if not NORMA.search(p["texto"])]
    assert not sem, f"passos sem norma: {sem}"


# ---- Planejamento do empresário
def test_planejamento_esquema():
    e = esq("planejamento-empresario")
    assert "ppp" in e["como_obter"] and any("Meu INSS" in t for t in e["como_obter"]["ppp"])  # iter198: texto simplificado (sem "PPP digital")
    assert any("CNIS" in t for t in e["como_obter"]["ctps"])
    assert any(c["id"] == "no_cnis" for c in e["tabela"])


def test_planejamento_vinculo_fora_cnis():
    r = rodar("planejamento-empresario", {"cliente": "TEST_ 197", "nascimento": "10/03/1975", "sexo": "m", "tempo_anos": "25", "media_atual": "5000",
                                          "objetivo": "maior", "forma": "autonomo",
                                          "linhas": [{"empresa": "TEST_X", "inicio": "01/01/2000", "fim": "01/01/2003", "funcao": "vendedor", "especial": "nao", "no_cnis": "nao"}]})
    assert any("não aparece no CNIS" in a["texto"] for a in r["achados"])
    assert any("Atualização de vínculos e remunerações" in p["texto"] for p in r["roteiro"])


# ---- Conferência de enquadramento
ENQ = {"empresa": "TEST_ 197", "atividade": "servico_iii", "regime_atual": "simples", "receita_12m": "900000", "folha_12m": "200000",
       "clientes": "empresas", "lucros_mes": "80000", "linhas": [{"numero": "1", "descricao": "consultoria", "valor": "50000", "aliquota": "3"}]}


def test_enquadramento_esquema():
    ids = [c["id"] for c in esq("conferencia-enquadramento")["campos"]]
    assert "clientes" in ids and "lucros_mes" in ids


def test_enquadramento_reforma_dividendos():
    r = rodar("conferencia-enquadramento", ENQ)
    tit = [b["titulo"] for b in r["blocos"]]
    assert "Reforma tributária: o que muda para esta empresa" in tit and "Lucros e dividendos aos sócios" in tit
    div = next(b for b in r["blocos"] if b["titulo"].startswith("Lucros"))
    assert "R$ 8.000" in div["itens"][1]["valor"]
    sem = [p["texto"][:60] for p in r["roteiro"] if not NORMA.search(p["texto"])]
    assert not sem, f"passos sem norma: {sem}"


def test_enquadramento_dividendo_isento():
    r = rodar("conferencia-enquadramento", {**ENQ, "lucros_mes": "50000"})
    div = next(b for b in r["blocos"] if b["titulo"].startswith("Lucros"))
    assert "isento" in div["itens"][1]["valor"]


# ---- Isenção IR doença grave
def test_isencao_ir_lei_15270():
    doenca = esq("isencao-ir-doenca-grave")["campos"][0]["opcoes"][0]["v"]
    r = rodar("isencao-ir-doenca-grave", {"doenca": doenca, "data_laudo": "01/01/2024", "linhas": [{"ano": "2026", "ir_retido": "3000", "rendimento": "50000"}]})
    assert any("Lei 15.270/2025" in a["texto"] for a in r["achados"])
