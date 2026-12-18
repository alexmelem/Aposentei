# Prepara/limpa o escritório TEST_ contabil (iter375) para o teste de UI do WhatsApp (teste grátis do CRM). Uso: setup | clean
import json
import os
import sys
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
OID = json.load(open("/tmp/iter375.json"))["contabil"]["office_id"]
if sys.argv[1] == "setup":
    db.offices.update_one({"office_id": OID}, {"$set": {"crm_teste_ate": datetime.now(timezone.utc) + timedelta(days=2)}})
    print("ok", OID)
elif sys.argv[1] == "show":
    print(json.dumps((db.offices.find_one({"office_id": OID}, {"_id": 0, "wa_auto": 1, "wa": 1}) or {}), default=str, ensure_ascii=False))
else:
    for c in ("office_wa_msgs", "office_wa_conversas", "office_crm_contatos"):
        db[c].delete_many({"office_id": OID})
    db.doc_pedidos.delete_many({"office_id": OID, "por": "auto"})
    db.offices.update_one({"office_id": OID}, {"$unset": {"wa": "", "wa_auto": "", "crm_teste_ate": ""}})
    print("clean ok")
