# Setup/cleanup da UI: conta TEST_ dona de um espaço contabilidade com assinatura plantada (python ... setup | cleanup)
import json, os, random, sys
from datetime import datetime, timezone
import requests
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/frontend/.env"); load_dotenv("/app/backend/.env")
BASE = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = "/tmp/ui_fgts_iter.json"


def cpf():
    n = [random.randint(0, 9) for _ in range(9)]
    for _ in range(2):
        n.append((sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1))) * 10 % 11) % 10)
    return "".join(map(str, n))


if sys.argv[1] == "setup":
    c = cpf()
    r = requests.post(f"{BASE}/api/auth/pin/criar-conta", json={"cpf": c, "nome": "TEST_ Contadora UI", "pin": "4826", "aceite": True}).json()
    tok, uid = r["session_token"], r["user"]["user_id"]
    oid = requests.post(f"{BASE}/api/offices", headers={"Authorization": f"Bearer {tok}"}, json={"name": "TEST_ Contab UI FGTS", "kind": "contabil"}).json()["office_id"]
    DB.subscriptions.insert_one({"office_id": oid, "user_id": uid, "plano": "ilim_contador", "ilimitado": True, "status": "ativa", "TEST_iter": True, "created_at": datetime.now(timezone.utc)})
    json.dump({"tok": tok, "uid": uid, "oid": oid, "cpf": c}, open(F, "w"))
    print("ok", oid)
else:
    s = json.load(open(F))
    DB.subscriptions.delete_many({"office_id": s["oid"], "TEST_iter": True})
    DB.fgts_consultas.delete_many({"office_id": s["oid"]})
    DB.office_members.delete_many({"office_id": s["oid"]})
    DB.offices.delete_one({"office_id": s["oid"]})
    DB.users.delete_one({"user_id": s["uid"]})
    print("limpo")
