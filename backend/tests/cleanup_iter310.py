"""Iter310 cleanup: apaga salários e períodos do consumidor TEST_ de /tmp/ui302.json (depois rode ui_setup_iter302.py cleanup)."""
import json
import os
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv('/app/backend/.env')
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
d = json.load(open("/tmp/ui302.json"))
u = db.users.find_one({"user_id": d["user_id"]}, {"name": 1})
assert u and u["name"].startswith("TEST_"), u
print("casos_salarios:", db.casos_salarios.delete_many({"chave": f"u:{d['user_id']}"}).deleted_count)
print("casos_periodos:", db.casos_periodos.delete_many({"chave": f"u:{d['user_id']}"}).deleted_count)
