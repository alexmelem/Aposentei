"""iter325 (cabeçalho grafite): cria consumidor TEST_ com aceites e grava tokens em /tmp/ui325.json.
Uso: python setup_iter325.py | python setup_iter325.py cleanup"""
import json
import os
import random
import sys

import requests
from dotenv import load_dotenv

load_dotenv("/app/frontend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
OUT = "/tmp/ui325.json"


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for k in (10, 11):
        s = sum(v * (k - i) for i, v in enumerate(n)) % 11
        n.append(0 if s < 2 else 11 - s)
    return "".join(map(str, n))


if len(sys.argv) > 1 and sys.argv[1] == "cleanup":
    sys.path.insert(0, "/app/backend/tests")
    sys.path.insert(0, "/app/backend")
    from pymongo import MongoClient
    load_dotenv("/app/backend/.env")
    db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
    d = json.load(open(OUT))
    uid = d["consumer"]["user"]["user_id"]
    print("users deleted", db.users.delete_many({"user_id": uid}).deleted_count)
    for col in ("user_sessions", "sessions", "notifications", "consent_logs"):
        db[col].delete_many({"user_id": uid})
    sys.exit()

c = cpf()
r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": c, "nome": "TEST_ Cabecalho Grafite", "pin": "4826", "email": f"test_cab_{c}@exemplo.com", "aceite": True}, timeout=30)
print("criar-conta", r.status_code, r.text[:200])
d = r.json()
h = {"Authorization": f"Bearer {d['session_token']}"}
print("ack", requests.post(f"{BASE}/me/private-ack", headers=h, timeout=30).status_code)
u = requests.post(f"{BASE}/me/consentimento-ia", json={"aceito": True}, headers=h, timeout=30)
print("ia", u.status_code)
me = requests.get(f"{BASE}/auth/me", headers=h, timeout=30)
out = {"consumer": {"token": d["session_token"], "user": me.json() if me.ok else d["user"]}}
for k, (e, p) in {"office": ("test_owner_desat@exemplo.com", "Teste123!"), "admin": ("equipe@inssfacil.com", "EquipeINSS2026")}.items():
    x = requests.post(f"{BASE}/auth/login", json={"email": e, "password": p}, timeout=30)
    print(k, x.status_code)
    if x.ok:
        out[k] = {"token": x.json()["session_token"], "user": x.json()["user"]}
json.dump(out, open(OUT, "w"))
print(json.dumps({k: {"uid": v["user"].get("user_id"), "role": v["user"].get("role"), "perfil": v["user"].get("perfil_inicial")} for k, v in out.items()}))
