"""Iter307 cleanup: apaga o tempo de contribuição do consumidor TEST_ criado pela UI (chave u:<uid> de /tmp/ui302.json) e confere que o caso do escritório de teste não ganhou registro."""
import json
import os
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv('/app/backend/.env')
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
uid = json.load(open("/tmp/ui302.json"))["user_id"]
assert uid == "user_e205c3d32f0e"
print("casos_periodos consumer:", db.casos_periodos.delete_many({"chave": f"u:{uid}"}).deleted_count)
print("office case periodos (should be 0):", db.casos_periodos.count_documents({"caso_id": "case_273b615e59d8"}))
