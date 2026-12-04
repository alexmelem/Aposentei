"""Iteração 102: bordas da Etapa 2 (acervo/versões, papéis, isolamento) e Etapa 3 (protocolos via API) — via URL pública."""
import os
import uuid

import pytest
import requests
from pymongo import MongoClient

_fe = dict(l.strip().split("=", 1) for l in open("/app/frontend/.env") if "=" in l and not l.startswith("#"))
BASE = (os.environ.get("EXPO_BACKEND_URL") or _fe["EXPO_PUBLIC_BACKEND_URL"].strip('"')).rstrip("/")
B = f"{BASE}/api"
_env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l and not l.startswith("#"))
DB = MongoClient(_env["MONGO_URL"].strip('"'))[_env["DB_NAME"].strip('"')]

CREATED = {"emails": [], "offices": [], "cases": []}


def _user(tag):
    email = f"test_it102_{tag}_{uuid.uuid4().hex[:8]}@example.org"
    r = requests.post(f"{B}/auth/signup", json={"email": email, "password": "Senha12345!", "name": f"TEST It102 {tag}", "phone": "11987654321", "accept_terms": True})
    assert r.status_code == 200, r.text
    CREATED["emails"].append(email)
    return email, {"Authorization": f"Bearer {r.json()['session_token']}"}


def _office(h):
    oid = requests.post(f"{B}/offices", json={"name": "TEST It102 Escritorio", "kind": "escritorio"}, headers=h).json()["office_id"]
    CREATED["offices"].append(oid)
    return oid


def _case(h, oid, title="TEST caso it102"):
    r = requests.post(f"{B}/office/cases", json={"title": title}, headers={**h, "X-Office-Id": oid})
    assert r.status_code == 200, r.text
    cid = r.json()["case_id"]
    CREATED["cases"].append(cid)
    return cid


def _ver(h, oid, cid, **kw):
    body = {"norm_version": "2026-12", "artifact_type": "calculo", "content": {"rmi": "1518.00"}, "memory": {"regra": "media"}, "norm_version": "2026-12", **kw}
    return requests.post(f"{B}/office/cases/{cid}/versions", json=body, headers={**h, "X-Office-Id": oid})


def _member(owner_h, oid, role):
    email, h = _user(role)
    tok = requests.post(f"{B}/office/invites", json={"email": email, "role": role}, headers={**owner_h, "X-Office-Id": oid}).json()["invite_token"]
    assert requests.post(f"{B}/offices/invites/{tok}/accept", headers=h).status_code == 200
    return {**h, "X-Office-Id": oid}


@pytest.fixture(scope="module")
def env():
    e, h = _user("owner")
    oid = _office(h)
    oh = {**h, "X-Office-Id": oid}
    cid = _case(h, oid)
    assert _ver(h, oid, cid).status_code == 200
    apoio = _member(h, oid, "apoio")
    adv = _member(h, oid, "advogado")
    comp = _member(h, oid, "compliance")
    cont = _member(h, oid, "contabil")
    yield {"oh": oh, "oid": oid, "cid": cid, "apoio": apoio, "advogado": adv, "compliance": comp, "contabil": cont, "h": h}
    for c in ("artifact_versions", "case_events", "office_cases", "office_members", "read_log", "office_clients", "offices"):
        DB[c].delete_many({"office_id": {"$in": CREATED["offices"]}})
    for cid in CREATED["cases"]:
        DB.counters.delete_many({"_id": {"$regex": f"^(v|ev):{cid}"}})
    DB.user_sessions.delete_many({"user_id": {"$in": [u["user_id"] for u in DB.users.find({"email": {"$in": CREATED['emails']}}, {"user_id": 1})]}})
    DB.users.delete_many({"email": {"$in": CREATED["emails"]}})


# Etapa 2 — papel apoio
def test_apoio_nao_grava_versao(env):
    r = requests.post(f"{B}/office/cases/{env['cid']}/versions", json={"norm_version": "2026-12", "artifact_type": "calculo", "content": {"a": 1}, "memory": {"b": 1}}, headers=env["apoio"])
    assert r.status_code == 403 and r.json()["detail"] == "apoio_sem_conteudo"


def test_apoio_nao_ve_content_memory(env):
    r = requests.get(f"{B}/office/cases/{env['cid']}", headers=env["apoio"])
    assert r.status_code == 200
    vs = r.json()["versions"]
    assert len(vs) == 1 and "content" not in vs[0] and "memory" not in vs[0] and vs[0]["hash"]


def test_apoio_get_nao_gera_read_log(env):
    before = DB.read_log.count_documents({"office_id": env["oid"], "role": "apoio"})
    requests.get(f"{B}/office/cases/{env['cid']}", headers=env["apoio"])
    assert DB.read_log.count_documents({"office_id": env["oid"], "role": "apoio"}) == before


@pytest.mark.parametrize("role", ["advogado", "compliance", "contabil"])
def test_sensivel_ve_content_e_loga(env, role):
    before = DB.read_log.count_documents({"office_id": env["oid"], "role": role, "resource": "office_case.versions"})
    r = requests.get(f"{B}/office/cases/{env['cid']}", headers=env[role])
    assert r.status_code == 200 and r.json()["versions"][0]["content"] == {"rmi": "1518.00"} and "_id" not in r.json()["versions"][0]
    assert DB.read_log.count_documents({"office_id": env["oid"], "role": role, "resource": "office_case.versions"}) == before + 1


# Etapa 2 — exportação só para papéis sensíveis
def test_export_apoio_403(env):
    r = requests.get(f"{B}/office/cases/{env['cid']}/export", headers=env["apoio"])
    assert r.status_code == 403 and r.json()["detail"] == "sem_permissao"


@pytest.mark.parametrize("role", ["oh", "advogado", "compliance", "contabil"])
def test_export_sensivel_200(env, role):
    r = requests.get(f"{B}/office/cases/{env['cid']}/export", headers=env[role])
    assert r.status_code == 200 and len(r.json()["manifesto"]["arquivos"]) == 1 and len(r.json()["manifesto"]["sha256_conjunto"]) == 64


def test_advogado_grava_versao_numerada(env):
    r = _ver(env["advogado"], env["oid"], env["cid"], content={"rmi": "1600.00"})
    assert r.status_code == 200 and r.json()["version"] == 2


# Etapa 2 — listagem isolada por escritório
def test_lista_casos_so_do_escritorio(env):
    e2, h2 = _user("other")
    o2 = _office(h2)
    c2 = _case(h2, o2, "TEST caso outro")
    mine = [c["case_id"] for c in requests.get(f"{B}/office/cases", headers=env["oh"]).json()]
    other = [c["case_id"] for c in requests.get(f"{B}/office/cases", headers={**h2, "X-Office-Id": o2}).json()]
    assert env["cid"] in mine and c2 not in mine and other == [c2]
    # cabeçalho forjado com escritório alheio é ignorado (TISO-03): a lista continua só do espaço da sessão
    assert [c["case_id"] for c in requests.get(f"{B}/office/cases", headers={**h2, "X-Office-Id": env["oid"]}).json()] == [c2]
    assert requests.get(f"{B}/office/cases/{env['cid']}/verify", headers={**h2, "X-Office-Id": o2}).status_code == 404
    assert requests.get(f"{B}/office/cases/{env['cid']}/export", headers={**h2, "X-Office-Id": o2}).status_code == 404


def test_sem_escritorio_403():
    e, h = _user("noofc")
    assert requests.get(f"{B}/office/cases", headers=h).status_code == 403


def test_caso_inexistente_404(env):
    assert requests.get(f"{B}/office/cases/cs_naoexiste/verify", headers=env["oh"]).status_code == 404
    assert _ver(env["h"], env["oid"], "cs_naoexiste").status_code == 404


def test_caso_titulo_curto_422(env):
    assert requests.post(f"{B}/office/cases", json={"title": "x"}, headers=env["oh"]).status_code == 422


def test_conteudo_com_chave_dolar_nao_500(env):
    r = _ver(env["h"], env["oid"], env["cid"], content={"$set": 1})
    assert r.status_code != 500, r.text


# Etapa 3 — protocolos via API
def test_protocolos_quatro_totais_sem_total_geral():
    _, h = _user("proto")
    r = requests.get(f"{B}/protocolos", headers=h)
    assert r.status_code == 200
    d = r.json()
    assert {p["id"]: p["total"] for p in d["protocolos"]} == {"documental": 106, "pagamento": 21, "exposicao": 24, "auto_infracao": 18}
    assert d["protocolos"][0]["por_documento"] == {"CNIS": 48, "PPP_FORMAL": 30, "PPP_CONTEUDO": 28}
    flat = str({k: v for k, v in d.items() if k != "protocolos"})
    assert "169" not in flat and not {"total", "total_geral", "soma"} & set(d.keys())
    assert d["provisorio"] is True and d["aviso"]


def test_protocolos_exige_auth():
    assert requests.get(f"{B}/protocolos").status_code == 401


def test_avaliar_inexistente_404():
    _, h = _user("proto2")
    r = requests.post(f"{B}/protocolos/naoexiste/avaliar", json={"estados": {}}, headers=h)
    assert r.status_code == 404 and r.json()["detail"] == "protocolo_inexistente"
    assert requests.get(f"{B}/protocolos/naoexiste", headers=h).status_code == 404


def test_avaliar_cascata_api():
    _, h = _user("proto3")
    r = requests.post(f"{B}/protocolos/documental/avaliar", json={"estados": {"CN-01": "impedido"}}, headers=h).json()
    assert r["total"] == 106 and r["estados"]["CN-48"] == "impedido_documento" and r["estados"]["PF-01"] == "nao_verificavel"
