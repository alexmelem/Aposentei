# Iter259 helper: insere/remove (pelo test_marker) uma assinatura Básico de teste no escritório do dono de teste
import os
import sys
from datetime import datetime, timezone, timedelta
from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv('/app/backend/.env')
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
OID = "of_a9afc3c07a08"
MARK = "TEST_iter259_basico"
if sys.argv[1] == "add":
    assert db.subscriptions.count_documents({"office_id": OID}) == 0, "já tem assinatura"
    now = datetime.now(timezone.utc)
    db.subscriptions.insert_one({"office_id": OID, "plano": "ilim_escritorio", "ilimitado": True, "status": "ativa", "cancelada_em": None,
                                 "periodicidade": "mensal", "ciclo_inicio": now, "ciclo_fim": now + timedelta(days=30), "test_marker": MARK})
    print("added")
else:
    print("deleted", db.subscriptions.delete_many({"test_marker": MARK}).deleted_count, "restantes", db.subscriptions.count_documents({"office_id": OID}))
