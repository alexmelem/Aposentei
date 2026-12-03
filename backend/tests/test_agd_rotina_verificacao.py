"""Rotina de verificação agendada com alerta: T-AGD-01 a T-AGD-09 (trabalho isolado do agendador, com job próprio de teste)."""
import asyncio
import sys
import uuid
from datetime import timedelta

sys.path.insert(0, "/app/backend")
import server  # noqa: E402

from motor.motor_asyncio import AsyncIOMotorClient  # noqa: E402

_LOOP = asyncio.new_event_loop()
db = server.db


def run(coro):
    global db
    asyncio.set_event_loop(_LOOP)
    if getattr(server, "_agd_test_loop", None) is not _LOOP:
        # cliente próprio no laço deste módulo (outros módulos fecham o laço anterior)
        server.db = AsyncIOMotorClient(server.os.environ["MONGO_URL"])[server.os.environ["DB_NAME"]]
        server._agd_test_loop = _LOOP
        db = server.db
        server._notify_admin_bg = lambda *a, **k: None  # testes não enviam e-mail real
    return _LOOP.run_until_complete(coro)


async def _mk_office(n_versions=1, tamper=False):
    oid = f"of_TESTagd{uuid.uuid4().hex[:8]}"
    await db.offices.insert_one({"office_id": oid, "name": "TEST agd", "kind": "escritorio", "created_at": server.now_utc(), "active": True})
    aid = f"af_TESTagd{uuid.uuid4().hex[:8]}"
    await db.artifacts.insert_one({"artifact_id": aid, "office_id": oid, "case_id": f"cs_TESTagd{aid}", "artifact_type": "calculo", "proximo_numero": n_versions, "created_at": server.now_utc()})
    for i in range(1, n_versions + 1):
        v = {"office_id": oid, "version_id": f"vr_TESTagd{uuid.uuid4().hex[:8]}", "artifact_id": aid, "case_id": f"cs_TESTagd{aid}", "artifact_type": "calculo", "version": i,
             "content": {"i": i}, "memory": {"m": i}, "norm_version": "2026-12", "author_id": "u", "created_at": server.now_utc()}
        v["hash"] = server._version_hash(v)
        await db.artifact_versions.insert_one(v)
    if tamper:
        await db.artifact_versions.update_one({"artifact_id": aid, "version": 1}, {"$set": {"content": {"i": "x"}}})
    return oid, aid


async def _clean(job, oids):
    for c in ("artifact_versions", "artifacts", "integrity_checks", "offices"):
        await db[c].delete_many({"office_id": {"$in": oids}})
    for c in ("integrity_alerts", "integrity_runs"):
        await db[c].delete_many({"job": job})
    await db.job_locks.delete_one({"_id": job})
    await db.job_cursors.delete_one({"_id": job})


def _job():
    return f"TESTjob_{uuid.uuid4().hex[:6]}"


def test_agd_01_duas_rodadas_simultaneas():
    async def t():
        job = _job()
        oid, _ = await _mk_office()
        try:
            r = await asyncio.gather(server.integrity_round(job), server.integrity_round(job))
            assert sorted(x["status"] for x in r) == ["concluida", "ignorada"]
        finally:
            await _clean(job, [oid])
    run(t())


def test_agd_02_03_cursor_retoma_e_volta_ao_inicio():
    async def t():
        job = _job()
        oids = [(await _mk_office())[0] for _ in range(3)]
        try:
            await db.job_cursors.update_one({"_id": job}, {"$set": {"last_office_id": min(oids)[:-1]}}, upsert=True)  # começa antes dos 3
            r1 = await server.integrity_round(job, batch=1, stop_after_batches=1)
            c1 = (await db.job_cursors.find_one({"_id": job}))["last_office_id"]
            assert r1["status"] == "parcial" and c1 == sorted(oids)[0]
            r2 = await server.integrity_round(job, batch=50)
            assert r2["status"] == "concluida"
            ch = await db.integrity_checks.count_documents({"office_id": sorted(oids)[0]})
            assert ch == 1  # o 1º lote não foi reprocessado
            c2 = await db.job_cursors.find_one({"_id": job})
            assert c2["last_office_id"] == "" and c2.get("last_completed_at")
        finally:
            await _clean(job, oids)
    run(t())


def test_agd_04_05_alerta_unico_e_sem_alerta_quando_integro():
    async def t():
        job = _job()
        bad, _ = await _mk_office(tamper=True)
        good, _ = await _mk_office()
        try:
            await server.integrity_round(job)
            await server.integrity_round(job)
            assert await db.integrity_alerts.count_documents({"job": job, "office_id": bad}) == 1
            assert await db.integrity_alerts.count_documents({"job": job, "office_id": good}) == 0
            assert await db.integrity_runs.count_documents({"job": job, "status": "concluida"}) == 2  # resumo gravado
        finally:
            await _clean(job, [bad, good])
    run(t())


def test_agd_06_rotina_parada_gera_alerta_alto():
    async def t():
        job = _job()
        try:
            await db.job_cursors.update_one({"_id": job}, {"$set": {"last_completed_at": server.now_utc() - timedelta(hours=60)}}, upsert=True)
            assert await server.integrity_stale_check(job) is True
            a = await db.integrity_alerts.find_one({"job": job, "tipo": "rotina_parada"})
            assert a["severidade"] == "alta"
        finally:
            await _clean(job, [])
    run(t())


def test_agd_07_falha_de_envio_nao_aborta():
    async def t():
        job = _job()
        bad, _ = await _mk_office(tamper=True)
        orig = server._notify_admin_bg
        server._notify_admin_bg = lambda *a, **k: (_ for _ in ()).throw(RuntimeError("smtp fora"))
        try:
            r = await server.integrity_round(job)
            assert r["status"] == "concluida"
            assert (await db.integrity_alerts.find_one({"job": job}))["envio_falhou"]
        finally:
            server._notify_admin_bg = orig
            await _clean(job, [bad])
    run(t())


def test_agd_08_trava_vencida_e_adquirida():
    async def t():
        job = _job()
        try:
            await db.job_locks.update_one({"_id": job}, {"$set": {"run_id": "travado", "locked_until": server.now_utc() - timedelta(minutes=1)}}, upsert=True)
            assert (await server.integrity_round(job))["status"] == "concluida"
        finally:
            await _clean(job, [])
    run(t())


def test_agd_09_rodada_nao_altera_versao():
    async def t():
        job = _job()
        oid, aid = await _mk_office(n_versions=3)
        try:
            before = [v async for v in db.artifact_versions.find({"artifact_id": aid}).sort("version", 1)]
            await server.integrity_round(job)
            after = [v async for v in db.artifact_versions.find({"artifact_id": aid}).sort("version", 1)]
            assert before == after
        finally:
            await _clean(job, [oid])
    run(t())
