"""Iteração 102: integridade sob concorrência e remoção de versão (deve reprovar). Via URL pública."""
import concurrent.futures as cf
import uuid

import requests
from pymongo import MongoClient

_fe = dict(l.strip().split("=", 1) for l in open("/app/frontend/.env") if "=" in l)
B = _fe["EXPO_PUBLIC_BACKEND_URL"].strip('"').rstrip("/") + "/api"
_env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l and not l.startswith("#"))
DB = MongoClient(_env["MONGO_URL"].strip('"'))[_env["DB_NAME"].strip('"')]


def _setup():
    email = f"test_it102c_{uuid.uuid4().hex[:8]}@example.org"
    h = {"Authorization": f"Bearer {requests.post(f'{B}/auth/signup', json={'email': email, 'password': 'Senha12345!', 'name': 'TEST It102c', 'phone': '11987654321', 'accept_terms': True}).json()['session_token']}"}
    oid = requests.post(f"{B}/offices", json={"name": "TEST It102c", "kind": "escritorio"}, headers=h).json()["office_id"]
    cid = requests.post(f"{B}/office/cases", json={"title": "TEST caso c"}, headers=h).json()["case_id"]
    return email, h, oid, cid


def _cleanup(email, oid, cid):
    for c in ("artifact_versions", "case_events", "office_cases", "office_members", "read_log", "offices"):
        DB[c].delete_many({"office_id": oid})
    DB.counters.delete_many({"_id": {"$regex": f"^(v|ev):{cid}"}})
    u = DB.users.find_one({"email": email})
    DB.user_sessions.delete_many({"user_id": u["user_id"]})
    DB.users.delete_one({"email": email})


def _ver(h, cid, i):
    return requests.post(f"{B}/office/cases/{cid}/versions", json={"norm_version": "2026-12", "artifact_type": "calculo", "content": {"i": i}, "memory": {"r": 1}}, headers=h)


def test_cadeia_integra_apos_gravacoes_concorrentes():
    e, h, o, c = _setup()
    try:
        with cf.ThreadPoolExecutor(10) as ex:
            assert all(r.status_code == 200 for r in ex.map(lambda i: _ver(h, c, i), range(20)))
        r = requests.get(f"{B}/office/cases/{c}/verify", headers=h).json()
        assert r["ok"] is True, f"falso positivo de adulteração após escrita concorrente: {r['falhas']}"
    finally:
        _cleanup(e, o, c)


def test_remocao_de_versao_reprovada():
    e, h, o, c = _setup()
    try:
        _ver(h, c, 1)
        _ver(h, c, 2)
        DB.artifact_versions.delete_one({"case_id": c, "version": 1})
        r = requests.get(f"{B}/office/cases/{c}/verify", headers=h).json()
        assert r["ok"] is False, "versão apagada do banco não é detectada pela verificação"
    finally:
        _cleanup(e, o, c)
