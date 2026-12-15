# Info helper (read-only): lista espaços contabil/empresa e donos/assinaturas para o teste FGTS/eSocial
import os
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/backend/.env')
db = MongoClient(os.environ['MONGO_URL'])[os.environ['DB_NAME']]
for o in db.offices.find({"kind": {"$in": ["contabil", "empresa"]}}, {"_id": 0, "office_id": 1, "kind": 1, "name": 1, "nome": 1, "owner_id": 1, "status": 1}).limit(15):
    ms = list(db.office_members.find({"office_id": o["office_id"], "status": "ativo"}, {"_id": 0, "user_id": 1, "role": 1}).limit(5))
    emails = []
    for m in ms:
        u = db.users.find_one({"user_id": m["user_id"]}, {"_id": 0, "email": 1})
        emails.append((u or {}).get("email"), ) if False else emails.append(f"{(u or {}).get('email')}:{m.get('role')}")
    print(o, emails)
u = db.users.find_one({"email": "test_owner_desat@exemplo.com"}, {"_id": 0, "user_id": 1, "cpf": 1})
print("owner_desat", u and u.get("user_id"), bool(u and u.get("cpf")))
if u:
    for m in db.office_members.find({"user_id": u["user_id"]}, {"_id": 0, "office_id": 1, "role": 1, "status": 1}):
        o = db.offices.find_one({"office_id": m["office_id"]}, {"_id": 0, "kind": 1, "name": 1})
        print("  member", m, o)
