# Iteration 25 cleanup: delete only the TEST_ users created by this run (ids passed as args)
import os, sys, requests
from dotenv import load_dotenv
from pymongo import MongoClient
load_dotenv("/app/backend/.env"); load_dotenv("/app/frontend/.env")
API = os.environ.get("EXPO_PUBLIC_BACKEND_URL").rstrip("/") + "/api"
db = MongoClient(os.environ["MONGO_URL"])[os.environ["DB_NAME"]]
at = requests.post(f"{API}/auth/login", json={"email": "alexmelem@hotmail.com", "password": "Melem2003!"}).json()["session_token"]
for uid in sys.argv[1:]:
    assert db.users.find_one({"user_id": uid}, {"name": 1})["name"].startswith("TEST_"), uid
    for col in ("rescissions", "billings", "notifications", "adhesions", "cases", "triages", "documents", "legal_docs"):
        db[col].delete_many({"user_id": uid})
    print(uid, requests.delete(f"{API}/admin/clients/{uid}", headers={"Authorization": f"Bearer {at}"}).status_code, db.users.count_documents({"user_id": uid}))
