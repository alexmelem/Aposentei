# Iteration 10: delete only the TEST_ UI users created by seed_ui_users_iter10.py (by user_id)
import json
from pathlib import Path
from pymongo import MongoClient
env = dict(l.split("=", 1) for l in Path("/app/backend/.env").read_text().splitlines() if "=" in l)
db = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
users = json.loads(Path("/tmp/ui10_users.json").read_text())
for u in users.values():
    uid = u["user_id"]
    for c in ("triages", "adhesions", "user_sessions", "documents", "cases", "billings", "notifications", "legal_docs", "debit_auth"):
        db[c].delete_many({"user_id": uid})
    db.billing_locks.delete_many({"_id": {"$regex": f"^{uid}:"}})
    print(uid, db.users.delete_one({"user_id": uid}).deleted_count)
