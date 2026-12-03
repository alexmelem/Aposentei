"""Emenda de duas camadas + quatro propriedades (P1, P4): T-MDB-01, T-MDB-02, T-MDB-08, T-MDB-09 (a–e), validação de esquema e índices obrigatórios."""
import ast
import concurrent.futures as cf
import inspect
import multiprocessing as mp
import sys
import uuid
from datetime import datetime, timezone

import pytest
import requests
from pymongo import MongoClient
from pymongo.errors import WriteError

sys.path.insert(0, "/app/backend")
B = "http://localhost:8001/api"
_env = dict(l.strip().split("=", 1) for l in open("/app/backend/.env") if "=" in l and not l.startswith("#"))
DB = MongoClient(_env["MONGO_URL"].strip('"'))[_env["DB_NAME"].strip('"')]


def _setup():
    email = f"test_mdb_{uuid.uuid4().hex[:8]}@example.org"
    r = requests.post(f"{B}/auth/signup", json={"email": email, "password": "Senha12345!", "name": "TEST Mdb Quatro", "phone": "11987654321", "accept_terms": True})
    h = {"Authorization": f"Bearer {r.json()['session_token']}"}
    oid = requests.post(f"{B}/offices", json={"name": "TEST Mdb", "kind": "escritorio"}, headers=h).json()["office_id"]
    cid = requests.post(f"{B}/office/cases", json={"title": "Caso mdb"}, headers=h).json()["case_id"]
    return email, h, oid, cid


def _cleanup(email, oid):
    for c in ("artifact_versions", "artifacts", "integrity_checks", "case_events", "office_cases", "office_members", "read_log", "offices"):
        DB[c].delete_many({"office_id": oid})
    DB.users.delete_one({"email": email})


def _ver(h, cid, i=0, tipo="calculo"):
    return requests.post(f"{B}/office/cases/{cid}/versions", json={"artifact_type": tipo, "content": {"i": i}, "memory": {"m": i}, "norm_version": "2026-12"}, headers=h)


def _writer(args):
    h, cid, start = args
    with cf.ThreadPoolExecutor(8) as ex:
        return list(ex.map(lambda i: _ver(h, cid, i).json()["version"], range(start, start + 50)))


@pytest.fixture
def caso():
    e, h, o, c = _setup()
    yield h, o, c
    _cleanup(e, o)


def test_t_mdb_01_cem_versoes_dois_processos(caso):
    h, o, c = caso
    with mp.get_context("spawn").Pool(2) as pool:
        nums = sum(pool.map(_writer, [(h, c, 0), (h, c, 50)]), [])
    assert sorted(nums) == list(range(1, 101))


def test_t_mdb_02_numeracao_sem_contagem_nem_leitura_previa():
    import server
    fn = ast.parse(inspect.getsource(server._artifact_next))
    src = ast.dump(fn)
    for proibido in ("count_documents", "'sort'", "'max'", "estimated_document_count"):
        assert proibido not in src
    assert "find_one_and_update" in src and "'$inc'" in src


def test_t_mdb_08_sem_rota_de_atualizacao_ou_exclusao():
    import server
    for r in server.app.routes:
        if any(k in getattr(r, "path", "") for k in ("version", "artifact")):
            assert not (set(getattr(r, "methods", set())) & {"PUT", "PATCH", "DELETE"}), r.path


def test_t_mdb_08b_alteracao_cria_versao_nova_e_anterior_intacta(caso):
    h, o, c = caso
    v1 = _ver(h, c, 1).json()
    v2 = _ver(h, c, 2).json()
    assert v2["version"] == 2 and v2["artifact_id"] == v1["artifact_id"]
    assert DB.artifact_versions.find_one({"version_id": v1["version_id"]})["hash"] == v1["hash"]


def test_t_mdb_09_cadeia_detecta_adulteracao_direta(caso):
    h, o, c = caso
    a = _ver(h, c, 1).json()["artifact_id"]
    _ver(h, c, 2)
    ok = requests.get(f"{B}/office/artifacts/{a}/verify", headers=h).json()
    assert ok["estado"] == "integro" and ok["achados"] == []  # 09d
    DB.artifact_versions.update_one({"artifact_id": a, "version": 1}, {"$set": {"content": {"i": "trocado no banco"}}})
    r = requests.get(f"{B}/office/artifacts/{a}/verify", headers=h).json()
    assert r["estado"] == "adulterado" and any(x["tipo"] == "hash_divergente" and x["numero"] == 1 for x in r["achados"])  # 09
    DB.artifact_versions.update_one({"artifact_id": a, "version": 2}, {"$set": {"memory": {"m": 999}}})
    r = requests.get(f"{B}/office/artifacts/{a}/verify", headers=h).json()
    assert any(x["numero"] == 2 for x in r["achados"])  # 09b
    v = DB.artifact_versions.find_one({"artifact_id": a, "version": 2}, {"_id": 0})
    DB.artifact_versions.insert_one({**v, "version_id": "vr_TESTfora", "version": 99})
    r = requests.get(f"{B}/office/artifacts/{a}/verify", headers=h).json()
    assert any(x["tipo"] == "numero_fora_de_sequencia" for x in r["achados"])  # 09c
    assert DB.integrity_checks.count_documents({"artifact_id": a}) >= 4  # cada verificação fica registrada


def test_t_mdb_09e_artefato_sem_versao_incompleto():
    import asyncio
    import server
    from motor.motor_asyncio import AsyncIOMotorClient

    async def t():
        orig = server.db  # cliente próprio neste laço (outros módulos de teste fecham o laço anterior)
        server.db = AsyncIOMotorClient(server.os.environ["MONGO_URL"])[server.os.environ["DB_NAME"]]
        try:
            return await server.verificar_artefato("af_inexistente")
        finally:
            server.db = orig
    assert asyncio.run(t())["estado"] == "incompleto"


def test_validacao_de_esquema_recusa_versao_sem_hash_ou_norma():
    base = {"office_id": "of_TEST", "version_id": "vr_TESTx", "artifact_id": "af_TESTx", "case_id": "cs_TESTx", "artifact_type": "calculo", "version": 1,
            "content": {}, "memory": {}, "author_id": "u", "created_at": datetime.now(timezone.utc)}
    for bad in ({**base, "norm_version": "2026-12"}, {**base, "hash": "f" * 64}, {**base, "hash": "f" * 64, "norm_version": "2026-12", "extra": 1}):
        with pytest.raises(WriteError):
            DB.artifact_versions.insert_one(bad)
    with pytest.raises(WriteError):
        DB.office_clients.insert_one({"client_id": "oc_TESTx", "name": "Sem escritório"})


def test_indices_obrigatorios_existem():
    import server
    for c, names in server.REQUIRED_INDEXES.items():
        have = DB[c].index_information()
        assert all(n in have for n in names), (c, names, list(have))


def test_ancoragem_hash_nos_metadados_de_entrega(caso):
    h, o, c = caso
    v = _ver(h, c, 1).json()
    m = requests.get(f"{B}/office/versions/{v['version_id']}/entrega", headers=h).json()
    assert m["hash_hmac_sha256"] == v["hash"] and m["versao"] == 1 and m["base_normativa"] == "2026-12"


def test_repositorio_recusa_sem_escritorio():
    import server
    with pytest.raises(server.OfficeScopeError):
        server._repo({})
