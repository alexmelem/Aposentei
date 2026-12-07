"""Iter165: reteste dos assentos (planilha v12): AS-01 para o 3º membro, logout libera o assento na hora,
membro com status diferente de 'ativo' não conta em GET /api/office/seats. Só dados TEST_, apagados por id. Rode com -n 0."""
import os
import uuid
from datetime import datetime, timedelta, timezone

import pytest
import requests
from pymongo import MongoClient

BASE = os.environ.get("EXPO_PUBLIC_BACKEND_URL", os.environ.get("EXPO_BACKEND_URL", "")).rstrip("/") + "/api"
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
SUF = uuid.uuid4().hex[:6]
C = {"users": [], "offices": [], "fake": []}
E = {}


def _cpf():
    import random
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        t = sum(v * (len(n) + 1 - i) for i, v in enumerate(n))
        n.append(0 if t % 11 < 2 else 11 - t % 11)
    return "".join(map(str, n))


def conta(nome):
    r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": _cpf(), "nome": f"TEST It165 {nome}", "pin": "7391", "email": f"test_it165_{nome}_{SUF}@example.com", "aceite": True}, timeout=30)
    if r.status_code == 429:  # limite de 10 contas/h por IP: cria o TEST_ direto no banco com JWT (iter166)
        import jwt as _jwt
        uid = f"user_test165_{nome}_{SUF}"
        DB.users.insert_one({"user_id": uid, "email": f"test_it165_{nome}_{SUF}@example.com", "name": f"TEST It165 {nome}", "role": "user", "created_at": datetime.now(timezone.utc)})
        C["users"].append(uid)
        now = int(datetime.now(timezone.utc).timestamp())
        return uid, {"Authorization": f"Bearer {_jwt.encode({'sub': uid, 'iat': now - 5, 'exp': now + 3600}, os.environ['JWT_SECRET'], algorithm='HS256')}"}
    assert r.status_code == 200, r.text
    j = r.json()
    C["users"].append(j["user"]["user_id"])
    return j["user"]["user_id"], {"Authorization": f"Bearer {j['session_token']}"}


@pytest.fixture(scope="module", autouse=True)
def setup():
    uid, h = conta("dono")
    r = requests.post(f"{BASE}/offices", json={"name": f"TEST It165 {SUF}", "kind": "contabil"}, headers=h, timeout=30)
    assert r.status_code == 200, r.text
    oid = r.json()["office_id"]
    C["offices"].append(oid)
    E.update(dono=(uid, h), oid=oid)
    for k in ("m1", "m2"):
        mu, mh = conta(k)
        DB.office_members.insert_one({"office_id": oid, "user_id": mu, "email": f"test_it165_{k}_{SUF}@example.com", "role": "advogado", "status": "ativo", "created_at": datetime.utcnow()})
        E[k] = (mu, mh)
    yield
    for oid in C["offices"]:
        DB.assento_presenca.delete_many({"office_id": oid})
        DB.audit_log.delete_many({"office_id": oid, "action": "assento_liberado"})
        for c in ("offices", "office_members", "subscriptions", "credit_grants", "consumos", "acesso_espaco_log", "office_invites"):
            DB[c].delete_many({"office_id": oid})
    for uid in C["users"]:
        for c in ("servico_pedidos", "user_sessions", "notifications"):
            DB[c].delete_many({"user_id": uid})
        DB.users.delete_one({"user_id": uid})


def _seats(h):
    r = requests.get(f"{BASE}/office/seats", headers=h, timeout=30)
    assert r.status_code == 200, r.text
    return r.json()


# assentos: dono + m1 ocupam os 2 do plano Escritório, m2 recebe AS-01 (texto + contagem)
def test_terceiro_membro_barrado_as01():
    assert requests.get(f"{BASE}/office/processos", headers=E["dono"][1], timeout=30).status_code == 200
    assert requests.get(f"{BASE}/office/processos", headers=E["m1"][1], timeout=30).status_code == 200
    r = requests.get(f"{BASE}/offices/mine", headers=E["m2"][1], timeout=30)
    r2 = requests.get(f"{BASE}/office/processos", headers=E["m2"][1], timeout=30)
    assert r2.status_code == 403, r2.text
    d = r2.json()["detail"]
    assert d["codigo"] == "AS-01" and "2 usuários do plano conectados" in d["texto"] and "assento" not in d["texto"].lower() and d["assentos"] == {"limite": 2, "ocupados": 2}
    E["mine_m2"] = r.status_code
    s = _seats(E["m2"][1])  # /office/seats não é barrado
    assert s["ocupados"] == 2 and s["com_assento"] is False


# /offices/mine para o membro barrado: registra o comportamento (a tela /escritorio usa essa rota)
def test_offices_mine_membro_barrado():
    r = requests.get(f"{BASE}/offices/mine", headers=E["m2"][1], timeout=30)
    print("offices/mine m2:", r.status_code, r.text[:300])
    assert r.status_code in (200, 403)
    if r.status_code == 403:
        assert "AS-01" in r.text


# logout libera o assento na hora e o barrado entra
def test_logout_libera_assento():
    r = requests.post(f"{BASE}/auth/logout", headers=E["m1"][1], timeout=30)
    assert r.status_code == 200 and r.json() == {"ok": True}
    assert DB.assento_presenca.count_documents({"office_id": E["oid"], "user_id": E["m1"][0]}) == 0
    s = _seats(E["dono"][1])
    assert s["ocupados"] == 1 and all(x["user_id"] != E["m1"][0] for x in s["sessoes"])
    assert requests.get(f"{BASE}/office/processos", headers=E["m2"][1], timeout=30).status_code == 200
    assert _seats(E["dono"][1])["ocupados"] == 2


# membro inativo/removido com presença recente não conta
@pytest.mark.parametrize("status", ["inativo", "removido", "pendente"])
def test_membro_nao_ativo_nao_conta(status):
    oid = E["oid"]
    fu = f"TEST_fake_{status}_{SUF}"
    DB.office_members.insert_one({"office_id": oid, "user_id": fu, "email": f"{fu}@example.com", "role": "advogado", "status": status, "created_at": datetime.utcnow()})
    DB.assento_presenca.update_one({"office_id": oid, "user_id": fu}, {"$set": {"ultimo_uso": datetime.now(timezone.utc), "desde": datetime.now(timezone.utc)}}, upsert=True)
    s = _seats(E["dono"][1])
    assert s["ocupados"] == 2 and all(x["user_id"] != fu for x in s["sessoes"]), s
    DB.office_members.update_one({"office_id": oid, "user_id": fu}, {"$set": {"status": "ativo"}})
    assert _seats(E["dono"][1])["ocupados"] == 3  # ativo volta a contar (sanidade)
    DB.office_members.delete_one({"office_id": oid, "user_id": fu})
    DB.assento_presenca.delete_one({"office_id": oid, "user_id": fu})


# o token do logout fica revogado
def test_token_revogado_apos_logout():
    r = requests.get(f"{BASE}/auth/me", headers=E["m1"][1], timeout=30)
    assert r.status_code == 401
