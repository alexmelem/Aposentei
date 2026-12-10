# Iter 235 UI: cria usuário TEST_ sem telefone e sem aceite de IA (CPF + PIN); imprime cpf/token/user_id. `--cleanup <user_id>` apaga.
import json
import os
import sys

import requests
from dotenv import load_dotenv
from pymongo import MongoClient

sys.path.insert(0, os.path.dirname(__file__))
load_dotenv("/app/frontend/.env")
load_dotenv("/app/backend/.env")
API = os.environ["EXPO_PUBLIC_BACKEND_URL"].rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]

if len(sys.argv) > 2 and sys.argv[1] == "--cleanup":
    for uid in sys.argv[2:]:
        db.documents.delete_many({"user_id": uid})
        db.audit_log.delete_many({"user_id": uid})
        print(uid, db.users.delete_one({"user_id": uid}).deleted_count)
    sys.exit(0)

from conftest import cpf_valido  # noqa: E402

cpf = cpf_valido()
r = requests.post(f"{API}/auth/pin/criar-conta", json={"cpf": cpf, "nome": "TEST_ UI Sem Fone", "pin": "4821", "aceite": True}, timeout=30)
r.raise_for_status()
u = db.contas_cpf_ip.find_one(sort=[("em", -1)])
if u:
    db.contas_cpf_ip.delete_one({"_id": u["_id"]})
d = r.json()
out = {"cpf": cpf, "token": d["session_token"], "user_id": d["user"]["user_id"]}
json.dump(out, open("/tmp/ui_user.json", "w"))
print(json.dumps(out))
