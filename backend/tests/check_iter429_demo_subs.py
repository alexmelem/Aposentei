# iter429: read-only check of demo subscriptions / owner user state
import os
from pathlib import Path
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
for s in db.subscriptions.find({"office_id": {"$regex": "^of_demo_"}}, {"_id": 0}):
    print({k: s.get(k) for k in ("office_id", "plano", "ilimitado", "status", "periodicidade", "pago_ate", "adicionais_pago_ate", "marca_propria", "peca", "ia", "folha", "assentos_extra", "bloqueado", "teste_24h", "ciclo_n", "order_id")})
print("billing_orders demo:", db.billing_orders.count_documents({"office_id": {"$regex": "^of_demo_"}}))
print("cobranca_avisos demo:", db.cobranca_avisos.count_documents({"office_id": {"$regex": "^of_demo_"}}))
u = db.users.find_one({"email": "alexmelem@hotmail.com"}, {"_id": 0, "password_hash": 0})
print("owner:", {k: u.get(k) for k in ("user_id", "role", "provider", "name", "deletion_requested_at", "bloqueado_em", "perfil_inicial")} if u else None)
print("owner dup count:", db.users.count_documents({"email": {"$regex": "^alexmelem@hotmail.com$", "$options": "i"}}))
d = db.users.find_one({"email": "revisao@aposentei.com"}, {"_id": 0, "password_hash": 0})
print("demo:", {k: d.get(k) for k in ("user_id", "role", "is_demo", "perfil_inicial", "cpf")})
print("demo offices:", list(db.offices.find({"office_id": {"$regex": "^of_demo_"}}, {"_id": 0, "office_id": 1, "kind": 1, "active": 1, "cnpj": 1, "owner_user_id": 1})))
