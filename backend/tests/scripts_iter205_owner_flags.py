"""Iter205: marca os avisos já vistos no dono TEST_ criado pelo ui_setup_iter204_office (para pular modais na UI)."""
import json, os
from datetime import datetime, timezone
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/backend/.env")
DB = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
st = json.load(open("/tmp/iter204_office_ui.json"))
n = datetime.now(timezone.utc)
print(DB.users.update_one({"user_id": st["uid"], "name": {"$regex": "^TEST_"}}, {"$set": {"private_app_ack_at": n, "terms_ack_at": n, "perfil_inicial": "escritorio", "phone": "11999990000"}}).modified_count)
