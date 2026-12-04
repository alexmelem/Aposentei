"""Etapa 1 (RQ-001 a RQ-005): isolamento por escritório no servidor, papéis fechados, apoio sem conteúdo sensível, convite/desativação e registro de leitura."""
import os
import uuid

import requests
from pymongo import MongoClient

B = "http://localhost:8001/api"
_env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l and not l.startswith("#"))
DB = MongoClient(_env["MONGO_URL"].strip('"'))[_env["DB_NAME"].strip('"')]


def _user():
    email = f"test_etapa1_{uuid.uuid4().hex[:8]}@example.org"
    r = requests.post(f"{B}/auth/signup", json={"email": email, "password": "Senha12345!", "name": "TEST Etapa Um", "phone": "11987654321", "accept_terms": True})
    assert r.status_code in (200, 201), r.text
    t = r.json().get("session_token") or requests.post(f"{B}/auth/login", json={"email": email, "password": "Senha12345!"}).json()["session_token"]
    return email, {"Authorization": f"Bearer {t}"}


def _office(h, name):
    r = requests.post(f"{B}/offices", json={"name": name, "kind": "escritorio"}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()["office_id"]


def _cleanup(emails, offices):
    DB.office_clients.delete_many({"office_id": {"$in": offices}})
    DB.office_members.delete_many({"office_id": {"$in": offices}})
    DB.read_log.delete_many({"office_id": {"$in": offices}})
    DB.offices.delete_many({"office_id": {"$in": offices}})
    for e in emails:
        u = DB.users.find_one({"email": e})
        if u:
            DB.user_sessions.delete_many({"user_id": u["user_id"]})
            DB.users.delete_one({"_id": u["_id"]})


def test_rq001_sem_escritorio_recusado():
    e, h = _user()
    try:
        assert requests.get(f"{B}/office/clients", headers=h).status_code == 403
    finally:
        _cleanup([e], [])


def test_rq002_dois_escritorios_isolados():
    ea, ha = _user()
    eb, hb = _user()
    oa, ob = _office(ha, "TEST A"), _office(hb, "TEST B")
    try:
        cid = requests.post(f"{B}/office/clients", json={"name": "Cliente A", "analysis": "conteúdo sigiloso"}, headers=ha).json()["client_id"]
        assert [c["client_id"] for c in requests.get(f"{B}/office/clients", headers=hb).json()] == []
        assert requests.get(f"{B}/office/clients/{cid}", headers=hb).status_code == 404
        # header forjado com o escritório alheio é ignorado: o espaço vem da sessão, e o cliente alheio não existe nele
        assert requests.get(f"{B}/office/clients/{cid}", headers={**hb, "X-Office-Id": oa}).status_code == 404
        assert requests.get(f"{B}/office/clients/{cid}", headers=ha).json()["analysis"] == "conteúdo sigiloso"
    finally:
        _cleanup([ea, eb], [oa, ob])


def test_rq003_papel_fora_da_lista_recusado():
    e, h = _user()
    o = _office(h, "TEST C")
    try:
        assert requests.post(f"{B}/office/invites", json={"email": "x@example.org", "role": "estagiario"}, headers=h).status_code == 422
        assert requests.post(f"{B}/office/invites", json={"email": "x@example.org", "role": "proprietario"}, headers=h).status_code == 422
    finally:
        _cleanup([e], [o])


def test_rq004_apoio_nao_ve_conteudo_e_leitura_registrada():
    eo, ho = _user()
    ea, ha = _user()
    o = _office(ho, "TEST D")
    try:
        cid = requests.post(f"{B}/office/clients", json={"name": "Cliente D", "contact": "11 9999", "situation": "em análise", "analysis": "laudo X"}, headers=ho).json()["client_id"]
        tok = requests.post(f"{B}/office/invites", json={"email": ea, "role": "apoio"}, headers=ho).json()["invite_token"]
        assert requests.post(f"{B}/offices/invites/{tok}/accept", headers=ha).status_code == 200
        c = requests.get(f"{B}/office/clients/{cid}", headers=ha).json()
        assert c["name"] == "Cliente D" and c["contact"] == "11 9999" and c["situation"] == "em análise" and "analysis" not in c
        assert requests.post(f"{B}/office/clients", json={"name": "Yy", "analysis": "z"}, headers=ha).status_code == 403
        assert requests.get(f"{B}/office/read-log", headers=ha).status_code == 403
        requests.get(f"{B}/office/clients/{cid}", headers=ho)
        log = requests.get(f"{B}/office/read-log", headers=ho).json()
        assert log and log[0]["resource_id"] == cid and log[0]["device"] is not None and log[0]["at"]
    finally:
        _cleanup([eo, ea], [o])


def test_rq005_desativacao_corta_acesso():
    eo, ho = _user()
    ea, ha = _user()
    o = _office(ho, "TEST E")
    try:
        tok = requests.post(f"{B}/office/invites", json={"email": ea, "role": "advogado"}, headers=ho).json()["invite_token"]
        requests.post(f"{B}/offices/invites/{tok}/accept", headers=ha)
        assert requests.get(f"{B}/office/clients", headers=ha).status_code == 200
        assert requests.post(f"{B}/office/members/{ea}/deactivate", headers=ha).status_code == 403  # só o proprietário
        assert requests.post(f"{B}/office/members/{ea}/deactivate", headers=ho).status_code == 200
        assert requests.get(f"{B}/office/clients", headers=ha).status_code == 403
    finally:
        _cleanup([eo, ea], [o])
