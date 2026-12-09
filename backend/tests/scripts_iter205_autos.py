"""Iter205: leitura (somente) do cache motor_autos do cliente teste."""
import os
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/backend/.env")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
UID = DB.users.find_one({"email": "teste@inssfacil.com"})["user_id"]
for a in DB.motor_autos.find({"user_id": UID}, {"_id": 0}):
    print(a.get("slug"), a.get("em"), a.get("docs"), {k: a["r"].get(k) for k in ("usados", "faltam", "erro")})
