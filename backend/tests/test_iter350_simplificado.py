# Iter350: todo perfil acessa todo serviço; peça/parecer em contabil/empresa sem OAB vira relatório simplificado
import os
import time
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
JURIDICOS = ("peca-judicial-recurso", "acao-justica")


def _mk(tag, kind, oab=False):
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i350{tag}{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": f"TEST_i350 {tag}", "role": "patient", "created_at": now,
                         "perfil_inicial": kind, "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    h = {"Authorization": f"Bearer {tok}"}
    oid = requests.post(f"{API}/offices", headers=h, json={"name": f"TEST_i350 {tag}", "kind": kind}, timeout=30).json()["office_id"]
    if oab:
        db.registros_declarados.insert_one({"user_id": uid, "tipo": "OAB", "ativo": True, "estado": "declarado", "numero": "TEST123", "uf": "SP",
                                            "created_at": now, "reconfirmar_em": now + timedelta(days=365)})
    return {"uid": uid, "tok": tok, "h": h, "oid": oid}


@pytest.fixture(scope="module")
def contas():
    c = {"escritorio": _mk("esc", "escritorio"), "contabil": _mk("cont", "contabil"), "empresa": _mk("emp", "empresa"),
         "contabil_oab": _mk("contoab", "contabil", oab=True)}
    yield c
    for v in c.values():
        oid = v["oid"]
        for col in ("office_cases", "office_members", "case_events", "assento_presenca", "acesso_espaco_log", "consumos", "peca_jobs", "pecas", "subscriptions", "lacunas_curadoria"):
            db[col].delete_many({"office_id": oid})
        db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_i350"}})
        db.registros_declarados.delete_many({"user_id": v["uid"], "numero": "TEST123"})
        db.user_sessions.delete_many({"user_id": v["uid"]})
        db.users.delete_one({"user_id": v["uid"], "name": {"$regex": "^TEST_i350"}})


def _servicos(c):
    r = requests.get(f"{API}/espaco/servicos", headers=c["h"], timeout=30)
    assert r.status_code == 200, r.text[:300]
    return {x["slug"]: x for x in r.json()["servicos"]}


@pytest.mark.parametrize("kind", ["escritorio", "contabil", "empresa"])
def test_nenhum_bloqueado(contas, kind):
    s = _servicos(contas[kind])
    bloq = [(k, v.get("texto")) for k, v in s.items() if not v.get("pode")]
    print(kind, "total", len(s), "simplificados", [k for k, v in s.items() if v.get("simplificado")])
    assert not bloq, bloq


@pytest.mark.parametrize("kind", ["contabil", "empresa"])
def test_juridicos_simplificados_sem_oab(contas, kind):
    s = _servicos(contas[kind])
    for sl in JURIDICOS:
        assert sl in s, f"{sl} ausente em {kind}"
        assert s[sl]["pode"] is True and s[sl].get("simplificado") is True
        assert "relatório simplificado" in (s[sl].get("texto") or "")


def test_escritorio_nao_simplificado(contas):
    s = _servicos(contas["escritorio"])
    assert not any(v.get("simplificado") for v in s.values())


def test_contabil_com_oab_nao_simplificado(contas):
    s = _servicos(contas["contabil_oab"])
    for sl in JURIDICOS:
        assert sl in s and s[sl]["pode"] is True and not s[sl].get("simplificado")


@pytest.mark.parametrize("kind,esperado", [("contabil", True), ("empresa", True), ("escritorio", False), ("contabil_oab", False)])
def test_pagina_trava(contas, kind, esperado):
    r = requests.get(f"{API}/espaco/servico/peca-judicial-recurso/pagina", headers=contas[kind]["h"], timeout=30)
    assert r.status_code == 200, r.text[:300]
    tr = r.json()["trava"]
    assert tr["pode"] is True
    assert bool(tr.get("simplificado")) is esperado


def test_job_contabil_simplificado(contas):
    c = contas["contabil"]
    cid = requests.post(f"{API}/office/cases", headers=c["h"], json={"title": "TEST_i350 caso"}, timeout=30).json()["case_id"]
    db.consumos.insert_one({"office_id": c["oid"], "servico": "peca-judicial-recurso", "status": "debitado", "at": datetime.now(timezone.utc), "key": "TEST_i350", "creditos": 0})
    relato = ("Segurada de 58 anos, auxílio por incapacidade temporária cessado em 03/2026 após perícia. Laudo do ortopedista indica hérnia de disco "
              "lombar com limitação para carregar peso. Trabalha como auxiliar de limpeza há 12 anos, CNIS sem lacunas.")
    r = requests.post(f"{API}/office/cases/{cid}/pecas/job", headers=c["h"], json={"slug": "peca-judicial-recurso", "relato": relato}, timeout=30)
    assert r.status_code == 200, r.text[:300]
    jid = r.json()["job_id"]
    j = {}
    for _ in range(60):
        time.sleep(4)
        j = requests.get(f"{API}/pecas/job/{jid}", headers=c["h"], timeout=30).json()
        if j.get("estado") != "gerando":
            break
    print("job", {k: (str(v)[:300]) for k, v in j.items()})
    assert j["estado"] == "pronto", j
    assert j.get("simplificado") is True and j.get("aviso") and len(j.get("texto") or "") > 100
    assert not j.get("peca_id")
    assert db.pecas.count_documents({"office_id": c["oid"]}) == 0
    salvo = requests.get(f"{API}/office/cases/{cid}/relatorio-simplificado", headers=c["h"], params={"slug": "peca-judicial-recurso"}, timeout=30).json()
    assert salvo and salvo["texto"] == j["texto"]  # continua disponível ao recarregar
    hist = requests.get(f"{API}/office/cases/{cid}/relatorios-simplificados", headers=c["h"], params={"slug": "peca-judicial-recurso"}, timeout=30).json()
    assert len(hist) == 1 and hist[0]["versao"] == 1 and "*" not in hist[0]["texto"]
    pdf = requests.get(f"{API}/office/relatorios-simplificados/{hist[0]['rel_id']}/pdf", headers=c["h"], timeout=30)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    sem = requests.post(f"{API}/office/relatorios-simplificados/{hist[0]['rel_id']}/enviar", headers=c["h"], timeout=30)
    assert sem.status_code == 422 and "RS-01" in sem.text  # caso sem cliente
    cli = requests.post(f"{API}/office/clients", headers=c["h"], json={"name": "TEST_i350 Cliente", "contact": "delivered@resend.dev"}, timeout=30).json()
    db.office_cases.update_one({"case_id": cid}, {"$set": {"client_id": cli["client_id"]}})
    env = requests.post(f"{API}/office/relatorios-simplificados/{hist[0]['rel_id']}/enviar", headers=c["h"], timeout=60)
    print("envio", env.status_code, env.text[:200])
    assert env.status_code == 200 and env.json()["enviado_para"] == "delivered@resend.dev"
    rel = db.relatorios_simplificados.find_one({"rel_id": hist[0]["rel_id"]})
    pub = requests.get(f"{API}/r/{rel['rel_id']}/pdf", params={"t": rel["share_token"]}, timeout=30)
    assert pub.status_code == 200 and pub.content[:4] == b"%PDF"
    assert requests.get(f"{API}/r/{rel['rel_id']}/pdf", params={"t": "errado"}, timeout=30).status_code == 404
    ficha = requests.get(f"{API}/office/clients/{cli['client_id']}/relatorios-simplificados", headers=c["h"], timeout=30).json()
    assert len(ficha) == 1 and ficha[0]["caso"] == "TEST_i350 caso"
    db.office_clients.delete_many({"client_id": cli["client_id"]})
    db.relatorios_simplificados.delete_many({"office_id": c["oid"]})


@pytest.mark.parametrize("kind", ["escritorio", "contabil", "empresa"])
def test_todos_servicos_presentes(contas, kind):
    import sys
    sys.path.insert(0, "/app/backend")
    import espacos as E
    todos = {x["slug"] for x in E.SERVICOS if x["perfil_catalogo"] != "consumidor"}
    faltam = sorted(todos - set(_servicos(contas[kind])))
    assert not faltam, faltam
