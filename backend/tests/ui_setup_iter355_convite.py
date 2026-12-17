# Iter355 UI: profissional TEST_ (escritório + cliente) e consumidor novo CPF+PIN; convite gerado. modos: setup | clean
import json
import os
import random
import sys
import uuid
from datetime import datetime, timedelta, timezone

import jwt
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = "/tmp/iter355_ui.json"


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        n.append((s * 10 % 11) % 10)
    return "".join(map(str, n))


if sys.argv[1] == "setup":
    now = datetime.now(timezone.utc)
    uid = f"user_TEST_i355ui{uuid.uuid4().hex[:6]}"
    db.users.insert_one({"user_id": uid, "email": f"{uid.lower()}@exemplo.com", "name": "TEST_i355 Pro", "role": "patient", "created_at": now,
                         "perfil_inicial": "escritorio", "terms_ack_at": now, "terms_ack_version": "2026-11-v7", "ia_consent_at": now,
                         "ia_consent_versao": "ia-v1-2026-12", "private_app_ack_at": now})
    tok = jwt.encode({"sub": uid, "iat": int(now.timestamp()), "exp": int((now + timedelta(days=1)).timestamp())}, os.environ["JWT_SECRET"], algorithm="HS256")
    h = {"Authorization": f"Bearer {tok}"}
    oid = requests.post(f"{API}/offices", headers=h, json={"name": "TEST_i355 Escritorio UI", "kind": "escritorio"}, timeout=30).json()["office_id"]
    cl = requests.post(f"{API}/office/clients", headers=h, json={"name": "TEST_i355 Cliente UI", "contact": "(11) 98888-0000"}, timeout=30).json()["client_id"]
    cl2 = requests.post(f"{API}/office/clients", headers=h, json={"name": "TEST_i355 Cliente Link", "contact": ""}, timeout=30).json()["client_id"]
    link = requests.post(f"{API}/office/clients/{cl2}/convite", headers=h, timeout=30).json()["link"]
    c = cpf()
    r = requests.post(f"{API}/auth/pin/criar-conta", json={"cpf": c, "nome": "TEST_i355 Cons", "pin": "4826", "aceite": True}, timeout=30)
    ctok = r.json()["session_token"]
    me = requests.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {ctok}"}, timeout=30).json()
    cuid = (me.get("user") or me)["user_id"]
    d = {"uid": uid, "token": tok, "office_id": oid, "client_id": cl, "client2": cl2, "link": link, "ctoken_tok": link.rsplit("/", 1)[1],
         "cpf": c, "pin": "4826", "cuid": cuid, "ctok": ctok}
    json.dump(d, open(ST, "w"))
    print(json.dumps(d))
elif sys.argv[1] == "ack":  # pula o aviso de app privado do consumidor novo (já validado em outras iterações)
    d = json.load(open(ST))
    now = datetime.now(timezone.utc)
    db.users.update_one({"user_id": d["cuid"]}, {"$set": {"terms_ack_at": now, "terms_ack_version": "2026-11-v7", "private_app_ack_at": now,
                                                        "ia_consent_at": now, "ia_consent_versao": "ia-v1-2026-12"}})
    print(db.users.find_one({"user_id": d["cuid"]}, {"_id": 0, "perfil_inicial": 1, "name": 1}))
else:
    d = json.load(open(ST))
    oid = d["office_id"]
    for col in ("office_cases", "office_members", "office_clients", "convites_cliente", "transferencias", "case_events", "subscriptions", "consumos"):
        db[col].delete_many({"office_id": oid})
    db.offices.delete_one({"office_id": oid, "name": {"$regex": "^TEST_i355"}})
    for u in (d["uid"], d["cuid"]):
        db.transferencias.delete_many({"user_id": u})
        db.notifications.delete_many({"user_id": u})
        db.user_sessions.delete_many({"user_id": u})
        print(db.users.delete_one({"user_id": u, "name": {"$regex": "^TEST_i355"}}).deleted_count)
