# Iteration 11: cleanup TEST_ UI users (by ids from /tmp/ui11_users.json) and UI-created drafts (by id)
import json
from pathlib import Path
from pymongo import MongoClient
env = {l.split("=", 1)[0]: l.split("=", 1)[1].strip().strip('"') for l in Path("/app/backend/.env").read_text().splitlines() if "=" in l}
db = MongoClient(env["MONGO_URL"])[env["DB_NAME"]]
users = json.loads(Path("/tmp/ui11_users.json").read_text())
for u in users.values():
    uid = u["user_id"]
    for c in ("triages", "adhesions", "user_sessions", "documents", "cases", "billings", "notifications", "legal_docs", "quizzes", "gov_credentials"):
        db[c].delete_many({"user_id": uid})
    db.users.delete_one({"user_id": uid})
for did in ["drf_testui11pub"] + ([Path("/tmp/ui_draft.txt").read_text().strip()] if Path("/tmp/ui_draft.txt").exists() else []):
    print(did, db.ai_drafts.delete_one({"draft_id": did, "instruction": {"$regex": "^TEST_"}}).deleted_count)
print("users left:", db.users.count_documents({"user_id": {"$in": [u["user_id"] for u in users.values()]}}))
