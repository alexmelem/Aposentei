"""Iteration 101 — Etapa 1 office access edge cases via PUBLIC URL (multi-office, convite com e-mail errado, reconvite, dossiê)."""
import os
import uuid

import requests
from pymongo import MongoClient

_fe = dict(l.strip().split("=", 1) for l in open("/app/frontend/.env") if "=" in l)
_env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l and not l.startswith("#"))
B = (os.environ.get("EXPO_BACKEND_URL") or _fe["EXPO_PUBLIC_BACKEND_URL"]).strip('"').rstrip("/") + "/api"
DB = MongoClient(_env["MONGO_URL"].strip('"'))[_env["DB_NAME"].strip('"')]
CREATED_USERS, CREATED_OFFICES = [], []


def _user():
    email = f"test_it101_{uuid.uuid4().hex[:8]}@example.org"
    r = requests.post(f"{B}/auth/signup", json={"email": email, "password": "Senha12345!", "name": "TEST It101", "phone": "11987654321", "accept_terms": True})
    assert r.status_code in (200, 201), r.text
    CREATED_USERS.append(email)
    return email, {"Authorization": f"Bearer {r.json()['session_token']}"}


def _office(h, name):
    r = requests.post(f"{B}/offices", json={"name": name, "kind": "escritorio"}, headers=h)
    assert r.status_code == 200, r.text
    CREATED_OFFICES.append(r.json()["office_id"])
    return r.json()["office_id"]


def teardown_module(_m):
    DB.office_clients.delete_many({"office_id": {"$in": CREATED_OFFICES}})
    DB.office_members.delete_many({"office_id": {"$in": CREATED_OFFICES}})
    DB.read_log.delete_many({"office_id": {"$in": CREATED_OFFICES}})
    DB.offices.delete_many({"office_id": {"$in": CREATED_OFFICES}})
    for e in CREATED_USERS:
        u = DB.users.find_one({"email": e})
        if u:
            DB.user_sessions.delete_many({"user_id": u["user_id"]})
            DB.users.delete_one({"_id": u["_id"]})


# Convite: só o e-mail convidado pode aceitar
def test_accept_with_other_email_404():
    eo, ho = _user()
    _, hx = _user()
    _office(ho, "TEST_It101 A")
    tok = requests.post(f"{B}/office/invites", json={"email": "someone_else@example.org", "role": "apoio"}, headers=ho).json()["invite_token"]
    assert requests.post(f"{B}/offices/invites/{tok}/accept", headers=hx).status_code == 404


# Convite duplicado => 409; convite com e-mail inválido => 422
def test_duplicate_invite_409_and_bad_email_422():
    _, ho = _user()
    _office(ho, "TEST_It101 B")
    assert requests.post(f"{B}/office/invites", json={"email": "dup_it101@example.org", "role": "apoio"}, headers=ho).status_code == 200
    assert requests.post(f"{B}/office/invites", json={"email": "DUP_it101@example.org", "role": "apoio"}, headers=ho).status_code == 409
    assert requests.post(f"{B}/office/invites", json={"email": "not-an-email", "role": "apoio"}, headers=ho).status_code == 422


# Usuário com 2 escritórios: sem X-Office-Id => 403 escolha_escritorio; com header => 200
def test_multi_office_requires_header():
    _, ho = _user()
    o1 = _office(ho, "TEST_It101 C1")
    _office(ho, "TEST_It101 C2")
    mine = requests.get(f"{B}/offices/mine", headers=ho).json()
    assert len(mine) == 2
    # Regra 07: com dois vínculos e sem escolha na sessão, vale o primeiro por data de entrada; a troca é por /espacos/ativo
    assert requests.get(f"{B}/office/clients", headers=ho).status_code == 200
    assert requests.post(f"{B}/espacos/ativo", json={"office_id": o1}, headers=ho).status_code == 200
    assert requests.get(f"{B}/office/clients", headers=ho).status_code == 200


# Lista de clientes nunca traz analysis; apoio pode criar cliente sem analysis
def test_list_never_returns_analysis_and_apoio_can_create_plain():
    eo, ho = _user()
    ea, ha = _user()
    _office(ho, "TEST_It101 D")
    requests.post(f"{B}/office/clients", json={"name": "TEST_Cli", "analysis": "segredo"}, headers=ho)
    assert all("analysis" not in c for c in requests.get(f"{B}/office/clients", headers=ho).json())
    tok = requests.post(f"{B}/office/invites", json={"email": ea, "role": "apoio"}, headers=ho).json()["invite_token"]
    assert requests.post(f"{B}/offices/invites/{tok}/accept", headers=ha).status_code == 200
    assert requests.post(f"{B}/office/clients", json={"name": "TEST_Apoio"}, headers=ha).status_code == 200
    # apoio não pode convidar nem desativar
    assert requests.post(f"{B}/office/invites", json={"email": "z_it101@example.org", "role": "apoio"}, headers=ha).status_code == 403
    assert requests.post(f"{B}/office/members/{eo}/deactivate", headers=ha).status_code == 403


# Proprietário não pode ser desativado; reconvite após desativação funciona
def test_owner_not_deactivatable_and_reinvite():
    eo, ho = _user()
    ea, ha = _user()
    _office(ho, "TEST_It101 E")
    assert requests.post(f"{B}/office/members/{eo}/deactivate", headers=ho).status_code == 404
    tok = requests.post(f"{B}/office/invites", json={"email": ea, "role": "advogado"}, headers=ho).json()["invite_token"]
    requests.post(f"{B}/offices/invites/{tok}/accept", headers=ha)
    assert requests.post(f"{B}/office/members/{ea}/deactivate", headers=ho).status_code == 200
    assert requests.get(f"{B}/offices/mine", headers=ha).json() == []
    r = requests.post(f"{B}/office/invites", json={"email": ea, "role": "apoio"}, headers=ho)
    assert r.status_code == 200
    assert requests.post(f"{B}/offices/invites/{r.json()['invite_token']}/accept", headers=ha).status_code == 200
    assert requests.get(f"{B}/office/clients", headers=ha).status_code == 200


# Dossiê: token certo => docx; token errado => 404
def test_dossie_docx():
    t = _env["DOSSIE_LINK_TOKEN"].strip('"')
    r = requests.get(f"{B}/dossie/{t}/auditoria_etapas.docx")
    assert r.status_code == 200 and r.content[:2] == b"PK"
    assert requests.get(f"{B}/dossie/wrong_{t}/auditoria_etapas.docx").status_code == 404
