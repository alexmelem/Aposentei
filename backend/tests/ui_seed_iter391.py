# Iter391 UI seed: renomeia o escritório TEST (/tmp/iter387.json) para aparecer na lista do admin e planta 2 cobranças pagas da Conta Digital. Uso: setup | clean
import json
import os
import sys
from datetime import datetime, timezone

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
d = json.load(open("/tmp/iter387.json"))
OID = d["office_id"]
IDS = ["pay_TEST_UI391_1", "pay_TEST_UI391_2"]
if sys.argv[1] == "setup":
    db.offices.update_one({"office_id": OID}, {"$set": {"name": "Escritório QA i391"}})
    now = datetime.now(timezone.utc)
    db.baas_transacoes.insert_many([{"office_id": OID, "tipo": "COBRANCA", "asaas_id": IDS[0], "status": "RECEIVED", "valor": 1000.0, "taxa_pct": 2.0, "pago_em": now, "em": now},
                                    {"office_id": OID, "tipo": "COBRANCA", "asaas_id": IDS[1], "status": "RECEIVED", "valor": 500.0, "taxa_pct": 2.0, "pago_em": now, "em": now}])
    print("seed ok", OID)
else:
    db.baas_transacoes.delete_many({"asaas_id": {"$in": IDS}})
    db.offices.update_one({"office_id": OID, "name": "Escritório QA i391"}, {"$set": {"name": "TEST_i387 Advocacia", "active": True}})
    db.credit_grants.delete_many({"office_id": OID, "origem": {"$regex": "^cortesia_admin"}})
    print("clean ok")
