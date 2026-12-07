"""Iter182 UI setup/cleanup: resultado TEST_ de relatorio-caso para o cliente teste. Uso: python ui_setup_iter182.py [setup|cleanup]"""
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
F = Path("/tmp/ui182.json")

if sys.argv[1] == "setup":
    u = db.users.find_one({"email": "teste@inssfacil.com"}, {"_id": 0, "user_id": 1})
    rid = "TEST_" + uuid.uuid4().hex[:10]
    db.motor_resultados.insert_one({"rid": rid, "user_id": u["user_id"], "office_id": None, "case_id": None, "slug": "relatorio-caso", "dados": {},
                                    "resultado": {"titulo": "TEST_ Relatório", "resumo": [{"rotulo": "TEST_tempo", "valor": "30 anos"}],
                                                  "achados": [{"texto": "TEST_ achado"}], "roteiro": [{"onde": "Meu INSS", "texto": "TEST_ passo"}]},
                                    "em": datetime.now(timezone.utc)})
    F.write_text(json.dumps({"rid": rid, "uid": u["user_id"]}))
    print(F.read_text())
else:
    d = json.loads(F.read_text())
    a = db.motor_resultados.delete_one({"rid": d["rid"]}).deleted_count
    b = db.entregas_links.delete_many({"ref": d["rid"]}).deleted_count
    print("cleanup ok", a, b)
