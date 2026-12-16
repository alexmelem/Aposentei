"""Iter311 (somente leitura): plano/créditos do escritório do dono de teste, para saber se POST /api/office/assinaturas pararia no 402 antes do Autentique."""
import os
from datetime import datetime

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/backend/.env')
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
u = db.users.find_one({"email": "test_owner_desat@exemplo.com"}, {"_id": 0, "user_id": 1, "role": 1, "real_role": 1})
print("user", u)
ms = list(db.office_members.find({"user_id": u["user_id"]}, {"_id": 0, "office_id": 1, "role": 1, "status": 1}))
print("members", ms)
for m in ms:
    oid = m["office_id"]
    print(oid, "kind", (db.offices.find_one({"office_id": oid}, {"_id": 0, "kind": 1}) or {}))
    print(" subs", list(db.subscriptions.find({"office_id": oid}, {"_id": 0, "plano": 1, "status": 1, "ilimitado": 1})))
    print(" franquia", list(db.franquia_mes.find({"office_id": oid, "mes": datetime.now().strftime("%Y-%m")}, {"_id": 0})))
    print(" pacotes", db.credit_grants.count_documents({"office_id": oid, "tipo": "pacote"}))
