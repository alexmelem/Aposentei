"""Iter316: consumidor TEST_ novo (CPF+PIN 4826) + documento CNIS TEST_ com leitura digital em cache (sem IA). Uso: python ui_setup_iter316.py | python ui_setup_iter316.py limpar"""
import json
import os
import random
import sys
from datetime import datetime, timezone

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/frontend/.env')
load_dotenv('/app/backend/.env')
BASE = os.environ.get('EXPO_PUBLIC_BACKEND_URL').rstrip('/') + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
OUT = "/tmp/ui316.json"


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1)))
        n.append((s * 10 % 11) % 10)
    return "".join(map(str, n))


def cnis_doc(uid, doc_id):
    rem = [{"competencia": f"{m:02d}/{a}", "valor": 2500.0} for a in (2022, 2023) for m in range(1, 13)]
    return {"doc_id": doc_id, "user_id": uid, "kind": "cnis", "filename": "TEST_cnis.pdf", "deleted_at": None, "storage_path": "TEST_none",
            "content_type": "application/pdf", "created_at": datetime.now(timezone.utc),
            "leitura_ficha": {"vinculos": [{"empregador": "TEST_ Empresa CNIS", "inicio": "01/01/2022", "fim": "31/12/2023", "remuneracoes": rem}]}, "leitura_ficha_v": 2}


if len(sys.argv) > 1 and sys.argv[1] == "limpar":
    d = json.load(open(OUT))
    uid = d["user_id"]
    print("docs:", db.documents.delete_one({"doc_id": d["doc_id"], "user_id": uid}).deleted_count)
    for c in ("casos_salarios", "casos_periodos", "casos_trilhas"):
        db[c].delete_many({"chave": f"u:{uid}"})
    for c in ("user_sessions", "operacoes_uso", "consentimentos", "auditoria"):
        db[c].delete_many({"user_id": uid})
    print("user:", db.users.delete_one({"user_id": uid, "name": "TEST_ Salarios Iter316"}).deleted_count)
    sys.exit()

c = cpf()
r = requests.post(f"{BASE}/auth/pin/criar-conta", json={"cpf": c, "nome": "TEST_ Salarios Iter316", "pin": "4826", "aceite": True}, timeout=30)
j = r.json()
uid = j.get("user", {}).get("user_id") or j.get("user_id")
doc_id = f"TEST_doc316_{uid[-6:]}"
db.documents.insert_one(cnis_doc(uid, doc_id))
json.dump({"cpf": c, "user_id": uid, "doc_id": doc_id, "token": j.get("token") or j.get("session_token")}, open(OUT, "w"))
print(r.status_code, json.dumps({"cpf": c, "user_id": uid, "doc_id": doc_id}))
