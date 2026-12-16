"""UI iter302: cria consumidor TEST_ novo (CPF + PIN) para testar a trilha do zero. Uso: python ui_setup_iter302.py | python ui_setup_iter302.py cleanup"""
import json
import os
import random
import sys

import requests
from dotenv import load_dotenv

load_dotenv('/app/frontend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
OUT = "/tmp/ui302.json"


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        n.append((s * 10 % 11) % 10)
    return "".join(map(str, n))


if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    sys.path.insert(0, "/app/backend")
    from pymongo import MongoClient
    load_dotenv('/app/backend/.env')
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    d = json.load(open(OUT))
    uid = d["user_id"]
    db.casos_trilhas.delete_many({"chave": f"u:{uid}"})
    for c in ("user_sessions", "operacoes_uso", "consentimentos", "auditoria"):
        db[c].delete_many({"user_id": uid})
    print("users deleted:", db.users.delete_one({"user_id": uid}).deleted_count)
    sys.exit()

c = cpf()
r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": c, "nome": "TEST_ Trilha Iter302", "pin": "4826", "aceite": True}, timeout=30)
print(r.status_code, r.text[:300])
j = r.json()
uid = j.get("user", {}).get("user_id") or j.get("user_id")
json.dump({"cpf": c, "user_id": uid, "token": j.get("token") or j.get("session_token")}, open(OUT, "w"))
print(json.dumps({"cpf": c, "user_id": uid}))
