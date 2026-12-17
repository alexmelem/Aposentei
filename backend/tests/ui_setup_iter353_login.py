# Iter353 UI: TEST_ escritorio user (CPF+PIN, sem espaço) para testar redirecionamento pós-login e menu da tela de criar espaço; modos: setup | clean
import json
import os
import random
import sys

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
ST = "/tmp/iter353_login.json"


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        n.append((s * 10 % 11) % 10)
    return "".join(map(str, n))


if sys.argv[1] == "setup":
    c = cpf()
    r = requests.post(f"{API}/auth/pin/criar-conta", json={"cpf": c, "nome": "TEST_i353 Login", "pin": "4826", "aceite": True}, timeout=30)
    print(r.status_code, r.text[:200])
    tok = r.json()["session_token"]
    h = {"Authorization": f"Bearer {tok}"}
    print(requests.post(f"{API}/me/perfil-inicial", headers=h, json={"perfil": "escritorio"}, timeout=30).status_code)
    uid = requests.get(f"{API}/auth/me", headers=h, timeout=30).json()
    uid = (uid.get("user") or uid)["user_id"]
    db.users.update_one({"user_id": uid}, {"$set": {"terms_ack_version": "2026-11-v7", "ia_consent_versao": "ia-v1-2026-12"}})
    json.dump({"cpf": c, "pin": "4826", "uid": uid, "token": tok}, open(ST, "w"))
    print(json.dumps({"cpf": c, "uid": uid}))
else:
    d = json.load(open(ST))
    for o in db.offices.find({"owner_id": d["uid"], "name": {"$regex": "^TEST_"}}, {"office_id": 1}):
        db.office_members.delete_many({"office_id": o["office_id"]}); db.offices.delete_one({"office_id": o["office_id"]})
    db.user_sessions.delete_many({"user_id": d["uid"]})
    print(db.users.delete_one({"user_id": d["uid"], "name": {"$regex": "^TEST_i353"}}).deleted_count)
