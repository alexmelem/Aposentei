"""Iter182 UI setup/cleanup (profissional): resultado TEST_ leitura-cnis no caso do escritório de teste. Uso: python ui_setup_iter182_pro.py [setup|cleanup]"""
import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
F = Path("/tmp/ui182pro.json")
OID, CID = "of_a9afc3c07a08", "cs_06b71c845d90"

if sys.argv[1] == "setup":
    u = db.users.find_one({"email": "test_owner_desat@exemplo.com"}, {"_id": 0, "user_id": 1})
    rid = "TEST_" + uuid.uuid4().hex[:10]
    db.motor_resultados.insert_one({"rid": rid, "user_id": u["user_id"], "office_id": OID, "case_id": CID, "slug": "leitura-cnis", "dados": {},
                                    "resultado": {"titulo": "TEST_ Leitura", "resumo": [{"rotulo": "TEST_tempo", "valor": "25 anos"}],
                                                  "achados": [{"texto": "TEST_ achado"}], "roteiro": [{"onde": "Meu INSS", "texto": "TEST_ passo"}]},
                                    "em": datetime.now(timezone.utc)})
    F.write_text(json.dumps({"rid": rid}))
    print(F.read_text())
else:
    d = json.loads(F.read_text())
    print("cleanup ok", db.motor_resultados.delete_one({"rid": d["rid"]}).deleted_count, db.entregas_links.delete_many({"ref": d["rid"]}).deleted_count)
