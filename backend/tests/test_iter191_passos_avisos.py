"""Iter191: passos marcáveis (/api/passos), avisos de acompanhamento do assinante (_assinante, _acomp_avisar, _acompanhamento_once,
_motor_guardar consumidor) e adesão sem apoio jurídico (410). Cria só dados TEST_ e apaga por id. Rode com -n 0."""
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
import server as S  # noqa: E402

BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
LOOP = asyncio.new_event_loop()
E = {}
C = {"refs": [], "uids": [], "pedidos": [], "rids": []}


def run(coro):
    return LOOP.run_until_complete(coro)


def _login_cli():
    r = requests.post(f"{BASE}/auth/senha/entrar", json={"cpf": "99856982901", "senha": "teste123"}, timeout=30)
    assert r.status_code == 200, r.text
    j = r.json()
    return {"Authorization": f"Bearer {j.get('session_token') or j.get('token')}"}, (j.get("user") or {}).get("user_id")


@pytest.fixture(scope="module", autouse=True)
def setup():
    r = requests.post(f"{BASE}/auth/login", json={"email": "equipe@inssfacil.com", "password": "EquipeINSS2026"}, timeout=30)
    assert r.status_code == 200, r.text
    E["adm"] = {"Authorization": f"Bearer {r.json()['session_token']}"}
    E["cli"], E["cli_uid"] = _login_cli()
    # assinante TEST_ (consumidor com a assinatura paga) e não assinante TEST_
    for k in ("sub", "nosub"):
        uid = f"user_TEST_{uuid.uuid4().hex[:8]}"
        DB.users.insert_one({"user_id": uid, "email": f"TEST_{uid}@exemplo.com", "name": f"TEST_{k}", "created_at": datetime.now(timezone.utc)})
        C["uids"].append(uid)
        E[k] = uid
    pid = f"TEST_ped_{uuid.uuid4().hex[:8]}"
    DB.servico_pedidos.insert_one({"pedido_id": pid, "user_id": E["sub"], "slug": S.ILIM_PF, "status": "pago",
                                   "pago_ate": datetime.now(timezone.utc) + timedelta(days=20), "paid_at": datetime.now(timezone.utc), "plano": "ilim_consumidor"})
    C["pedidos"].append(pid)
    yield
    for ref in C["refs"]:
        DB.passos_feitos.delete_many({"ref": ref, "user_id": {"$in": [E["cli_uid"], *C["uids"]]}})
    DB.servico_pedidos.delete_many({"pedido_id": {"$in": C["pedidos"]}})
    DB.motor_resultados.delete_many({"rid": {"$in": C["rids"]}})
    DB.notifications.delete_many({"user_id": {"$in": C["uids"]}})
    DB.acomp_avisos.delete_many({"user_id": {"$in": C["uids"]}})
    DB.users.delete_many({"user_id": {"$in": C["uids"]}})
    LOOP.close()


# ---- Adesão: apoio jurídico encerrado
def test_adhesion_with_lawyer_410():
    r = requests.post(f"{BASE}/adhesion", headers=E["cli"], json={"with_lawyer": True, "accepted": True, "authorize_discount": True, "plan": "aposentadoria", "benefit": "aposentadoria"}, timeout=30)
    assert r.status_code in (410, 422), r.text
    if r.status_code == 422:
        pytest.fail(f"payload inválido para AdhesionIn: {r.text}")
    assert r.json()["detail"] == "apoio_juridico_encerrado"


# ---- Passos marcáveis
def test_passos_get_vazio():
    ref = f"TEST_ref_{uuid.uuid4().hex[:6]}"
    C["refs"].append(ref)
    r = requests.get(f"{BASE}/passos/{ref}", headers=E["cli"], timeout=30)
    assert r.status_code == 200 and r.json() == {"feitos": []}


def test_passos_put_filtra_e_persiste_e_isola():
    ref = f"TEST_ref_{uuid.uuid4().hex[:6]}"
    C["refs"].append(ref)
    r = requests.put(f"{BASE}/passos/{ref}", headers=E["cli"], json={"feitos": [0, 1, 9], "total": 3, "titulo": "TEST rel", "url": "/servico/x"}, timeout=30)
    assert r.status_code == 200, r.text
    assert r.json() == {"feitos": [0, 1], "faltam": 1}
    g = requests.get(f"{BASE}/passos/{ref}", headers=E["cli"], timeout=30).json()
    assert g["feitos"] == [0, 1]
    o = requests.get(f"{BASE}/passos/{ref}", headers=E["adm"], timeout=30).json()
    assert o["feitos"] == []
    d = DB.passos_feitos.find_one({"user_id": E["cli_uid"], "ref": ref})
    assert d["url"] == "/servico/x" and d["total"] == 3


def test_passos_url_externa_descartada_e_total_invalido():
    ref = f"TEST_ref_{uuid.uuid4().hex[:6]}"
    C["refs"].append(ref)
    r = requests.put(f"{BASE}/passos/{ref}", headers=E["cli"], json={"feitos": [0], "total": 2, "url": "https://evil.com"}, timeout=30)
    assert r.status_code == 200
    assert DB.passos_feitos.find_one({"user_id": E["cli_uid"], "ref": ref})["url"] == ""
    assert requests.put(f"{BASE}/passos/{ref}", headers=E["cli"], json={"feitos": [], "total": 0}, timeout=30).status_code == 422


def test_passos_sem_login_401():
    assert requests.get(f"{BASE}/passos/TEST_x", timeout=30).status_code == 401


# ---- Avisos de acompanhamento
def test_assinante():
    assert run(S._assinante(E["sub"])) is True
    assert run(S._assinante(E["nosub"])) is False


def test_acomp_avisar_uma_vez_e_so_assinante():
    ch = f"TEST_ch_{uuid.uuid4().hex[:6]}"
    assert run(S._acomp_avisar(E["sub"], ch, "TEST_titulo", "texto", "/x")) is True
    assert run(S._acomp_avisar(E["sub"], ch, "TEST_titulo", "texto", "/x")) is False
    assert DB.notifications.count_documents({"user_id": E["sub"], "title": "TEST_titulo"}) == 1
    assert run(S._acomp_avisar(E["nosub"], ch, "TEST_titulo", "texto", "/x")) is False
    assert DB.notifications.count_documents({"user_id": E["nosub"]}) == 0


def test_acompanhamento_passos_pendentes():
    velho = datetime.now(timezone.utc) - timedelta(days=4)
    for k in ("sub", "nosub"):
        ref = f"TEST_ref_{uuid.uuid4().hex[:6]}"
        C["refs"].append(ref)
        DB.passos_feitos.insert_one({"user_id": E[k], "ref": ref, "feitos": [0], "total": 3, "titulo": "TEST rel", "url": "/servico/x", "atualizado_em": velho})
    run(S._acompanhamento_once())
    n = DB.notifications.find_one({"user_id": E["sub"], "title": "Passos pendentes no seu relatório"}, {"_id": 0})
    assert n, "sem notificação de passos pendentes para o assinante"
    assert "Faltam 2 passos de 3" in n["body"]
    assert DB.notifications.count_documents({"user_id": E["nosub"], "title": "Passos pendentes no seu relatório"}) == 0
    run(S._acompanhamento_once())  # sem repetir no mesmo ciclo
    assert DB.notifications.count_documents({"user_id": E["sub"], "title": "Passos pendentes no seu relatório"}) == 1


def test_motor_consumidor_relatorio_pronto():
    async def go():
        rid = await S._motor_guardar("TEST_slug", {}, {"titulo": "TEST resultado", "achados": []}, E["sub"], None)
        rid2 = await S._motor_guardar("TEST_slug", {}, {"titulo": "TEST resultado", "achados": []}, E["nosub"], None)
        await asyncio.sleep(1.5)
        return rid, rid2
    rid, rid2 = run(go())
    C["rids"] += [rid, rid2]
    n = DB.notifications.find_one({"user_id": E["sub"], "title": "Seu relatório está pronto"}, {"_id": 0})
    assert n and "TEST resultado" in n["body"]
    assert DB.acomp_avisos.find_one({"user_id": E["sub"], "chave": f"rel:{rid}"})
    assert DB.notifications.count_documents({"user_id": E["nosub"], "title": "Seu relatório está pronto"}) == 0


def test_notifications_api_cliente():
    r = requests.get(f"{BASE}/notifications", headers=E["cli"], timeout=30)
    assert r.status_code == 200
