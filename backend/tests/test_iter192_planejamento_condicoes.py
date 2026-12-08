"""Iter192: motor planejamento-empresario com condições especiais (tempo especial PPP/categoria, PcD, professor/rural),
bloco 'Influência das condições especiais', alertas/passos, texto dos meses (_mtxt), PDF do resultado, retestes 191
(adesão with_lawyer 410, _assinante ignora teste_24h). Só dados TEST_, apagados por id. Rode com -n 0."""
import asyncio
import os
import sys
import uuid
from datetime import datetime, timezone, timedelta

import pytest
import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
sys.path.insert(0, "/app/backend")
from pymongo import MongoClient  # noqa: E402
import motores as M  # noqa: E402
import server as S  # noqa: E402

BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SLUG = "planejamento-empresario"
LOOP = asyncio.new_event_loop()
E = {}
C = {"rids": [], "uids": [], "offs": [], "subs": [], "members": []}
BASE_D = {"cliente": "TEST_ Empresario 192", "sexo": "m", "nascimento": "1975-03-10", "tempo_anos": 25, "media_atual": 5000,
          "valor_desejado": 4000, "objetivo": "meta", "forma": "pro_labore", "simples": "s"}


def run(coro):
    return LOOP.run_until_complete(coro)


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    assert r.status_code == 200, r.text
    E["adm"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    E["adm_uid"] = r.json()["user"]["user_id"]
    r = requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    assert r.status_code == 200, r.text
    E["cli"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    yield
    DB.motor_resultados.delete_many({"rid": {"$in": C["rids"]}})
    DB.lembretes_planejamento.delete_many({"user_id": E["adm_uid"], "office_id": None, "cliente": BASE_D["cliente"]})
    DB.subscriptions.delete_many({"sub_id": {"$in": C["subs"]}})
    DB.office_members.delete_many({"member_id": {"$in": C["members"]}})
    DB.users.delete_many({"user_id": {"$in": C["uids"]}})
    LOOP.close()


def motor(extra):
    r = requests.post(f"{BASE}/motores/{SLUG}", headers=E["adm"], json={"dados": {**BASE_D, **extra}}, timeout=60)
    assert r.status_code == 200, r.text
    j = r.json()
    if j.get("rid"):
        C["rids"].append(j["rid"])
    return j


def bloco(j, titulo):
    return next(b for b in j["blocos"] if b["titulo"] == titulo)


def resumo(j, rot):
    return next(x["valor"] for x in j["resumo"] if x["rotulo"] == rot)


def textos(j):
    return " | ".join(a["texto"] for a in j["achados"])


def ondes(j):
    return [p["onde"] for p in j["roteiro"]]


# ---- Esquema: tempo especial vem dos vínculos (tabela), não de pergunta
def test_esquema_campos_novos():
    r = requests.get(f"{BASE}/motores/{SLUG}/esquema", headers=E["adm"], timeout=30)
    assert r.status_code == 200, r.text
    campos = {c["id"]: c for c in r.json()["campos"]}
    for k in ("especial", "especial_anos", "grau_especial", "especial_funcao"):
        assert k not in campos, k
    for k in ("pcd", "pcd_laudo", "categoria_reduzida", "reduzida_anos"):
        assert k in campos, k
    assert [o["v"] for o in campos["simples"]["opcoes"]] == ["sim", "anexo4", "nao", "nao_sei"]
    tab = {c["id"]: c for c in r.json()["tabela"]}
    assert [o["v"] for o in tab["ppp"]["opcoes"]] == ["enviar", "sem"]


# ---- Bloco de influência: sem condição
def test_influencia_sem_condicao():
    j = motor({})
    assert j["blocos"][1]["titulo"] == "Influência das condições especiais"
    it = bloco(j, "Influência das condições especiais")["itens"]
    assert it[0]["rotulo"].startswith("Regra comum")
    assert any(x["rotulo"] == "Nenhuma situação que antecipa" for x in it)
    E["d_comum"] = it[0]["valor"][:10]
    assert resumo(j, "Aposenta em") == E["d_comum"]


# ---- Vínculo especial lido da carteira: com e sem PPP
def test_ppp_15_anos():
    j = motor({"linhas": [{"empresa": "TEST_Metal", "inicio": "01/01/1990", "fim": "31/12/2004", "funcao": "TEST_Soldador", "especial": "sim", "ppp": "enviar"}]})
    it = bloco(j, "Influência das condições especiais")["itens"]
    rots = " | ".join(x["rotulo"] for x in it)
    assert "Com o tempo de trabalho com risco contando a mais (+6 anos, precisa de PPP)" in rots, rots
    assert "Aposentadoria especial: 25 anos de trabalho com risco (precisa de PPP)" in rots
    assert bloco(j, "Com e sem o tempo de trabalho com risco")
    assert "Análise do PPP" in " ".join(p["texto"] for p in j["roteiro"])
    E["rid_ppp"] = j["rid"]


def test_conversao_15_anos_fator_14_deveria_ser_6_anos():
    j = motor({"linhas": [{"empresa": "TEST_Metal", "inicio": "01/01/1990", "fim": "31/12/2004", "funcao": "TEST_Soldador", "especial": "sim", "ppp": "enviar"}]})
    assert "soma 6 anos ao seu tempo" in textos(j), textos(j)


def test_categoria_enquadramento():
    j = motor({"linhas": [{"empresa": "TEST_Metal", "inicio": "01/01/1990", "fim": "31/12/2004", "funcao": "TEST_Soldador", "especial": "sim", "ppp": "sem"}]})
    t = textos(j)
    assert "o tempo de trabalho com risco à saúde não foi conferido" in t and "TEST_Soldador" in t and "28/04/1995" in t
    assert "não foi conferido" in j["aviso"]
    E["rid_cat"] = j["rid"]


# ---- PcD moderada com laudo em 01/01/2005
def test_pcd_moderada():
    j = motor({"pcd": "moderada", "pcd_laudo": "2005-01-01"})
    it = bloco(j, "Influência das condições especiais")["itens"]
    pc = [x for x in it if x["rotulo"].startswith("Pessoa com deficiência")]
    assert pc and "antes da regra comum" in pc[0]["valor"]
    assert "01/01/2005" in textos(j)
    assert "Laudos" in ondes(j)
    assert resumo(j, "Aposenta em") < "9999" and resumo(j, "Aposenta em")[-4:] < E.get("d_comum", "99/99/9999")[-4:]
    E["rid_pcd"] = j["rid"]


# ---- Professor 20 anos
def test_professor_20():
    j = motor({"categoria_reduzida": "professor", "reduzida_anos": 20})
    it = bloco(j, "Influência das condições especiais")["itens"]
    pr = [x for x in it if x["rotulo"].startswith("Professor")]
    assert pr and "antes da regra comum" in pr[0]["valor"]
    assert "Escola" in ondes(j)
    E["rid_prof"] = j["rid"]


# ---- Texto dos meses
def test_mtxt():
    assert M._mtxt(1) == "1 mês"
    assert M._mtxt(24) == "2 anos"
    assert M._mtxt(71) == "5 anos e 11 meses"
    assert M._mtxt(13) == "1 ano e 1 mês"


def test_faltam_usa_texto_correto():
    """Faltam e 'Data provável' ainda usam f'{a} anos e {m} meses' (ex.: '7 anos e 1 meses', '10 anos e 0 meses')."""
    j = motor({"pcd": "moderada", "pcd_laudo": "2005-01-01"})
    f = resumo(j, "Faltam")
    assert not f.endswith(" 1 meses") and " e 0 meses" not in f, f
    j2 = motor({"especial": "ppp", "especial_anos": 15, "grau_especial": "25"})
    f2 = resumo(j2, "Faltam")
    assert " e 0 meses" not in f2, f2


# ---- PDFs
@pytest.mark.parametrize("k", ["rid_ppp", "rid_cat", "rid_pcd", "rid_prof"])
def test_pdf(k):
    rid = E.get(k)
    if not rid:
        pytest.skip("sem rid")
    r = requests.get(f"{BASE}/motores/resultado/{rid}/pdf", headers=E["adm"], timeout=60)
    assert r.status_code == 200, r.text[:300]
    assert r.content[:4] == b"%PDF" and len(r.content) > 2000


# ---- Retestes 191
def test_adhesion_with_lawyer_410():
    r = requests.post(f"{BASE}/adhesion", headers=E["cli"], json={"with_lawyer": True, "accepted": True, "authorize_discount": True, "plan": "aposentadoria", "benefit": "aposentadoria"}, timeout=30)
    assert r.status_code == 410, r.text
    assert r.json()["detail"] == "apoio_juridico_encerrado"


def test_assinante_ignora_teste_24h():
    uid = f"user_TEST_{uuid.uuid4().hex[:8]}"
    DB.users.insert_one({"user_id": uid, "email": f"TEST_{uid}@exemplo.com", "name": "TEST_ 192", "created_at": datetime.now(timezone.utc)})
    C["uids"].append(uid)
    off = f"TEST_off_{uuid.uuid4().hex[:8]}"
    mid = f"TEST_mem_{uuid.uuid4().hex[:8]}"
    DB.office_members.insert_one({"member_id": mid, "office_id": off, "user_id": uid, "status": "ativo", "role": "proprietario", "email": f"TEST_{uid}@exemplo.com"})
    C["members"].append(mid)
    sid = f"TEST_sub_{uuid.uuid4().hex[:8]}"
    DB.subscriptions.insert_one({"sub_id": sid, "office_id": off, "ilimitado": True, "status": "ativa", "teste_24h": True,
                                 "pago_ate": datetime.now(timezone.utc) + timedelta(hours=20)})
    C["subs"].append(sid)
    assert run(S._assinante(uid)) is False
    DB.subscriptions.update_one({"sub_id": sid}, {"$set": {"teste_24h": False}})
    assert run(S._assinante(uid)) is True
