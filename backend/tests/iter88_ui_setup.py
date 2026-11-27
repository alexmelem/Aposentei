# Iter88 UI setup: dá CPF, 1 crédito e um CNIS com analysis ao cliente TEST de UI (por user_id)
import os, sys, uuid, random
from datetime import datetime, timezone
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
uid = sys.argv[1]
n = [random.randint(0, 9) for _ in range(9)]
for _ in range(2):
    s = sum(v * w for v, w in zip(n, range(len(n) + 1, 1, -1))); d = 11 - s % 11; n.append(0 if d >= 10 else d)
db.users.update_one({"user_id": uid, "email": {"$regex": "^test_iter88"}}, {"$set": {"cpf": "".join(map(str, n)), "ai_credits": 1}})
db.documents.insert_one({"doc_id": f"doc_TEST_{uuid.uuid4().hex[:8]}", "user_id": uid, "kind": "cnis", "filename": "TEST_cnis.pdf", "deleted_at": None,
                         "created_at": datetime.now(timezone.utc), "content_type": "application/pdf",
                         "analysis": "CNIS de TESTE, homem nascido em 05/05/1960. Vínculos 01/1985-12/2019 (420 meses), PEXT em 02/2010-07/2010 (6 meses). Pedido: aposentadoria por idade."})
print("ok")
