# Iter343 UI: semeia/limpa 1 publicação DJEN TEST_ no escritório de /tmp/iter341.json. modos: seed | clean
import json
import os
import sys
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
oid = json.load(open("/tmp/iter341.json"))["escritorio"]["office_id"]
PID = "TEST_i343ui01"
if sys.argv[1] == "seed":
    hoje = datetime.now(timezone(timedelta(hours=-3))).date().isoformat()
    db.djen_publicacoes.update_one({"office_id": oid, "id": PID}, {"$set": {"office_id": oid, "id": PID, "processo": "TEST_0009999-11.2026.8.26.0100", "tribunal": "TJSP",
                                   "orgao": "2ª Vara Cível", "tipo": "Intimação", "disponibilizacao": hoje, "texto": "TEST_ intimação para manifestação", "oab": "123456",
                                   "uf": "SP", "link": "", "hash": "", "em": datetime.now(timezone.utc), "prazo_criado": False}}, upsert=True)
    print("seed", oid, PID)
else:
    print(db.office_crm_tarefas.delete_many({"office_id": oid, "publicacao_id": PID}).deleted_count, db.djen_publicacoes.delete_one({"office_id": oid, "id": PID}).deleted_count)
