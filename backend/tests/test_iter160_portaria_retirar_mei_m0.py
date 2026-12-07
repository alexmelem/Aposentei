"""Iter160 (reteste da 159): portaria retirada deixa de valer na hora (POST /admin/portarias/{inicio}/retirar),
planejamento MEI (base como sócio, benefício MEI = 1 SM), M=0 (já cumpre a regra), 'Retorno do custo' com vírgula,
PDF de conferência antiga sem 'saida' → 409 MC-09. Cria só dados TEST_ e apaga por id. Rode com -n 0.
Nenhuma portaria de teste fica vigente: o teardown retira 2027-01 pela rota se ainda estiver vigente."""
import os
import uuid
from datetime import datetime

import pytest
import requests
from pymongo import MongoClient

BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
C = {"users": [], "offices": [], "rids": [], "pedidos": [], "motor_ids": []}
E = {}
INI = "2027-01"
PLAN = {"objetivo": "valor", "sexo": "m", "nascimento": "10/05/1975", "tempo_anos": "20", "tempo_meses": "0", "media_atual": "4000",
        "valor_desejado": "4500", "forma": "pro_labore", "contribuicao_atual": "3000", "simples": "sim"}


def conta(nome):
    r = requests.post(f"{BASE}/auth/signup", json={"email": f"test_it160_{nome}_{SUF}@exemplo.com", "password": "Teste123!", "name": f"TEST It160 {nome}", "accept_terms": True}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    C["users"].append(j["user"]["user_id"])
    return j["user"]["user_id"], {"Authorization": f"Bearer {j['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{BASE}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"}, timeout=30)
    assert r.status_code == 200, r.text
    E["adm"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    E["uid"], E["h"] = conta("cons")
    _, h = conta("dono_contabil")
    r = requests.post(f"{BASE}/offices", json={"name": f"TEST It160 contabil {SUF}", "kind": "contabil"}, headers=h, timeout=30)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    C["offices"].append(oid)
    E["contabil"] = (h, oid)
    DB.credit_grants.insert_one({"grant_id": f"gr_test_{oid}", "office_id": oid, "tipo": "avulso", "prioridade": 2, "concedido": 100, "bonus": 0, "quantidade": 100,
                                 "valor_pago": 0.0, "origem": "TEST_it160", "ativo": True, "expira_em": None, "paid_at": datetime.utcnow(), "at": datetime.utcnow()})
    p = requests.post(f"{BASE}/servicos/planejamento-empresario/pedido", json={"forma": "PIX"}, headers=E["adm"], timeout=30)
    assert p.status_code == 200, p.text
    if p.json().get("pedido_id"):
        C["pedidos"].append(p.json()["pedido_id"])
    yield
    # nenhuma portaria de teste vigente no fim
    if DB.portarias.find_one({"inicio": INI, "status": "vigente", "norma": {"$regex": "^TEST_"}}):
        requests.post(f"{BASE}/admin/portarias/{INI}/retirar", headers=E["adm"], timeout=30)
    DB.motor_resultados.delete_many({"rid": {"$in": C["rids"]}})
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": C["pedidos"]}})
    DB.conferencias_motor.delete_many({"motor_id": {"$in": C["motor_ids"]}})
    for oid in C["offices"]:
        DB.motor_resultados.delete_many({"office_id": oid})
        for c in ("assento_presenca", "offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "office_invites"):
            DB[c].delete_many({"office_id": oid})
    for uid in C["users"]:
        for c in ("servico_pedidos", "user_sessions", "notifications", "motor_resultados"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


def _ret_2027():
    d = {"linhas": [{"competencia": "01/2027", "trabalhador": "TEST B", "remuneracao": "10000", "descontado": "0"}]}
    r = requests.post(f"{BASE}/office/motores/conferencia-retencao", json={"dados": d}, headers=E["contabil"][0], timeout=60)
    assert r.status_code == 200, r.text
    C["rids"].append(r.json().get("rid"))
    return r.json()["tabela"]["linhas"][0][3]


def _adm_get():
    r = requests.get(f"{BASE}/admin/portarias", headers=E["adm"], timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


def _plan(**kw):
    r = requests.post(f"{BASE}/motores/planejamento-empresario", json={"dados": {**PLAN, **kw}}, headers=E["adm"], timeout=60)
    assert r.status_code == 200, r.text
    j = r.json()
    C["rids"].append(j.get("rid"))
    rs = {x[0]: x[1] for x in j["resumo"]} if isinstance(j["resumo"][0], (list, tuple)) else {x["rotulo"]: x["valor"] for x in j["resumo"]}
    return j, rs


# ---- portaria: cadastrar → vale → retirar → volta sem reiniciar
def test_estado_inicial_sem_portaria_teste_vigente():
    d = _adm_get()
    assert "cadastradas" in d and isinstance(d["cadastradas"], list)
    assert INI not in d["cadastradas"], d["cadastradas"]
    assert _ret_2027() == "R$ 988,09"


def test_retirar_nao_admin_403_e_inexistente_404():
    assert requests.post(f"{BASE}/admin/portarias/{INI}/retirar", headers=E["h"], timeout=30).status_code == 403
    r = requests.post(f"{BASE}/admin/portarias/2099-01/retirar", headers=E["adm"], timeout=30)
    assert r.status_code == 404, r.text


def test_portaria_cadastra_retira_sem_reiniciar():
    b = {"inicio": INI, "norma": f"TEST_Portaria it160 {SUF}", "sm": 1700, "faixas": [1700, 3000, 4500], "teto": 9000}
    r = requests.post(f"{BASE}/admin/portarias", json=b, headers=E["adm"], timeout=30)
    assert r.status_code == 200, r.text
    assert _ret_2027() == "R$ 1.054,50"
    d = _adm_get()
    assert INI in d["cadastradas"] and d["historico"][0]["status"] == "vigente"
    r = requests.post(f"{BASE}/admin/portarias/{INI}/retirar", headers=E["adm"], timeout=30)
    assert r.status_code == 200, r.text
    tb = {t["inicio"]: t for t in r.json()["tabelas"]}
    assert INI not in tb, tb.get(INI)
    assert _ret_2027() == "R$ 988,09"  # voltou sem reiniciar
    d = _adm_get()
    assert INI not in d["cadastradas"]
    h0 = next(x for x in d["historico"] if x["norma"] == b["norma"])
    assert h0["status"] == "retirada", h0
    ni = list(DB.norm_items.find({"inicio": INI, "norma": b["norma"]}, {"_id": 0, "status": 1, "retirado_motivo": 1}))
    assert ni and all(x["status"] == "retirado" for x in ni), ni
    assert requests.post(f"{BASE}/admin/portarias/{INI}/retirar", headers=E["adm"], timeout=30).status_code == 404


def test_substituir_depois_retirar_volta_fabrica():
    b1 = {"inicio": INI, "norma": f"TEST_Portaria it160 A {SUF}", "sm": 1700, "faixas": [1700, 3000, 4500], "teto": 9000}
    b2 = {**b1, "norma": f"TEST_Portaria it160 B {SUF}", "teto": 9500}
    assert requests.post(f"{BASE}/admin/portarias", json=b1, headers=E["adm"], timeout=30).status_code == 200
    assert requests.post(f"{BASE}/admin/portarias", json=b2, headers=E["adm"], timeout=30).status_code == 200
    assert _ret_2027() == "R$ 1.124,50"  # 4500*14% + 500*14% a mais
    d = _adm_get()
    st = {x["norma"]: x["status"] for x in d["historico"]}
    assert st[b1["norma"]] == "substituida" and st[b2["norma"]] == "vigente"
    assert requests.post(f"{BASE}/admin/portarias/{INI}/retirar", headers=E["adm"], timeout=30).status_code == 200
    assert _ret_2027() == "R$ 988,09"
    d = _adm_get()
    assert INI not in d["cadastradas"] and not any(x["status"] == "vigente" and x["inicio"] == INI for x in d["historico"])


# ---- planejamento MEI
def test_planejamento_mei():
    j, rs = _plan(forma="mei")
    print("MEI RESUMO", rs)
    assert rs["Base mensal para a meta"].endswith("(como sócio)"), rs
    assert rs["Benefício como MEI"] == "R$ 1.621,00", rs
    assert "Custo como MEI até aposentar" in rs, rs
    assert any("1 salário mínimo" in a["texto"] and "MEI" in a["texto"] for a in j["achados"]), j["achados"]


# ---- M=0: já cumpre a regra
def test_planejamento_ja_cumpre_meta_baixa():
    j, rs = _plan(nascimento="10/05/1955", tempo_anos="40", valor_desejado="2000")
    print("M0 RESUMO", rs, [a["texto"] for a in j["achados"]][:3])
    assert rs["Faltam"] == "0 anos e 0 meses", rs
    assert rs["Base mensal para a meta"] != "acima do teto", rs
    assert any(a["texto"].startswith("Já cumpre a regra: a estimativa de hoje é") for a in j["achados"]), j["achados"]


def test_planejamento_ja_cumpre_meta_alta_sem_contradicao():
    j, rs = _plan(nascimento="10/05/1955", tempo_anos="40", valor_desejado="8000")
    tx = [a["texto"] for a in j["achados"]]
    print("M0 ALTA RESUMO", rs, tx[:3])
    assert any("Já cumpre a regra" in t for t in tx), tx
    # já aposentável: dizer "acima do teto" no resumo contradiz o achado
    assert rs["Base mensal para a meta"] != "acima do teto", rs


def test_retorno_do_custo_com_virgula():
    j, _ = _plan()
    ret = [l[6] for l in j["tabela"]["linhas"] if l[6] != "-"]
    assert ret and all("," in x and "." not in x for x in ret), ret[:5]


# ---- PDF antigo sem 'saida' → 409 MC-09
def test_pdf_conferencia_antiga_sem_saida_409():
    mid = f"mc_test160_{SUF}"
    DB.conferencias_motor.insert_one({"motor_id": mid, "user_id": E["uid"], "origem": "TEST_it160", "docs": ["cnis"], "entrada": {}, "created_at": datetime.utcnow()})
    C["motor_ids"].append(mid)
    r = requests.get(f"{BASE}/conferencia/motor/{mid}/pdf", headers=E["h"], timeout=30)
    assert r.status_code == 409, (r.status_code, r.text[:200])
    assert r.json()["detail"]["codigo"] == "MC-09"
