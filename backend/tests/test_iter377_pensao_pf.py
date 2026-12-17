# Iter377: pensão no consumidor (PF, caso meu-caso) — documentos enviados pela lista do pedido precisam ficar "ok" (kinds certidoes_familia / laudos / residencia / rg_cpf)
import os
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


@pytest.fixture(scope="module")
def pf():
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i377pf{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_i377 PF", "role": "patient", "created_at": now,
                         "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now, "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    H = {"Authorization": f"Bearer {tok}"}
    r = requests.put(f"{API}/casos/meu-caso/periodos/pensao", headers=H, timeout=30, json={"ativo": True, "obito": "2024-05-10", "nome": "TEST Inst",
                     "dependentes": [{"nome": "TEST Conj", "parentesco": "conjuge", "nascimento": "1970-01-01", "uniao_anos": 10},
                                     {"nome": "TEST Filho Inv", "parentesco": "filho_invalido", "nascimento": "1990-01-01", "uniao_anos": 0}]})
    yield {"H": H, "uid": uid, "put": r.status_code, "put_txt": r.text[:200]}
    db.documents.delete_many({"user_id": uid})
    db.casos_periodos.delete_many({"chave": {"$regex": uid}})
    db.casos_periodos.delete_many({"user_id": uid})
    db.users.delete_one({"user_id": uid})


def grupos(pf):
    r = requests.get(f"{API}/casos/meu-caso/pensao/pedido", headers=pf["H"], timeout=30)
    assert r.status_code == 200, r.text
    return {(g["titulo"], i["id"]): i["ok"] for g in r.json()["grupos"] for i in g["itens"]}


@pytest.mark.parametrize("kind,item", [("certidoes_familia", "casamento"), ("laudos", "laudo"), ("residencia", "residencia"), ("rg_cpf", "dep_doc")])
def test_pf_upload_marks_ok(pf, kind, item):
    assert pf["put"] == 200, pf["put_txt"]
    r = requests.post(f"{API}/casos/meu-caso/documentos", headers=pf["H"], timeout=60,
                      files={"file": (f"TEST_{kind}.pdf", b"%PDF-1.4\n%TEST\n", "application/pdf")}, data={"kind": kind})
    print(kind, r.status_code, r.text[:160])
    assert r.status_code == 200
    g = grupos(pf)
    oks = [v for (t, i), v in g.items() if i == item]
    print(kind, "->", item, oks)
    assert oks and all(oks), f"{kind} uploaded but item {item} still not ok: {g}"
