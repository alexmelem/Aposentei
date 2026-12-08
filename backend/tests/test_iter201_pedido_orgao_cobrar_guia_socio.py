"""Iter201: pedido ao órgão (CPF formatado, 'até hoje', parte_anos só números), lembrete de 30 dias (_pedidos_orgao_cobrar,
chamado direto), guia de contribuição em atraso de sócio (indenização >5 anos + multa/juros) e planejamento (sócio remunerado).
Dados TEST criados (servico_pedidos, motor_resultados, pedidos_orgao, notifications) são apagados por id no final."""
import asyncio
import os
import sys
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
E = {"rids": [], "peds": [], "pos": [], "notifs": []}
LOOP = asyncio.new_event_loop()  # um só loop: o cliente Motor do server fica preso ao primeiro


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    assert r.status_code == 200, r.text
    E["cli"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    u = DB.users.find_one({"email": "teste@inssfacil.com"})
    E["uid"], E["name"] = u["user_id"], u.get("name")
    E["t0"] = datetime.now(timezone.utc)
    for slug in ("planejamento-empresario", "guia-contribuicao-atraso"):
        pid = f"sp_TEST201_{uuid.uuid4().hex[:6]}"
        DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": E["uid"], "slug": slug, "nome": f"TEST_ {slug}", "centavos": 0,
                                       "forma": "PIX", "periodicidade": None, "status": "pago", "created_at": E["t0"], "isento": True})
        E["peds"].append(pid)
    yield
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": E["peds"]}})
    DB.pedidos_orgao.delete_many({"pid": {"$in": E["pos"]}})
    DB.motor_resultados.delete_many({"rid": {"$in": E["rids"]}})
    DB.lembretes_planejamento.delete_many({"rid": {"$in": E["rids"]}})
    DB.notifications.delete_many({"notification_id": {"$in": E["notifs"]}})


def _motor(slug, dados):
    r = requests.post(f"{BASE}/motores/{slug}", json={"dados": dados}, headers=E["cli"], timeout=90)
    assert r.status_code == 200, r.text
    j = r.json()
    if j.get("rid"):
        E["rids"].append(j["rid"])
    return j


# ---- pedido ao órgão
def test_dtc_cpf_formatado_e_ate_hoje():
    r = requests.post(f"{BASE}/pedidos-orgao", json={"tipo": "dtc", "orgao": "TEST_ Prefeitura X", "cargo": "Professor", "inicio": "01/02/2005", "fim": "atual", "cidade": "Curitiba"},
                      headers=E["cli"], timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    E["pos"].append(j["pid"])
    assert "CPF 998.569.829-01" in j["texto"]
    assert "de 01/02/2005 até hoje" in j["texto"]
    assert "Anexo IV" in j["texto"]
    hoje = (datetime.now(timezone.utc) - timedelta(hours=3)).date()
    assert f"Curitiba, {hoje.day:02d}/{hoje.month:02d}/{hoje.year}." in j["texto"]


def test_ctc_parte_anos_e_validacao():
    r = requests.post(f"{BASE}/pedidos-orgao", json={"tipo": "ctc", "orgao": "TEST_ IPREV", "cargo": "Fiscal", "inicio": "2000", "fim": "hoje", "parte_anos": "3"}, headers=E["cli"], timeout=30)
    assert r.status_code == 200, r.text
    E["pos"].append(r.json()["pid"])
    assert "somente 3 anos" in r.json()["texto"] and "até hoje" in r.json()["texto"]
    for bad in ("abc", "123", "3a"):
        r = requests.post(f"{BASE}/pedidos-orgao", json={"tipo": "ctc", "parte_anos": bad}, headers=E["cli"], timeout=30)
        assert r.status_code == 422, (bad, r.status_code)


def test_docx_do_pedido():
    pid = E["pos"][0]
    r = requests.get(f"{BASE}/pedidos-orgao/{pid}/docx", headers=E["cli"], timeout=30)
    assert r.status_code == 200 and r.content[:2] == b"PK"


# ---- lembrete de 30 dias (chama a função do servidor direto)
def test_cobrar_apos_30_dias():
    sys.path.insert(0, "/app/backend")
    import server  # noqa: E402
    velho, novo = f"po_TEST201a_{uuid.uuid4().hex[:6]}", f"po_TEST201b_{uuid.uuid4().hex[:6]}"
    agora = datetime.now(timezone.utc)
    DB.pedidos_orgao.insert_many([
        {"pid": velho, "user_id": E["uid"], "tipo": "dtc", "dados": {"orgao": "TEST_ Prefeitura Velha"}, "at": agora - timedelta(days=31), "cobrado_at": None},
        {"pid": novo, "user_id": E["uid"], "tipo": "ctc", "dados": {"orgao": "TEST_ Novo"}, "at": agora - timedelta(days=5), "cobrado_at": None}])
    E["pos"] += [velho, novo]
    antes = {n["notification_id"] for n in DB.notifications.find({"user_id": E["uid"]}, {"notification_id": 1}) if n.get("notification_id")}

    async def run():
        await server._pedidos_orgao_cobrar()
        await server._pedidos_orgao_cobrar()  # segunda vez: não repete
    LOOP.run_until_complete(run())
    novas = [n for n in DB.notifications.find({"user_id": E["uid"]}) if n.get("notification_id") and n["notification_id"] not in antes]
    E["notifs"] += [n["notification_id"] for n in novas]
    print("notificacoes novas:", [(n.get("title"), n.get("body") or n.get("message")) for n in novas])
    assert len(novas) == 1, novas
    assert "Cobre o RH" in novas[0].get("title", "")
    assert "TEST_ Prefeitura Velha" in str(novas[0])
    assert DB.pedidos_orgao.find_one({"pid": velho})["cobrado_at"] is not None
    assert DB.pedidos_orgao.find_one({"pid": novo})["cobrado_at"] is None


def test_cobrar_nao_avisa_se_documento_chegou():
    sys.path.insert(0, "/app/backend")
    import server  # noqa: E402
    pid, did = f"po_TEST201c_{uuid.uuid4().hex[:6]}", f"doc_TEST201_{uuid.uuid4().hex[:6]}"
    agora = datetime.now(timezone.utc)
    DB.pedidos_orgao.insert_one({"pid": pid, "user_id": E["uid"], "tipo": "ctc", "dados": {}, "at": agora - timedelta(days=40), "cobrado_at": None})
    E["pos"].append(pid)
    DB.documents.insert_one({"doc_id": did, "user_id": E["uid"], "kind": "ctc", "filename": "TEST_ctc.pdf", "deleted_at": None, "created_at": agora - timedelta(days=10)})
    try:
        antes = DB.notifications.count_documents({"user_id": E["uid"]})
        LOOP.run_until_complete(server._pedidos_orgao_cobrar())
        assert DB.notifications.count_documents({"user_id": E["uid"]}) == antes
        assert DB.pedidos_orgao.find_one({"pid": pid})["cobrado_at"] is not None
    finally:
        DB.documents.delete_one({"doc_id": did})


# ---- guia de contribuição em atraso: sócio com pró-labore
def test_guia_socio_indenizacao_e_multa():
    j = _motor("guia-contribuicao-atraso", {"categoria": "socio_20", "nome": "TEST_ Socio", "nit": "12345678901", "media_indenizacao": 4000,
                                             "linhas": [{"competencia": "03/2019", "salario": 3000}, {"competencia": "03/2025", "salario": 3000}]})
    r = j.get("resultado") or j
    linhas = r["tabela"]["linhas"]
    print("linhas:", linhas)
    l19 = next(l for l in linhas if l[0] == "03/2019")
    l25 = next(l for l in linhas if l[0] == "03/2025")
    assert "indenização" in l19[-1]
    assert l19[2] == "R$ 800,00"  # 20% de 4.000
    assert "dias de atraso" in l25[-1] and l25[3] != "R$ 0,00"
    txt = str(r["achados"])
    assert "Sócio: o INSS não presume" in txt and "20% dela sobre o pró-labore" in txt
    assert "estimativa de indenização" in txt
    assert any(g["competencia"] == "03/2025" for g in r.get("guias", []))


def test_guia_campo_media_so_socio_ci():
    r = requests.get(f"{BASE}/motores/guia-contribuicao-atraso/esquema", headers=E["cli"], timeout=30)
    if r.status_code != 200:
        pytest.skip(f"esquema endpoint {r.status_code}")
    f = next(c for c in r.json().get("campos", []) if c["id"] == "media_indenizacao")
    assert f["se"]["categoria"] == ["socio_20", "ci_20"]


# ---- planejamento: sócio remunerado sem INSS -> bloco 'vale pagar o atrasado?'
def test_planejamento_socio_remunerado():
    j = _motor("planejamento-empresario", {"cliente": "TEST_ 201", "sexo": "m", "nascimento": "1975-03-10", "tempo_anos": 25, "media_atual": 5000, "valor_desejado": 4000,
                                            "objetivo": "meta", "forma": "pro_labore", "simples": "sim", "socio_sem_inss": "sim", "socio_remunerado": "sim", "socio_anos": 4})
    r = j.get("resultado") or j
    tit = [b.get("titulo") for b in r.get("blocos", [])]
    print("blocos:", tit)
    assert "Tempo de sócio sem INSS: vale pagar o atrasado?" in tit
    assert "Sócio que não trabalha na empresa: contribuir como facultativo" not in tit
    assert any("Aqui no app" in str(p) and "Guia de contribuição em atraso" in str(p) for p in r.get("roteiro", [])), r.get("roteiro")
