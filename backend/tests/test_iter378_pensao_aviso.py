# Iter378: _pensao_aviso_prazo() chamado direto — e-mail ao responsável 7 e 2 dias antes do fim do prazo da pensão, uma vez por data
import asyncio
import os
import sys
import uuid
from datetime import datetime, timedelta

import pytest
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
sys.path.insert(0, "/app/backend")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]


@pytest.fixture(scope="module")
def env():
    import server  # noqa
    hoje = datetime.now(server.TZ).date()
    d7, d2 = (hoje + timedelta(days=7)).isoformat(), (hoje + timedelta(days=2)).isoformat()
    alheios = db.office_agenda.count_documents({"ref": {"$regex": "^pensao(90|180):"}, "data": {"$in": [d7, d2]}, "status": "marcado", "removido_em": None,
                                                "office_id": {"$ne": "TEST_of378av"}})
    if alheios:
        pytest.skip(f"{alheios} lembretes reais de pensão em hoje+7/hoje+2: não rodar para não enviar e-mail real")
    k = uuid.uuid4().hex[:8]
    uid = f"TEST_u378av_{k}"
    db.users.insert_one({"user_id": uid, "email": "delivered@resend.dev", "name": "TEST Aviso Pensao", "created_at": datetime.utcnow()})
    base = {"office_id": "TEST_of378av", "hora": "09:00", "tipo": "prazo", "status": "marcado", "removido_em": None, "responsavel": uid, "obs": "Óbito em x. TEST", "avisos_pensao": []}
    rows = [
        {**base, "ag_id": f"ag_T{k}a", "ref": f"pensao90:TEST_c{k}a", "data": d7, "titulo": "Fim dos 90 dias da pensão · TEST A"},
        {**base, "ag_id": f"ag_T{k}b", "ref": f"pensao180:TEST_c{k}b", "data": d2, "titulo": "Fim dos 180 dias da pensão · TEST B"},
        {**base, "ag_id": f"ag_T{k}c", "ref": f"pensao90:TEST_c{k}c", "data": d7, "titulo": "TEST já avisado", "avisos_pensao": [7]},
        {**base, "ag_id": f"ag_T{k}d", "ref": f"pensao90:TEST_c{k}d", "data": d2, "titulo": "TEST apagado", "removido_em": datetime.utcnow(), "removido_por": uid},
        {**base, "ag_id": f"ag_T{k}e", "ref": f"pensao90:TEST_c{k}e", "data": (hoje + timedelta(days=5)).isoformat(), "titulo": "TEST faltam 5"},
    ]
    db.office_agenda.insert_many([dict(r) for r in rows])
    calls = []
    real = server.send_email

    async def spy(**kw):
        r = await real(**kw)
        calls.append({"to": kw["to"], "subject": kw["subject"], "id": r})
        return r

    server.send_email = spy
    yield {"server": server, "k": k, "uid": uid, "calls": calls}
    server.send_email = real
    db.office_agenda.delete_many({"ag_id": {"$in": [r["ag_id"] for r in rows]}})
    db.notifications.delete_many({"user_id": uid})
    db.users.delete_one({"user_id": uid})


LOOP = asyncio.new_event_loop()  # um só loop: o client do motor fica preso ao 1º loop usado


def _run(server):
    LOOP.run_until_complete(server._pensao_aviso_prazo())


def test_avisa_7_e_2(env):
    _run(env["server"])
    k, calls = env["k"], env["calls"]
    print("CALLS:", calls)
    assert len(calls) == 2, calls
    assert {c["subject"].split(":")[0] for c in calls} == {"Prazo da pensão em 7 dias", "Prazo da pensão em 2 dias"}
    assert all(c["to"] == "delivered@resend.dev" for c in calls)
    a = db.office_agenda.find_one({"ag_id": f"ag_T{k}a"})
    b = db.office_agenda.find_one({"ag_id": f"ag_T{k}b"})
    assert a["avisos_pensao"] == [7] and b["avisos_pensao"] == [2]
    assert db.office_agenda.find_one({"ag_id": f"ag_T{k}e"})["avisos_pensao"] == []
    assert db.notifications.count_documents({"user_id": env["uid"]}) == 2


def test_email_id(env):
    ids = [c["id"] for c in env["calls"]]
    print("EMAIL IDS:", ids)
    assert all(ids), ids


def test_uma_vez_por_data(env):
    n = len(env["calls"])
    _run(env["server"])
    assert len(env["calls"]) == n
