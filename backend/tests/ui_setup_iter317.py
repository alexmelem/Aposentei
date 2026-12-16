"""Iter317: consumidor TEST_ novo (CPF+PIN 4826) com perfil consumidor + private-ack + consentimento IA (sem documento CNIS).
Uso: python ui_setup_iter317.py [nome_arquivo] | python ui_setup_iter317.py limpar [nome_arquivo]"""
import json
import os
import random
import sys

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
NOME = "TEST_ Salarios Iter317"


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        n.append((s * 10 % 11) % 10)
    return "".join(map(str, n))


args = [a for a in sys.argv[1:] if a != "limpar"]
OUT = f"/tmp/{args[0] if args else 'ui317'}.json"

if "limpar" in sys.argv:
    d = json.load(open(OUT))
    uid = d["user_id"]
    for c in ("casos_salarios", "casos_periodos", "casos_trilhas"):
        db[c].delete_many({"chave": f"u:{uid}"})
    for c in ("user_sessions", "operacoes_uso", "consentimentos", "auditoria"):
        db[c].delete_many({"user_id": uid})
    print("user:", db.users.delete_one({"user_id": uid, "name": NOME}).deleted_count)
    sys.exit()

c = cpf()
r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": c, "nome": NOME, "pin": "4826", "aceite": True}, timeout=30)
j = r.json()
uid = j.get("user", {}).get("user_id") or j.get("user_id")
tok = j.get("token") or j.get("session_token")
h = {"Authorization": f"Bearer {tok}"}
a = requests.post(f"{BASE}/me/perfil-inicial", json={"perfil": "consumidor"}, headers=h, timeout=30).status_code
b = requests.post(f"{BASE}/me/private-ack", json={}, headers=h, timeout=30).status_code
cc = requests.post(f"{BASE}/me/consentimento-ia", json={"aceito": True}, headers=h, timeout=30).status_code
json.dump({"cpf": c, "user_id": uid, "token": tok}, open(OUT, "w"))
print(r.status_code, a, b, cc, json.dumps({"cpf": c, "user_id": uid}))
