# Iteration 8: cleanup UI seed users (by user_id) created by seed_ui_users_iter8.py
import json
from pathlib import Path
from pymongo import MongoClient

env = dict(l.split("=", 1) for l in Path("/app/backend/.env").read_text().splitlines() if "=" in l)
db = MongoClient(env["MONGO_URL"].strip('"'))[env["DB_NAME"].strip('"')]
users = json.loads(Path("/tmp/iter8_users.json").read_text())
for u in users.values():
    uid = u["user_id"]
    for c in ("triages", "adhesions", "gov_credentials", "user_sessions", "documents", "appointments", "quizzes", "support_messages"):
        r = db[c].delete_many({"user_id": uid})
        if r.deleted_count:
            print(c, r.deleted_count)
    print("user", db.users.delete_one({"user_id": uid}).deleted_count)
