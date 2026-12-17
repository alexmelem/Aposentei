# Iter328: zera só períodos/salários (mantém os documentos/CNIS) dos TEST_ cons/esc criados pelo setup_iter327
import json, os
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/backend/.env")
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
S = json.load(open("/tmp/ui_iter327.json"))
for ch in (f"u:{S['cons']['user_id']}", f"o:{S['esc']['office_id']}"):
    print(ch, db.casos_periodos.delete_many({"chave": ch}).deleted_count, db.casos_salarios.delete_many({"chave": ch}).deleted_count)
