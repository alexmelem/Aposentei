"""Iter195: perguntas condicionais ('se') no planejamento e no enquadramento, como_obter da CTPS/CNIS, guia mês a mês no planejamento
e retestes da 194 (MEI acima do limite, PPP misto, pcd nao_sei sem respostas, isencao_ir tabela_titulo/exigências maiúsculas).
Só leitura via API + cálculo local (M.rodar). Não cria dados. Rode este arquivo sozinho."""
import os
import sys
from datetime import date

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
sys.path.insert(0, "/app/backend")
import motores as M  # noqa: E402
import enquadramento  # noqa: E402,F401
from pymongo import MongoClient  # noqa: E402
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
HOJE = date.today()
E = {}
PLAN = {"cliente": "TEST_ 195", "sexo": "m", "nascimento": "1975-03-10", "tempo_anos": 25, "media_atual": 5000, "valor_desejado": 4000,
        "objetivo": "meta", "forma": "pro_labore", "simples": "sim"}
L1 = {"empresa": "TEST_ A", "inicio": "1995-01-01", "fim": "2005-12-31", "funcao": "soldador", "especial": "sim"}
L2 = {"empresa": "TEST_ B", "inicio": "2006-01-01", "fim": "2015-12-31", "funcao": "soldador", "especial": "sim"}
ENQ = {"empresa": "TEST_ 195", "atividade": "comercio", "regime_atual": "simples", "receita_12m": 2000000, "folha_12m": 200000}


def textos(r):
    return " | ".join(a["texto"] for a in r["achados"])


def bloco(r, prefixo):
    return next((b for b in r.get("blocos") or [] if b["titulo"].startswith(prefixo)), None)


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    assert r.status_code == 200, r.text
    E["adm"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    yield
    if E.get("rid"):
        DB.motor_resultados.delete_one({"rid": E["rid"]})


def esq(slug):
    r = requests.get(f"{BASE}/motores/{slug}/esquema", headers=E["adm"], timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


# ---- esquema do planejamento: campos com 'se', como_obter e nome da CTPS
def test_planejamento_se_campos():
    j = esq("planejamento-empresario")
    se = {c["id"]: c["se"] for c in j["campos"] if c.get("se")}
    assert set(se) == {"valor_desejado", "contribuicao_atual", "simples", "pcd_cuidados", "pcd_locomocao", "pcd_trabalho", "pcd_laudo", "reduzida_anos", "rpps_trazer", "rpps_anos", "socio_remunerado", "socio_anos"}, se
    assert se["valor_desejado"] == {"objetivo": ["meta"]}
    assert se["simples"] == {"forma": ["pro_labore"]}
    for k in ("pcd_cuidados", "pcd_locomocao", "pcd_trabalho"):
        assert se[k] == {"pcd": ["nao_sei"]}
    assert "nao" not in se["pcd_laudo"]["pcd"] and "nao_sei" in se["pcd_laudo"]["pcd"]


def test_planejamento_como_obter_e_nome_ctps():
    j = esq("planejamento-empresario")
    co = j["como_obter"]
    assert set(co) >= {"cnis", "ctps"}
    t = " ".join(co["ctps"])
    assert "Carteira de Trabalho Digital" in t and "Contratos" in t and "PDF" in t and "fotograf" in t.lower()
    nome = next(d["nome"] for d in j["documentos"] if d["kind"] == "ctps")
    assert "foto" in nome.lower() and "PDF" in nome
    assert "instrucao" not in j and "docs" not in j


# ---- esquema do enquadramento
def test_enquadramento_se_campos():
    j = esq("conferencia-enquadramento")
    se = {c["id"]: c["se"] for c in j["campos"] if c.get("se")}
    assert se.get("anexo_declarado") == {"regime_atual": ["simples"]}
    assert se.get("aliquota_aplicada") == {"regime_atual": ["simples"]}
    assert "comercio" not in se["iss_municipal"]["atividade"] and "servico_iii" in se["iss_municipal"]["atividade"]
    assert set(se["icms_efetivo"]["atividade"]) == {"comercio", "industria"}
    assert set(se["receita_monofasica_pct"]["atividade"]) == {"comercio", "industria"}


# ---- planejamento: guia mês a mês e como emitir
def test_simulacao_pagamento_mes_a_mes_e_guia():
    r = M.rodar("planejamento", PLAN, HOJE)
    b = bloco(r, "Simulação de pagamento")
    assert b, [x["titulo"] for x in r["blocos"]]
    it = {i["rotulo"]: i["valor"] for i in b["itens"]}
    assert "Mês a mês, no vencimento" in it and "de uma vez" in it["Mês a mês, no vencimento"]
    g = it["Como emitir a guia"]
    for k in ("SAL", "Meu INSS", "1007", "1163", "DCTFWeb"):
        assert k in g, k


def test_roteiro_autonomo_e_resumo_executivo():
    r = M.rodar("planejamento", PLAN, HOJE)
    aut = next(p for p in r["roteiro"] if p["onde"] == "Autônomo")["texto"]
    assert "todo mês" in aut and "Não pague vários meses de uma vez" in aut
    rex = bloco(r, "Resumo executivo")
    assert rex and "pagos mês a mês" in " ".join(i["valor"] for i in rex["itens"])


# ---- retestes da 194
def test_mei_acima_limite_sem_menor_custo():
    r = M.rodar("enquadramento", {**ENQ, "regime_atual": "mei", "atividade": "servico_iii", "receita_12m": 150000, "folha_12m": 0}, HOJE)
    t = textos(r)
    assert "O regime atual (MEI) é o de menor custo" not in t, t
    assert "limite do MEI" in t


def test_ppp_misto_textos():
    r = M.rodar("planejamento", {**PLAN, "linhas": [{**L1, "ppp": "enviar"}, {**L2, "ppp": "sem"}]}, HOJE)
    t = textos(r)
    assert "conta a mais só os empregos com PPP" in t, t
    b = bloco(r, "Com e sem o tempo de trabalho com risco")
    assert b, [x["titulo"] for x in r["blocos"]]
    it = {i["rotulo"]: i["valor"] for i in b["itens"]}
    v = it.get("Com o tempo de risco contando a mais (empregos com PPP)")
    assert v and "usa o PPP de 1 emprego; 1 sem PPP não conferido" in v, it


def test_pcd_nao_sei_sem_respostas_alerta():
    r = M.rodar("planejamento", {**PLAN, "pcd": "nao_sei"}, HOJE)
    al = [a for a in r["achados"] if a["nivel"] in ("alerta", "erro") and ("grau" in a["texto"].lower())]
    assert al, textos(r)


def test_isencao_tabela_titulo_e_exigencias_maiusculas():
    j = esq("isencao-ir-doenca-grave")
    assert j["tabela_titulo"] == "Imposto retido em cada ano"
    ISE = {"doenca": "Neoplasia maligna (câncer)", "data_laudo": "2022-03-15", "linhas": [{"ano": 2022, "ir_retido": 6000}, {"ano": 2023, "ir_retido": 7000}]}
    r = M.rodar("isencao_ir", ISE, HOJE)
    b = bloco(r, "Exigências da Receita e do INSS")
    assert b
    for i in b["itens"]:
        assert i["valor"][:1].isupper(), i


def test_api_admin_planejamento_post_ok():
    r = requests.post(f"{BASE}/motores/planejamento-empresario", headers=E["adm"], json={"dados": {**PLAN, "objetivo": "maior", "forma": "autonomo"}}, timeout=60)
    assert r.status_code == 200, r.text[:300]
    j = r.json()
    assert j.get("rid") and bloco(j, "Simulação de pagamento")
    E["rid"] = j["rid"]
